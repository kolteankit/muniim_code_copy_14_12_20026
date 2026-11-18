import hmac
import hashlib
import logging
import requests
from decimal import Decimal
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from datetime import timedelta
from decouple import config

from platform_admin.models import Subscription, SubscriptionStatus
from .models import PlanDurationPricing, DiscountCoupon, PaymentTransaction, PaymentStatus

logger = logging.getLogger(__name__)


class RazorpayService:
    BASE_URL = "https://api.razorpay.com/v1"

    @classmethod
    def get_credentials(cls) -> tuple[str, str]:
        key_id = config("KEY_ID", default="")
        key_secret = config("KEY_SECRET", default="")
        if not key_id or not key_secret:
            logger.error("Razorpay KEY_ID or KEY_SECRET is missing from environment.")
            raise ValueError("Razorpay credentials are not configured in .env.")
        return key_id, key_secret

    @classmethod
    def create_order(cls, amount_inr: Decimal, receipt: str, notes: dict = None) -> dict:
        """
        Calls Razorpay Orders API to generate an order_id.
        Amount must be converted to paise (1 INR = 100 paise).
        """
        key_id, key_secret = cls.get_credentials()
        amount_paise = int(amount_inr * Decimal("100"))

        payload = {
            "amount": amount_paise,
            "currency": "INR",
            "receipt": receipt,
            "notes": notes or {},
        }

        response = requests.post(
            f"{cls.BASE_URL}/orders",
            auth=(key_id, key_secret),
            json=payload,
            timeout=15,
        )

        if response.status_code not in (200, 201):
            logger.error("Razorpay order creation failed: %s %s", response.status_code, response.text)
            raise RuntimeError(f"Razorpay order creation failed: {response.text}")

        return response.json()

    @classmethod
    def verify_signature(cls, order_id: str, payment_id: str, signature: str) -> bool:
        """
        Cryptographically verifies the HMAC-SHA256 signature returned by Razorpay Checkout.
        Formula: HMAC-SHA256(order_id + "|" + payment_id, KEY_SECRET)
        """
        if not order_id or not payment_id or not signature:
            return False

        _, key_secret = cls.get_credentials()
        message = f"{order_id}|{payment_id}".encode("utf-8")
        generated_signature = hmac.new(
            key_secret.encode("utf-8"),
            message,
            hashlib.sha256
        ).hexdigest()

        # Constant-time comparison to prevent timing attacks
        return hmac.compare_digest(generated_signature, signature)


class BillingService:
    @classmethod
    def calculate_checkout_price(cls, pricing: PlanDurationPricing, coupon_code: str = None) -> tuple[Decimal, Decimal, Decimal, DiscountCoupon | None]:
        """
        Returns (subtotal, discount_amount, final_amount, coupon_obj)
        """
        subtotal = pricing.upfront_price
        discount = Decimal("0.00")
        coupon = None

        if coupon_code:
            coupon = DiscountCoupon.objects.filter(code__iexact=coupon_code.strip()).first()
            if not coupon:
                raise ValueError("Invalid coupon code.")
            
            is_valid, reason = coupon.is_valid_for(pricing.plan, subtotal)
            if not is_valid:
                raise ValueError(reason)

            discount = coupon.calculate_discount(subtotal)

        final_amount = max(Decimal("0.00"), subtotal - discount)
        return subtotal, discount, final_amount, coupon

    @classmethod
    def activate_or_extend_subscription(cls, business, pricing: PlanDurationPricing, transaction_obj: PaymentTransaction = None, **kwargs):
        """
        Activates or extends the pharmacy's Subscription for the duration purchased.
        Wrapped in atomic transaction to prevent inconsistent billing states.
        """
        transaction_record = transaction_obj or kwargs.get("transaction")
        with transaction.atomic():
            subscription, _ = Subscription.objects.get_or_create(
                business=business,
                defaults={
                    "plan": pricing.plan,
                    "status": SubscriptionStatus.TRIAL,
                    "trial_starts_at": timezone.now(),
                    "trial_ends_at": timezone.now() + timedelta(days=14),
                }
            )

            now = timezone.now()
            months_to_add = pricing.duration_months
            # Duration days mapping
            days_to_add = (
                365 if months_to_add == 12 else (
                    730 if months_to_add == 24 else (
                        1095 if months_to_add == 36 else months_to_add * 30
                    )
                )
            )

            # If already active and current_period_end is in the future, extend from current_period_end
            if subscription.status == SubscriptionStatus.ACTIVE and subscription.current_period_end and subscription.current_period_end > now:
                start_date = subscription.current_period_start or now
                end_date = subscription.current_period_end + timedelta(days=days_to_add)
            else:
                start_date = now
                end_date = now + timedelta(days=days_to_add)

            subscription.plan = pricing.plan
            subscription.status = SubscriptionStatus.ACTIVE
            subscription.current_period_start = start_date
            subscription.current_period_end = end_date
            subscription.save(update_fields=["plan", "status", "current_period_start", "current_period_end", "updated_at"])

            # If the purchased plan covers multiple businesses, sync other businesses owned by this owner
            owner = getattr(business, "owner", None)
            max_biz = pricing.plan.limits.get("max_businesses", 1) if pricing.plan and pricing.plan.limits else 1
            if owner and max_biz > 1:
                other_subs = Subscription.objects.filter(business__owner=owner).exclude(business=business)
                other_subs.update(
                    plan=pricing.plan,
                    status=SubscriptionStatus.ACTIVE,
                    current_period_start=start_date,
                    current_period_end=end_date,
                )

            if transaction_record:
                transaction_record.subscription = subscription
                transaction_record.save(update_fields=["subscription"])

                # If coupon was used, increment its used count
                if transaction_record.coupon:
                    transaction_record.coupon.used_count += 1
                    transaction_record.coupon.save(update_fields=["used_count"])

            return subscription
