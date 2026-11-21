import uuid
from decimal import Decimal
from django.db import models
from django.utils import timezone
from django.core.exceptions import ValidationError


class DurationType(models.TextChoices):
    FOURTEEN_DAYS = "14_DAYS", "14 Days"
    ONE_MONTH = "1_MONTH", "1 Month"
    THREE_MONTHS = "3_MONTHS", "3 Months"
    SIX_MONTHS = "6_MONTHS", "6 Months"
    ONE_YEAR = "1_YEAR", "1 Year"
    TWO_YEARS = "2_YEARS", "2 Years"
    THREE_YEARS = "3_YEARS", "3 Years"


class PlanDurationPricing(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plan = models.ForeignKey(
        "platform_admin.Plan",
        on_delete=models.CASCADE,
        related_name="duration_pricings",
        help_text="The tier (Starter, Growth, Business) this price applies to.",
    )
    duration_type = models.CharField(
        max_length=20,
        choices=DurationType.choices,
        help_text="Term length choice for the user.",
    )
    duration_months = models.PositiveIntegerField(
        help_text="Exact duration in months (1, 3, 6, 12, 24, 36)."
    )
    upfront_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Total upfront amount paid by the customer in INR. (Fully editable by Admin).",
    )
    badge_text = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        help_text="Psychological tag e.g. Recommended, Best Value, Max Savings.",
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Toggle visibility on the public pricing page.",
    )
    sort_order = models.PositiveIntegerField(
        default=0,
        help_text="Order in which durations are shown (1M -> 3Y).",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["plan__sort_order", "sort_order", "duration_months"]
        constraints = [
            models.UniqueConstraint(
                fields=["plan", "duration_type"],
                name="unique_plan_duration_pricing",
            )
        ]
        verbose_name = "Plan Duration Pricing"
        verbose_name_plural = "Plan Duration Pricings"

    def __str__(self):
        return f"{self.plan.name} - {self.get_duration_type_display()} (₹{self.upfront_price})"

    @property
    def effective_monthly_price(self) -> Decimal:
        """Calculates effective per-month price for Hostinger-style display."""
        if not self.duration_months:
            return self.upfront_price
        return round(self.upfront_price / Decimal(self.duration_months), 2)

    @property
    def base_total_price(self) -> Decimal:
        """Total price if customer paid base monthly price month-by-month."""
        base_monthly = self.plan.price_amount
        return round(base_monthly * Decimal(self.duration_months), 2)

    @property
    def savings_amount(self) -> Decimal:
        """Total ₹ saved compared to paying month-by-month."""
        base = self.base_total_price
        if base > self.upfront_price:
            return round(base - self.upfront_price, 2)
        return Decimal("0.00")

    @property
    def savings_percentage(self) -> float:
        """Savings percentage for badge display."""
        base = self.base_total_price
        if base > self.upfront_price and base > 0:
            return round(float((base - self.upfront_price) / base) * 100, 1)
        return 0.0


class DiscountType(models.TextChoices):
    PERCENTAGE = "PERCENTAGE", "Percentage (%)"
    FLAT = "FLAT", "Flat Amount (₹)"


class DiscountCoupon(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(
        max_length=50,
        unique=True,
        db_index=True,
        help_text="Promo code entered by user (e.g. DIWALI20, WELCOME500).",
    )
    description = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Internal note or user-facing description.",
    )
    discount_type = models.CharField(
        max_length=20,
        choices=DiscountType.choices,
        default=DiscountType.PERCENTAGE,
    )
    discount_value = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Value of discount (e.g. 20.00 for 20% or 500.00 for ₹500 flat).",
    )
    min_order_value = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text="Minimum upfront order amount required to use this coupon.",
    )
    max_discount_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Cap on percentage discounts (e.g. max ₹1000 off). Null for unlimited.",
    )
    valid_from = models.DateTimeField(default=timezone.now)
    valid_to = models.DateTimeField()
    max_uses = models.PositiveIntegerField(
        default=100,
        help_text="Maximum total times this coupon can be redeemed.",
    )
    used_count = models.PositiveIntegerField(
        default=0,
        help_text="How many times this coupon has been successfully used.",
    )
    applicable_plans = models.ManyToManyField(
        "platform_admin.Plan",
        blank=True,
        related_name="applicable_coupons",
        help_text="Leave blank to make valid for all plans.",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Discount Coupon"
        verbose_name_plural = "Discount Coupons"

    def __str__(self):
        val_str = f"{self.discount_value}%" if self.discount_type == DiscountType.PERCENTAGE else f"₹{self.discount_value}"
        return f"{self.code} ({val_str} off)"

    def is_valid_for(self, plan, order_amount: Decimal) -> tuple[bool, str]:
        """Validates if coupon can be applied to this plan and amount."""
        now = timezone.now()
        if not self.is_active:
            return False, "This coupon is inactive."
        if now < self.valid_from or now > self.valid_to:
            return False, "This coupon has expired or is not yet active."
        if self.used_count >= self.max_uses:
            return False, "This coupon redemption limit has been reached."
        if order_amount < self.min_order_value:
            return False, f"Minimum order amount of ₹{self.min_order_value} required for this coupon."
        if self.applicable_plans.exists() and not self.applicable_plans.filter(id=plan.id).exists():
            return False, f"This coupon is not valid for the {plan.name} plan."
        return True, ""

    def calculate_discount(self, order_amount: Decimal) -> Decimal:
        """Calculates exact discount amount in INR."""
        if self.discount_type == DiscountType.PERCENTAGE:
            discount = (order_amount * self.discount_value) / Decimal("100.00")
            if self.max_discount_amount and discount > self.max_discount_amount:
                discount = self.max_discount_amount
        else:
            discount = min(self.discount_value, order_amount)
        return round(discount, 2)


class PaymentStatus(models.TextChoices):
    INITIATED = "INITIATED", "Initiated"
    SUCCESS = "SUCCESS", "Success"
    FAILED = "FAILED", "Failed"


class PaymentTransaction(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    business = models.ForeignKey(
        "tenants.Business",
        on_delete=models.CASCADE,
        related_name="payment_transactions",
    )
    subscription = models.ForeignKey(
        "platform_admin.Subscription",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transactions",
    )
    pricing = models.ForeignKey(
        PlanDurationPricing,
        on_delete=models.PROTECT,
        related_name="transactions",
    )
    coupon = models.ForeignKey(
        DiscountCoupon,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transactions",
    )
    razorpay_order_id = models.CharField(
        max_length=100,
        unique=True,
        db_index=True,
        help_text="Order ID returned by Razorpay Orders API (e.g. order_OPQ12345).",
    )
    razorpay_payment_id = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        db_index=True,
        help_text="Payment ID returned by Razorpay Checkout (e.g. pay_XYZ67890).",
    )
    razorpay_signature = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text="Cryptographic HMAC-SHA256 signature returned by Razorpay for verification.",
    )
    subtotal_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Original upfront price before discount.",
    )
    discount_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text="Discount applied via coupon.",
    )
    prorated_credit = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text="Prorated credit deducted from unused days of previous plan.",
    )
    final_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Final payable amount charged to customer via Razorpay.",
    )
    currency = models.CharField(max_length=10, default="INR")
    status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.INITIATED,
        db_index=True,
    )
    error_reason = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Payment Transaction"
        verbose_name_plural = "Payment Transactions"

    def __str__(self):
        return f"{self.business.name} - ₹{self.final_amount} ({self.status}) [{self.razorpay_order_id}]"

