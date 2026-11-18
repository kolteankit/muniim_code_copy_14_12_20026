from decimal import Decimal
from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from platform_admin.models import Plan, Subscription
from .models import PlanDurationPricing, DiscountCoupon, PaymentTransaction


class PlanDurationPricingSerializer(serializers.ModelSerializer):
    duration_type_display = serializers.CharField(source="get_duration_type_display", read_only=True)
    effective_monthly_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    savings_amount = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    savings_percentage = serializers.FloatField(read_only=True)

    class Meta:
        model = PlanDurationPricing
        fields = [
            "id",
            "duration_type",
            "duration_type_display",
            "duration_months",
            "upfront_price",
            "effective_monthly_price",
            "savings_amount",
            "savings_percentage",
            "badge_text",
            "is_active",
            "sort_order",
        ]


class PublicPlanCardSerializer(serializers.ModelSerializer):
    duration_pricings = serializers.SerializerMethodField()

    class Meta:
        model = Plan
        fields = [
            "id",
            "code",
            "name",
            "description",
            "price_amount",
            "currency",
            "limits",
            "entitlements",
            "duration_pricings",
        ]

    @extend_schema_field(PlanDurationPricingSerializer(many=True))
    def get_duration_pricings(self, obj):
        active_pricings = obj.duration_pricings.filter(is_active=True).order_by("sort_order", "duration_months")
        return PlanDurationPricingSerializer(active_pricings, many=True).data


class ValidateCouponSerializer(serializers.Serializer):
    coupon_code = serializers.CharField(max_length=50, required=True)
    pricing_id = serializers.UUIDField(required=True)


class CreateOrderRequestSerializer(serializers.Serializer):
    pricing_id = serializers.UUIDField(required=True)
    coupon_code = serializers.CharField(max_length=50, required=False, allow_blank=True, allow_null=True)


class VerifyPaymentRequestSerializer(serializers.Serializer):
    razorpay_order_id = serializers.CharField(max_length=100, required=True)
    razorpay_payment_id = serializers.CharField(max_length=100, required=True)
    razorpay_signature = serializers.CharField(max_length=255, required=True)


class MySubscriptionSerializer(serializers.ModelSerializer):
    plan_name = serializers.CharField(source="plan.name", read_only=True)
    plan_code = serializers.CharField(source="plan.code", read_only=True)
    limits = serializers.JSONField(source="plan.limits", read_only=True)
    entitlements = serializers.JSONField(source="plan.entitlements", read_only=True)
    is_trial_active = serializers.BooleanField(read_only=True)
    days_remaining = serializers.SerializerMethodField()

    class Meta:
        model = Subscription
        fields = [
            "id",
            "status",
            "plan_name",
            "plan_code",
            "limits",
            "entitlements",
            "trial_starts_at",
            "trial_ends_at",
            "current_period_start",
            "current_period_end",
            "is_trial_active",
            "days_remaining",
        ]

    @extend_schema_field(serializers.IntegerField())
    def get_days_remaining(self, obj) -> int:
        from django.utils import timezone
        now = timezone.now()
        target_date = obj.trial_ends_at if obj.status == "TRIAL" else obj.current_period_end
        if target_date and target_date > now:
            return (target_date - now).days
        return 0

