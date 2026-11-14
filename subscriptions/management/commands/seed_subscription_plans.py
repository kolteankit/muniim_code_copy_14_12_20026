from decimal import Decimal
from django.core.management.base import BaseCommand
from platform_admin.models import Plan, PlanStatus, BillingInterval
from subscriptions.models import PlanDurationPricing, DurationType, DiscountCoupon, DiscountType
from django.utils import timezone
from datetime import timedelta


class Command(BaseCommand):
    help = "Seeds standard Starter, Growth, and Business plans and all 6 duration pricing options."

    def handle(self, *args, **options):
        self.stdout.write("Seeding Subscription Plans and Pricing Matrix...")

        # 1. Define the 4 Packages (Trial + 3 Commercial Tiers)
        plans_data = [
            {
                "code": "trial",
                "name": "Trial Plan",
                "description": "14-Day Free Trial for exploring all features of Muniim ERP.",
                "price_amount": Decimal("0.00"),
                "billing_interval": BillingInterval.MONTHLY,
                "trial_days": 14,
                "sort_order": 0,
                "limits": {
                    "max_businesses": 2,
                    "max_branches": 2,
                    "max_staff": 2,
                    "max_invoices_per_month": 50,
                    "max_products": 200,
                    "analytics_retention_days": None,
                },
                "entitlements": {
                    "dashboard_summary": True,
                    "today_sales": True,
                    "recent_invoices": True,
                    "stock_report": True,
                    "monthly_sales": True,
                    "top_selling_products": True,
                },
                "pricings": [
                    {
                        "duration_type": DurationType.FOURTEEN_DAYS,
                        "months": 0,
                        "price": Decimal("0.00"),
                        "badge": "Free 14 Days",
                        "order": 1,
                    }
                ],
            },
            {
                "code": "starter",
                "name": "Starter",
                "description": "For small pharmacies and individual businesses.",
                "price_amount": Decimal("399.00"),
                "billing_interval": BillingInterval.MONTHLY,
                "trial_days": 14,
                "sort_order": 1,
                "limits": {
                    "max_businesses": 1,
                    "max_branches": 1,
                    "max_staff": 2,
                    "max_invoices_per_month": 500,
                    "max_products": 1000,
                    "analytics_retention_days": 30,
                },
                "entitlements": {
                    "dashboard_summary": True,
                    "today_sales": True,
                    "recent_invoices": True,
                    "stock_report": True,
                    "monthly_sales": True,
                    "top_selling_products": False,
                },
                "pricings": [
                    {"duration_type": DurationType.ONE_MONTH, "months": 1, "price": Decimal("399.00"), "badge": None, "order": 1},
                    {"duration_type": DurationType.THREE_MONTHS, "months": 3, "price": Decimal("1099.00"), "badge": None, "order": 2},
                    {"duration_type": DurationType.SIX_MONTHS, "months": 6, "price": Decimal("1999.00"), "badge": "Popular", "order": 3},
                    {"duration_type": DurationType.ONE_YEAR, "months": 12, "price": Decimal("3999.00"), "badge": "Recommended", "order": 4},
                    {"duration_type": DurationType.TWO_YEARS, "months": 24, "price": Decimal("6999.00"), "badge": "Best Value", "order": 5},
                    {"duration_type": DurationType.THREE_YEARS, "months": 36, "price": Decimal("9999.00"), "badge": "Max Savings", "order": 6},
                ],
            },
            {
                "code": "growth",
                "name": "Growth",
                "description": "Recommended for growing pharmacies and multi-branch businesses.",
                "price_amount": Decimal("799.00"),
                "billing_interval": BillingInterval.MONTHLY,
                "trial_days": 14,
                "sort_order": 2,
                "limits": {
                    "max_businesses": 3,
                    "max_branches": 3,
                    "max_staff": 5,
                    "max_invoices_per_month": 3000,
                    "max_products": 10000,
                    "analytics_retention_days": 90,
                },
                "entitlements": {
                    "dashboard_summary": True,
                    "today_sales": True,
                    "recent_invoices": True,
                    "stock_report": True,
                    "monthly_sales": True,
                    "top_selling_products": True,
                },
                "pricings": [
                    {"duration_type": DurationType.ONE_MONTH, "months": 1, "price": Decimal("799.00"), "badge": None, "order": 1},
                    {"duration_type": DurationType.THREE_MONTHS, "months": 3, "price": Decimal("2199.00"), "badge": None, "order": 2},
                    {"duration_type": DurationType.SIX_MONTHS, "months": 6, "price": Decimal("3999.00"), "badge": "Popular", "order": 3},
                    {"duration_type": DurationType.ONE_YEAR, "months": 12, "price": Decimal("7499.00"), "badge": "Recommended", "order": 4},
                    {"duration_type": DurationType.TWO_YEARS, "months": 24, "price": Decimal("12999.00"), "badge": "Best Value", "order": 5},
                    {"duration_type": DurationType.THREE_YEARS, "months": 36, "price": Decimal("17999.00"), "badge": "Max Savings", "order": 6},
                ],
            },
            {
                "code": "business",
                "name": "Business",
                "description": "For larger pharmacies, chain operations, and high-volume multi-store owners.",
                "price_amount": Decimal("1499.00"),
                "billing_interval": BillingInterval.MONTHLY,
                "trial_days": 14,
                "sort_order": 3,
                "limits": {
                    "max_businesses": 10,
                    "max_branches": 9999,
                    "max_staff": 9999,
                    "max_invoices_per_month": 999999,
                    "max_products": 999999,
                    "analytics_retention_days": 9999,
                },
                "entitlements": {
                    "dashboard_summary": True,
                    "today_sales": True,
                    "recent_invoices": True,
                    "stock_report": True,
                    "monthly_sales": True,
                    "top_selling_products": True,
                },
                "pricings": [
                    {"duration_type": DurationType.ONE_MONTH, "months": 1, "price": Decimal("1499.00"), "badge": None, "order": 1},
                    {"duration_type": DurationType.THREE_MONTHS, "months": 3, "price": Decimal("4099.00"), "badge": None, "order": 2},
                    {"duration_type": DurationType.SIX_MONTHS, "months": 6, "price": Decimal("7499.00"), "badge": "Popular", "order": 3},
                    {"duration_type": DurationType.ONE_YEAR, "months": 12, "price": Decimal("13999.00"), "badge": "Recommended", "order": 4},
                    {"duration_type": DurationType.TWO_YEARS, "months": 24, "price": Decimal("24999.00"), "badge": "Best Value", "order": 5},
                    {"duration_type": DurationType.THREE_YEARS, "months": 36, "price": Decimal("34999.00"), "badge": "Max Savings", "order": 6},
                ],
            },
        ]

        for p_data in plans_data:
            plan, created = Plan.objects.update_or_create(
                code=p_data["code"],
                defaults={
                    "name": p_data["name"],
                    "description": p_data["description"],
                    "price_amount": p_data["price_amount"],
                    "billing_interval": p_data["billing_interval"],
                    "trial_days": p_data["trial_days"],
                    "sort_order": p_data["sort_order"],
                    "status": PlanStatus.ACTIVE,
                    "limits": p_data["limits"],
                    "entitlements": p_data["entitlements"],
                },
            )
            action_str = "Created" if created else "Updated"
            self.stdout.write(f"  {action_str} Plan: {plan.name}")

            for pr in p_data["pricings"]:
                pricing, pr_created = PlanDurationPricing.objects.update_or_create(
                    plan=plan,
                    duration_type=pr["duration_type"],
                    defaults={
                        "duration_months": pr["months"],
                        "upfront_price": pr["price"],
                        "badge_text": pr["badge"],
                        "sort_order": pr["order"],
                        "is_active": True,
                    },
                )
                self.stdout.write(f"    - {pricing.get_duration_type_display()}: ₹{pricing.upfront_price} (Effective: ₹{pricing.effective_monthly_price}/mo, Save: ₹{pricing.savings_amount})")

        # 2. Seed a sample discount coupon for testing
        coupon, c_created = DiscountCoupon.objects.update_or_create(
            code="WELCOME10",
            defaults={
                "description": "10% Welcome Discount for early pharmacies",
                "discount_type": DiscountType.PERCENTAGE,
                "discount_value": Decimal("10.00"),
                "min_order_value": Decimal("300.00"),
                "max_discount_amount": Decimal("1000.00"),
                "valid_from": timezone.now() - timedelta(days=1),
                "valid_to": timezone.now() + timedelta(days=365),
                "max_uses": 500,
                "is_active": True,
            },
        )
        self.stdout.write(self.style.SUCCESS(f"Successfully seeded plans, duration matrix, and sample coupon '{coupon.code}'!"))

