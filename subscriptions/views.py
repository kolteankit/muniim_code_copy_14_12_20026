import logging
from decimal import Decimal
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from drf_spectacular.utils import extend_schema, OpenApiResponse
from decouple import config

from core.permissions import IsBusinessMember
from tenants.models import Business
from platform_admin.models import Plan, Subscription, SubscriptionStatus
from .models import PlanDurationPricing, DiscountCoupon, PaymentTransaction, PaymentStatus
from .serializers import (
    PublicPlanCardSerializer,
    ValidateCouponSerializer,
    CreateOrderRequestSerializer,
    VerifyPaymentRequestSerializer,
    MySubscriptionSerializer,
)
from .services import RazorpayService, BillingService

logger = logging.getLogger(__name__)


@extend_schema(
    tags=["Billing & Subscriptions"],
    summary="List available subscription packages & durations",
    description="Returns Starter, Growth, and Business tiers along with their 1M, 3M, 6M, 1Y, 2Y, 3Y duration pricing cards, effective monthly rates, and savings.",
    responses={200: PublicPlanCardSerializer(many=True)},
)
class PublicPlansListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        plans = Plan.objects.filter(status="ACTIVE").prefetch_related("duration_pricings").order_by("sort_order")
        serializer = PublicPlanCardSerializer(plans, many=True)
        return Response({
            "success": True,
            "data": serializer.data,
        }, status=status.HTTP_200_OK)


@extend_schema(
    tags=["Billing & Subscriptions"],
    summary="Validate promo coupon code & preview checkout",
    description="Validates a promo discount coupon against a chosen plan duration, calculates prorated credit for unused days of existing plan (if upgrading), and returns the checkout breakdown.",
    request=ValidateCouponSerializer,
    responses={
        200: OpenApiResponse(description="Checkout calculation returned successfully."),
        400: OpenApiResponse(description="Invalid or expired coupon."),
    },
)
class ValidateCouponAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ValidateCouponSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        pricing_id = serializer.validated_data["pricing_id"]
        coupon_code = serializer.validated_data.get("coupon_code")

        pricing = PlanDurationPricing.objects.filter(id=pricing_id, is_active=True).select_related("plan").first()
        if not pricing:
            return Response(
                {"success": False, "message": "Pricing option not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if pricing.plan.code == "trial" or pricing.upfront_price <= Decimal("0"):
            return Response(
                {"success": False, "message": "Coupons cannot be applied to the Free Trial plan."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        business_id = getattr(request, "business_id", None)
        business = Business.objects.filter(id=business_id, is_active=True).first() if business_id else None

        try:
            subtotal, discount, prorated_credit, final_amount, coupon, proration_info = BillingService.calculate_checkout_price(
                pricing, business=business, coupon_code=coupon_code
            )
        except ValueError as e:
            return Response(
                {"success": False, "message": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        coupon_msg = f"Coupon '{coupon.code}' applied successfully!" if coupon else "Checkout calculation preview."
        resp_data = {
            "coupon_code": coupon.code if coupon else None,
            "subtotal_amount": subtotal,
            "discount_amount": discount,
            "prorated_credit": prorated_credit,
            "final_amount": final_amount,
            "currency": "INR",
        }
        if proration_info:
            resp_data["proration_details"] = proration_info

        return Response({
            "success": True,
            "message": coupon_msg,
            "data": resp_data,
        }, status=status.HTTP_200_OK)


@extend_schema(
    tags=["Billing & Subscriptions"],
    summary="Create Razorpay Order for checkout",
    description="Securely calculates upfront amount from the database, generates a Razorpay Order ID, and logs the initiated transaction.",
    request=CreateOrderRequestSerializer,
    responses={
        200: OpenApiResponse(description="Razorpay order created successfully."),
        400: OpenApiResponse(description="Validation or calculation error."),
    },
)
class CreateRazorpayOrderAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def post(self, request):
        business_id = getattr(request, "business_id", None)
        business = Business.objects.filter(id=business_id, is_active=True).first()
        if not business:
            return Response(
                {"success": False, "message": "Business not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = CreateOrderRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        pricing_id = serializer.validated_data["pricing_id"]
        coupon_code = serializer.validated_data.get("coupon_code")

        pricing = PlanDurationPricing.objects.filter(id=pricing_id, is_active=True).select_related("plan").first()
        if not pricing:
            return Response(
                {"success": False, "message": "Invalid pricing selection."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if pricing.plan.code == "trial" or pricing.upfront_price <= Decimal("0"):
            return Response(
                {
                    "success": False,
                    "message": "Trial plan is free and cannot be purchased. It is automatically active for 14 days upon business creation.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            subtotal, discount, prorated_credit, final_amount, coupon, proration_info = BillingService.calculate_checkout_price(
                pricing, business=business, coupon_code=coupon_code
            )
        except ValueError as e:
            return Response(
                {"success": False, "message": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # If 100% discount / credit applied (amount <= 0), activate subscription immediately without payment gateway
        if final_amount <= Decimal("0.00"):
            order_id = f"free_{business.id.hex[:8]}_{timezone.now().strftime('%Y%m%d%H%M%S')}"
            transaction = PaymentTransaction.objects.create(
                business=business,
                pricing=pricing,
                coupon=coupon,
                razorpay_order_id=order_id,
                subtotal_amount=subtotal,
                discount_amount=discount,
                prorated_credit=prorated_credit,
                final_amount=Decimal("0.00"),
                currency="INR",
                status=PaymentStatus.SUCCESS,
            )
            subscription = BillingService.activate_or_extend_subscription(
                business=business,
                pricing=pricing,
                transaction_obj=transaction,
            )
            resp_data = {
                "is_free": True,
                "plan_name": subscription.plan.name,
                "status": subscription.status,
                "active_until": subscription.current_period_end,
                "subtotal_amount": subtotal,
                "discount_amount": discount,
                "prorated_credit": prorated_credit,
                "final_amount": Decimal("0.00"),
            }
            if proration_info:
                resp_data["proration_details"] = proration_info

            return Response({
                "success": True,
                "message": f"Upgrade applied successfully! Your {pricing.plan.name} plan is now active.",
                "data": resp_data,
            }, status=status.HTTP_201_CREATED)

        # Call Razorpay Orders API
        receipt = f"rcpt_{business.id.hex[:8]}_{pricing.duration_months}m"
        notes = {
            "business_id": str(business.id),
            "business_name": business.name,
            "plan_code": pricing.plan.code,
            "duration": pricing.get_duration_type_display(),
            "prorated_credit": str(prorated_credit),
        }

        try:
            rzp_order = RazorpayService.create_order(
                amount_inr=final_amount,
                receipt=receipt,
                notes=notes,
            )
        except Exception as e:
            logger.exception("Failed to create Razorpay order for business %s: %s", business.id, e)
            return Response(
                {"success": False, "message": f"Payment gateway error: {str(e)}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        order_id = rzp_order.get("id")

        # Record initiated transaction in database
        transaction = PaymentTransaction.objects.create(
            business=business,
            pricing=pricing,
            coupon=coupon,
            razorpay_order_id=order_id,
            subtotal_amount=subtotal,
            discount_amount=discount,
            prorated_credit=prorated_credit,
            final_amount=final_amount,
            currency="INR",
            status=PaymentStatus.INITIATED,
        )

        key_id = config("KEY_ID", default="")

        resp_data = {
            "razorpay_order_id": order_id,
            "amount": final_amount,
            "amount_paise": int(final_amount * Decimal("100")),
            "currency": "INR",
            "key_id": key_id,
            "business_name": business.name,
            "plan_name": pricing.plan.name,
            "duration_display": pricing.get_duration_type_display(),
            "subtotal_amount": subtotal,
            "discount_amount": discount,
            "prorated_credit": prorated_credit,
        }
        if proration_info:
            resp_data["proration_details"] = proration_info

        return Response({
            "success": True,
            "message": "Order created successfully. Proceed to Razorpay Checkout.",
            "data": resp_data,
        }, status=status.HTTP_201_CREATED)


@extend_schema(
    tags=["Billing & Subscriptions"],
    summary="Verify Razorpay payment & activate subscription",
    description="Validates cryptographic HMAC-SHA256 signature from Razorpay Checkout, marks payment as SUCCESS, and extends the business subscription validity.",
    request=VerifyPaymentRequestSerializer,
    responses={
        200: OpenApiResponse(description="Subscription activated successfully."),
        400: OpenApiResponse(description="Signature verification failed."),
    },
)
class VerifyRazorpayPaymentAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def post(self, request):
        business_id = getattr(request, "business_id", None)
        business = Business.objects.filter(id=business_id, is_active=True).first()
        if not business:
            return Response(
                {"success": False, "message": "Business not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = VerifyPaymentRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order_id = serializer.validated_data["razorpay_order_id"]
        payment_id = serializer.validated_data["razorpay_payment_id"]
        signature = serializer.validated_data["razorpay_signature"]

        transaction = PaymentTransaction.objects.filter(
            business=business,
            razorpay_order_id=order_id,
        ).first()

        if not transaction:
            return Response(
                {"success": False, "message": "Transaction record not found for this order ID."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if transaction.status == PaymentStatus.SUCCESS:
            return Response({
                "success": True,
                "message": "This payment has already been verified and processed.",
            }, status=status.HTTP_200_OK)

        # Cryptographically verify signature
        is_valid = RazorpayService.verify_signature(order_id, payment_id, signature)
        if not is_valid:
            transaction.status = PaymentStatus.FAILED
            transaction.error_reason = "Signature verification failed. Potential tampering detected."
            transaction.save(update_fields=["status", "error_reason", "updated_at"])
            logger.warning("Tampering alert: Invalid Razorpay signature for order %s", order_id)
            return Response(
                {"success": False, "message": "Payment verification failed: Invalid cryptographic signature."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Signature is authentic! Update transaction & activate subscription
        transaction.razorpay_payment_id = payment_id
        transaction.razorpay_signature = signature
        transaction.status = PaymentStatus.SUCCESS
        transaction.save(update_fields=["razorpay_payment_id", "razorpay_signature", "status", "updated_at"])

        subscription = BillingService.activate_or_extend_subscription(
            business=business,
            pricing=transaction.pricing,
            transaction=transaction,
        )

        return Response({
            "success": True,
            "message": f"Payment verified! Your {transaction.pricing.plan.name} plan is now active.",
            "data": {
                "transaction_id": str(transaction.id),
                "plan_name": subscription.plan.name,
                "status": subscription.status,
                "active_until": subscription.current_period_end,
                "amount_paid": transaction.final_amount,
                "prorated_credit": transaction.prorated_credit,
            }
        }, status=status.HTTP_200_OK)


@extend_schema(
    tags=["Billing & Subscriptions"],
    summary="Get current business subscription details",
    description="Returns the active subscription plan, trial status, expiration date, and feature limits for the business.",
    responses={200: MySubscriptionSerializer},
)
class MySubscriptionAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def get(self, request):
        business_id = getattr(request, "business_id", None)
        business = Business.objects.filter(id=business_id, is_active=True).first()
        if not business:
            return Response(
                {"success": False, "message": "Business not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        subscription = Subscription.objects.filter(business=business).select_related("plan").first()
        if not subscription:
            return Response({
                "success": True,
                "message": "No active subscription found.",
                "data": None,
            }, status=status.HTTP_200_OK)

        serializer = MySubscriptionSerializer(subscription)
        return Response({
            "success": True,
            "data": serializer.data,
        }, status=status.HTTP_200_OK)

