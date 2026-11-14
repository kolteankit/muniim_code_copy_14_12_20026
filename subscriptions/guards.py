from datetime import timedelta
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from platform_admin.models import Plan, Subscription, SubscriptionStatus
from tenants.models import Business, BusinessMember, Location
from catalog.models import Product
from sales.models import Invoice


class SubscriptionGuard:
    @classmethod
    def get_or_create_default_subscription(cls, business) -> Subscription:
        """
        Retrieves active subscription or automatically enrolls in a 14-day Free Trial of Trial Plan.
        Ensures existing and new businesses are never locked out accidentally.
        """
        subscription = Subscription.objects.filter(business=business).select_related("plan").first()
        if not subscription:
            trial_plan = Plan.objects.filter(code="trial").first()
            if not trial_plan:
                trial_plan, _ = Plan.objects.get_or_create(
                    code="trial",
                    defaults={
                        "name": "Trial Plan",
                        "description": "14-Day Free Trial for exploring all features of Muniim ERP.",
                        "price_amount": 0,
                        "status": "ACTIVE",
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
                    },
                )
            now = timezone.now()
            subscription = Subscription.objects.create(
                business=business,
                plan=trial_plan,
                status=SubscriptionStatus.TRIAL,
                trial_starts_at=now,
                trial_ends_at=now + timedelta(days=14),
            )
        return subscription

    @classmethod
    def check_subscription_active(cls, business_id) -> Subscription | None:
        """
        Verifies that the business has an active subscription or valid trial.
        Returns Subscription if configured, or None if no subscription is attached.
        Raises PermissionDenied if the subscription is expired, past due, or cancelled.
        """
        sub = (
            Subscription.objects.filter(business_id=business_id, business__is_active=True)
            .select_related("plan", "business")
            .first()
        )
        if not sub:
            return None

        now = timezone.now()

        if sub.status == SubscriptionStatus.TRIAL:
            if sub.trial_ends_at and sub.trial_ends_at < now:
                sub.status = SubscriptionStatus.EXPIRED
                sub.save(update_fields=["status"])
                raise PermissionDenied(
                    "Your 14-day Free Trial has expired. Please choose a subscription plan to continue billing."
                )
        elif sub.status == SubscriptionStatus.ACTIVE:
            if sub.current_period_end and sub.current_period_end < now:
                sub.status = SubscriptionStatus.EXPIRED
                sub.save(update_fields=["status"])
                raise PermissionDenied(
                    "Your subscription has expired. Please renew your plan to continue."
                )
        elif sub.status in [
            SubscriptionStatus.EXPIRED,
            SubscriptionStatus.PAST_DUE,
            SubscriptionStatus.CANCELLED,
        ]:
            raise PermissionDenied(
                "Your subscription is inactive. Please renew your plan to continue."
            )
        return sub

    @classmethod
    def check_business_limit(cls, user):
        """
        Enforces maximum businesses owned by this user based on their highest subscription tier.
        """
        if not user or not user.is_authenticated:
            return

        if getattr(user, "is_superuser", False) or getattr(user, "is_staff", False):
            return

        owned_businesses = Business.objects.filter(owner=user, is_active=True)
        current_count = owned_businesses.count()

        if current_count == 0:
            return

        subs = Subscription.objects.filter(business__in=owned_businesses).select_related("plan")
        if not subs.exists():
            return

        # Find maximum allowed businesses across any existing plans owned by this user
        max_allowed = 1
        for sub in subs:
            if sub.plan and sub.plan.limits:
                plan_max = sub.plan.limits.get("max_businesses", 1)
                if plan_max > max_allowed:
                    max_allowed = plan_max

        if current_count >= max_allowed:
            raise PermissionDenied(
                f"You have reached your limit of {max_allowed} business(es). Upgrade your plan to manage more businesses."
            )

    @classmethod
    def check_branch_limit(cls, business_id):
        """
        Enforces maximum branches (Location) for this business.
        """
        sub = cls.check_subscription_active(business_id)
        if not sub:
            return

        max_branches = (
            sub.plan.limits.get("max_branches", 1)
            if sub.plan and sub.plan.limits
            else 1
        )

        active_branches = Location.objects.filter(
            business_id=business_id, is_active=True
        ).count()
        if active_branches >= max_branches:
            raise PermissionDenied(
                f"Your {sub.plan.name} plan allows a maximum of {max_branches} branch(es). "
                "Upgrade to Growth or Business to add more locations."
            )

    @classmethod
    def check_staff_limit(cls, business_id):
        """
        Enforces maximum staff logins (BusinessMember) for this business.
        """
        sub = cls.check_subscription_active(business_id)
        if not sub:
            return

        max_staff = (
            sub.plan.limits.get("max_staff", 2)
            if sub.plan and sub.plan.limits
            else 2
        )

        active_members = BusinessMember.objects.filter(
            business_id=business_id, is_active=True
        ).count()
        if active_members >= max_staff:
            raise PermissionDenied(
                f"Your {sub.plan.name} plan allows a maximum of {max_staff} staff logins. "
                "Upgrade to Growth or Business to invite more team members."
            )

    @classmethod
    def check_product_limit(cls, business_id):
        """
        Enforces maximum catalog products/SKUs.
        """
        sub = cls.check_subscription_active(business_id)
        if not sub:
            return

        max_products = (
            sub.plan.limits.get("max_products", 1000)
            if sub.plan and sub.plan.limits
            else 1000
        )

        active_products = Product.objects.filter(
            business_id=business_id, is_active=True
        ).count()
        if active_products >= max_products:
            raise PermissionDenied(
                f"Your {sub.plan.name} plan allows a maximum of {max_products} products. "
                "Upgrade to Growth or Business to add more medicines."
            )

    @classmethod
    def check_monthly_invoice_limit(cls, business_id):
        """
        Enforces maximum invoices generated in the current calendar month.
        """
        sub = cls.check_subscription_active(business_id)
        if not sub:
            return

        max_invoices = (
            sub.plan.limits.get("max_invoices_per_month", 500)
            if sub.plan and sub.plan.limits
            else 500
        )

        now = timezone.now()
        month_invoices_count = Invoice.objects.filter(
            business_id=business_id,
            is_active=True,
            created_at__year=now.year,
            created_at__month=now.month,
        ).count()

        if month_invoices_count >= max_invoices:
            raise PermissionDenied(
                f"You have reached your monthly limit of {max_invoices} invoices for your {sub.plan.name} plan. "
                "Upgrade to Growth or Business for higher billing limits."
            )

    @classmethod
    def check_feature_entitlement(cls, business_id, feature_code: str):
        """
        Checks if a feature is enabled for the plan (e.g. top_selling_products).
        """
        sub = cls.check_subscription_active(business_id)
        if not sub:
            return

        if sub.plan and sub.plan.entitlements:
            is_allowed = sub.plan.entitlements.get(feature_code, False)
            if not is_allowed:
                feature_name = feature_code.replace("_", " ").title()
                raise PermissionDenied(
                    f"The feature '{feature_name}' is not available on your {sub.plan.name} plan. "
                    "Please upgrade to Growth or Business."
                )

    @classmethod
    def get_analytics_cutoff_date(cls, business_id):
        """
        Returns earliest date for analytics queries based on retention days (30, 90, or None).
        """
        sub = (
            Subscription.objects.filter(business_id=business_id, business__is_active=True)
            .select_related("plan")
            .first()
        )
        if not sub or not sub.plan or not sub.plan.limits:
            return None
        retention_days = sub.plan.limits.get("analytics_retention_days", 30)
        if retention_days is None or retention_days >= 999:
            return None
        return (timezone.now() - timedelta(days=retention_days)).date()

