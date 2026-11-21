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
    def calculate_prorated_credit(cls, business, new_plan) -> tuple[Decimal, dict]:
        """
        Calculates the unused monetary value of the business's current subscription.
        Returns (prorated_credit: Decimal, proration_info: dict).

        Conditions for proration:
        1. Business must have an ACTIVE subscription.
        2. New plan is different from the current plan (plan switch / upgrade / downgrade).
           If it's the SAME plan, it's a renewal (credit is 0 and days will be extended).
        3. Current plan is not a free trial (trial has 0 paid monetary value).
        4. Current period end is in the future.
        """
        if not business or not new_plan:
            return Decimal("0.00"), {}

        subscription = getattr(business, "subscription", None)
        if not subscription:
            subscription = Subscription.objects.filter(business=business).select_related("plan").first()

        if not subscription or subscription.status != SubscriptionStatus.ACTIVE:
            return Decimal("0.00"), {}

        if subscription.plan_id == new_plan.id:
            # Renewal of the same plan: no monetary credit, days will be extended
            return Decimal("0.00"), {}

        if subscription.plan.code == "trial":
            # Free trial has zero paid monetary value
            return Decimal("0.00"), {}

        now = timezone.now()
        if not subscription.current_period_end or subscription.current_period_end <= now:
            return Decimal("0.00"), {}

        # Determine start date of current cycle and calculate full calendar days
        start_date = subscription.current_period_start or (subscription.current_period_end - timedelta(days=30))
        total_days = max(1, (subscription.current_period_end.date() - start_date.date()).days)
        remaining_days = max(0, (subscription.current_period_end.date() - now.date()).days)

        if total_days <= 0 or remaining_days <= 0:
            return Decimal("0.00"), {}

        # Find the amount actually paid for the current subscription
        last_tx = PaymentTransaction.objects.filter(
            business=business,
            subscription=subscription,
            status=PaymentStatus.SUCCESS
        ).order_by("-created_at").first()

        if not last_tx:
            last_tx = PaymentTransaction.objects.filter(
                business=business,
                status=PaymentStatus.SUCCESS
            ).order_by("-created_at").first()

        if last_tx and last_tx.final_amount > Decimal("0.00"):
            paid_amount = last_tx.final_amount
        else:
            pricing_curr = PlanDurationPricing.objects.filter(plan=subscription.plan, is_active=True).first()
            paid_amount = pricing_curr.upfront_price if pricing_curr else subscription.plan.price_amount

        if paid_amount <= Decimal("0.00"):
            return Decimal("0.00"), {}

        # Day-based proration matching user's displayed remaining_days
        daily_rate = paid_amount / Decimal(str(total_days))
        credit = round(daily_rate * Decimal(str(remaining_days)), 2)
        credit = min(credit, paid_amount)

        proration_info = {
            "previous_plan_code": subscription.plan.code,
            "previous_plan_name": subscription.plan.name,
            "paid_amount": paid_amount,
            "total_days": total_days,
            "remaining_days": remaining_days,
            "prorated_credit": credit,
        }
        return credit, proration_info

    @classmethod
    def calculate_checkout_price(
        cls,
        pricing: PlanDurationPricing,
        business=None,
        coupon_code: str = None
    ) -> tuple[Decimal, Decimal, Decimal, Decimal, DiscountCoupon | None, dict]:
        """
        Returns (subtotal, discount_amount, prorated_credit, final_amount, coupon_obj, proration_info)
        """
        subtotal = pricing.upfront_price
        discount = Decimal("0.00")
        coupon = None
        prorated_credit = Decimal("0.00")
        proration_info = {}

        if coupon_code:
            coupon = DiscountCoupon.objects.filter(code__iexact=coupon_code.strip()).first()
            if not coupon:
                raise ValueError("Invalid coupon code.")
            
            is_valid, reason = coupon.is_valid_for(pricing.plan, subtotal)
            if not is_valid:
                raise ValueError(reason)

            discount = coupon.calculate_discount(subtotal)

        amount_after_coupon = max(Decimal("0.00"), subtotal - discount)

        if business:
            raw_credit, proration_info = cls.calculate_prorated_credit(business, pricing.plan)
            prorated_credit = min(raw_credit, amount_after_coupon)
            if proration_info:
                proration_info["credit_applied"] = prorated_credit

        final_amount = max(Decimal("0.00"), amount_after_coupon - prorated_credit)
        return subtotal, discount, prorated_credit, final_amount, coupon, proration_info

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
                        1095 if months_to_add == 36 else (
                            14 if months_to_add == 0 else months_to_add * 30
                        )
                    )
                )
            )

            # Check if this is a renewal (same plan) vs plan switch (upgrade/downgrade)
            is_same_plan = (subscription.plan_id == pricing.plan_id)
            is_active_and_future = (
                subscription.status == SubscriptionStatus.ACTIVE and
                subscription.current_period_end and
                subscription.current_period_end > now
            )

            if is_active_and_future and is_same_plan:
                # Same plan renewal: extend validity from current_period_end
                start_date = subscription.current_period_start or now
                end_date = subscription.current_period_end + timedelta(days=days_to_add)
            else:
                # Plan switch (upgrade/downgrade) or new subscription:
                # The remaining days of previous plan were already credited as money discount,
                # so the new plan begins clean TODAY for the full purchased duration.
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
