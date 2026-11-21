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
    pricing_id = serializers.UUIDField(required=True)
    coupon_code = serializers.CharField(max_length=50, required=False, allow_blank=True, allow_null=True)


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
    duration_type = serializers.SerializerMethodField()
    duration_display = serializers.SerializerMethodField()
    duration_months = serializers.SerializerMethodField()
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
            "duration_type",
            "duration_display",
            "duration_months",
            "limits",
            "entitlements",
            "trial_starts_at",
            "trial_ends_at",
            "current_period_start",
            "current_period_end",
            "is_trial_active",
            "days_remaining",
        ]

    def _get_latest_pricing(self, obj):
        if hasattr(obj, "_cached_pricing"):
            return obj._cached_pricing
        last_tx = obj.transactions.filter(status="SUCCESS").select_related("pricing").order_by("-created_at").first()
        if not last_tx:
            owner = getattr(obj.business, "owner", None)
            if owner:
                last_tx = PaymentTransaction.objects.filter(
                    business__owner=owner,
                    status="SUCCESS",
                ).select_related("pricing").order_by("-created_at").first()
        obj._cached_pricing = last_tx.pricing if (last_tx and last_tx.pricing) else None
        return obj._cached_pricing

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_duration_display(self, obj) -> str | None:
        if obj.status == "TRIAL":
            return "14 Days"
        pricing = self._get_latest_pricing(obj)
        if pricing:
            return pricing.get_duration_type_display()
        if obj.current_period_start and obj.current_period_end:
            days = (obj.current_period_end.date() - obj.current_period_start.date()).days
            if days <= 16: return "14 Days"
            if days <= 35: return "1 Month"
            if days <= 100: return "3 Months"
            if days <= 200: return "6 Months"
            if days <= 400: return "1 Year"
            if days <= 800: return "2 Years"
            return "3 Years"
        return None

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_duration_type(self, obj) -> str | None:
        if obj.status == "TRIAL":
            return "14_DAYS"
        pricing = self._get_latest_pricing(obj)
        if pricing:
            return pricing.duration_type
        if obj.current_period_start and obj.current_period_end:
            days = (obj.current_period_end.date() - obj.current_period_start.date()).days
            if days <= 16: return "14_DAYS"
            if days <= 35: return "1_MONTH"
            if days <= 100: return "3_MONTHS"
            if days <= 200: return "6_MONTHS"
            if days <= 400: return "1_YEAR"
            if days <= 800: return "2_YEARS"
            return "3_YEARS"
        return None

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_duration_months(self, obj) -> int | None:
        if obj.status == "TRIAL":
            return 0
        pricing = self._get_latest_pricing(obj)
        if pricing:
            return pricing.duration_months
        if obj.current_period_start and obj.current_period_end:
            days = (obj.current_period_end.date() - obj.current_period_start.date()).days
            if days <= 16: return 0
            if days <= 35: return 1
            if days <= 100: return 3
            if days <= 200: return 6
            if days <= 400: return 12
            if days <= 800: return 24
            return 36
        return None

    @extend_schema_field(serializers.IntegerField())
    def get_days_remaining(self, obj) -> int:
        from django.utils import timezone
        now = timezone.now()
        target_date = obj.trial_ends_at if obj.status == "TRIAL" else obj.current_period_end
        if target_date and target_date > now:
            return max(0, (target_date.date() - now.date()).days)
        return 0

