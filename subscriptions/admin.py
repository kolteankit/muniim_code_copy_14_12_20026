from django.contrib import admin
from .models import PlanDurationPricing, DiscountCoupon, PaymentTransaction


@admin.register(PlanDurationPricing)
class PlanDurationPricingAdmin(admin.ModelAdmin):
    list_display = [
        "plan",
        "duration_type",
        "duration_months",
        "upfront_price",
        "effective_monthly_display",
        "savings_display",
        "badge_text",
        "is_active",
        "sort_order",
    ]
    list_filter = ["plan", "duration_type", "is_active"]
    list_editable = ["upfront_price", "badge_text", "is_active", "sort_order"]
    search_fields = ["plan__name", "badge_text"]
    ordering = ["plan__sort_order", "sort_order", "duration_months"]

    @admin.display(description="Effective / Mo")
    def effective_monthly_display(self, obj):
        return f"₹{obj.effective_monthly_price}/mo"

    @admin.display(description="Savings")
    def savings_display(self, obj):
        savings = obj.savings_amount
        if savings > 0:
            return f"Save ₹{savings} ({obj.savings_percentage}%)"
        return "—"


@admin.register(DiscountCoupon)
class DiscountCouponAdmin(admin.ModelAdmin):
    list_display = [
        "code",
        "discount_type",
        "discount_value",
        "min_order_value",
        "used_count",
        "max_uses",
        "valid_from",
        "valid_to",
        "is_active",
    ]
    list_filter = ["discount_type", "is_active"]
    search_fields = ["code", "description"]
    filter_horizontal = ["applicable_plans"]
    readonly_fields = ["used_count", "created_at", "updated_at"]


@admin.register(PaymentTransaction)
class PaymentTransactionAdmin(admin.ModelAdmin):
    list_display = [
        "razorpay_order_id",
        "business",
        "pricing",
        "prorated_credit",
        "final_amount",
        "status",
        "razorpay_payment_id",
        "created_at",
    ]
    list_filter = ["status", "currency", "created_at"]
    search_fields = [
        "razorpay_order_id",
        "razorpay_payment_id",
        "business__name",
    ]
    readonly_fields = [
        "id",
        "business",
        "subscription",
        "pricing",
        "coupon",
        "razorpay_order_id",
        "razorpay_payment_id",
        "razorpay_signature",
        "subtotal_amount",
        "discount_amount",
        "prorated_credit",
        "final_amount",
        "currency",
        "status",
        "error_reason",
        "created_at",
        "updated_at",
    ]

