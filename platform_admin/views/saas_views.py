from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from django.db.models import Count, Sum
from datetime import timedelta
from drf_spectacular.utils import extend_schema, OpenApiResponse

from tenants.models import Business
from catalog.models import Product
from sales.models import Invoice
from accounts.models import User
from subscriptions.models import DiscountCoupon, DiscountType
from ..models import (
    Plan, Subscription, SubscriptionStatus, PlanStatus,
    AuditCategory, AuditOutcome, RiskLevel
)
from ..serializers import (
    PlanSerializer, PlanCreateUpdateSerializer, SubscriptionSerializer,
    SubscriptionAssignSerializer, ExtendTrialSerializer,
    PlatformAdminCouponSerializer, PlatformAdminCouponCreateUpdateSerializer
)
from ..services.audit import AuditService
from .base import PlatformAdminBaseView
from ..permissions import IsPlatformAdminAuthenticated, platform_permission_required


class ListPlansView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/plans/
    Lists all available SaaS plans with subscriber counts.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("plans.read")]
    serializer_class = PlanSerializer

    @extend_schema(
        tags=["Platform Admin / SaaS Plans & Subscriptions"],
        operation_id="platform_admin_plans_list",
        responses={200: PlanSerializer(many=True)}
    )
    def get(self, request):
        plans = Plan.objects.prefetch_related('subscriptions').all()
        serializer = PlanSerializer(plans, many=True)
        return Response({"success": True, "data": serializer.data}, status=status.HTTP_200_OK)


class CreateOrUpdatePlanView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/plans/
    Creates a new SaaS plan tier or updates an existing one.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("plans.manage")]
    serializer_class = PlanCreateUpdateSerializer

    @extend_schema(
        tags=["Platform Admin / SaaS Plans & Subscriptions"],
        operation_id="platform_admin_plans_create_or_update",
        request=PlanCreateUpdateSerializer,
        responses={200: PlanSerializer, 201: PlanSerializer}
    )
    def post(self, request):
        serializer = PlanCreateUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        code = serializer.validated_data["code"].strip().lower()
        name = serializer.validated_data["name"].strip()
        price_amount = serializer.validated_data.get("price_amount", 0)
        billing_interval = serializer.validated_data.get("billing_interval", "MONTHLY")
        trial_days = serializer.validated_data.get("trial_days", 14)
        limits = serializer.validated_data.get("limits", {})
        entitlements = serializer.validated_data.get("entitlements", {})
        description = serializer.validated_data.get("description", "")

        plan, created = Plan.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "price_amount": price_amount,
                "billing_interval": billing_interval,
                "trial_days": trial_days,
                "limits": limits,
                "entitlements": entitlements,
                "description": description,
                "status": PlanStatus.ACTIVE,
            }
        )

        AuditService.log(
            action="plan.create" if created else "plan.update",
            category=AuditCategory.BILLING,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.HIGH,
            actor=request.admin,
            target_type="Plan",
            target_id=str(plan.id),
            reason=f"{'Created' if created else 'Updated'} plan {plan.code} ({plan.name})",
            request=request
        )

        return Response({
            "success": True,
            "message": f"Plan '{plan.name}' saved successfully.",
            "data": PlanSerializer(plan).data
        }, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class ListSubscriptionsView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/subscriptions/
    Lists subscriptions across all businesses.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("subscriptions.read")]
    serializer_class = SubscriptionSerializer

    @extend_schema(
        tags=["Platform Admin / SaaS Plans & Subscriptions"],
        operation_id="platform_admin_subscriptions_list",
        responses={200: SubscriptionSerializer(many=True)}
    )
    def get(self, request):
        queryset = Subscription.objects.select_related('business', 'plan', 'changed_by').order_by('-created_at')

        status_param = request.query_params.get('status')
        if status_param:
            queryset = queryset.filter(status=status_param)

        plan_code = request.query_params.get('plan')
        if plan_code:
            queryset = queryset.filter(plan__code=plan_code)

        serializer = SubscriptionSerializer(queryset, many=True)
        return Response({"success": True, "data": serializer.data}, status=status.HTTP_200_OK)


class AssignSubscriptionView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/subscriptions/assign/
    Assigns or changes a business's SaaS subscription tier.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("subscriptions.manage")]
    serializer_class = SubscriptionAssignSerializer

    @extend_schema(
        tags=["Platform Admin / SaaS Plans & Subscriptions"],
        operation_id="platform_admin_subscriptions_assign",
        request=SubscriptionAssignSerializer,
        responses={200: SubscriptionSerializer}
    )
    def post(self, request):
        serializer = SubscriptionAssignSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        business_id = serializer.validated_data["business_id"]
        plan_id = serializer.validated_data["plan_id"]
        new_status = serializer.validated_data["status"]
        reason = serializer.validated_data.get("reason", "")

        try:
            business = Business.objects.get(id=business_id)
        except Business.DoesNotExist:
            return Response({"success": False, "message": "Business not found."}, status=status.HTTP_404_NOT_FOUND)

        try:
            plan = Plan.objects.get(id=plan_id)
        except Plan.DoesNotExist:
            return Response({"success": False, "message": "Plan not found."}, status=status.HTTP_404_NOT_FOUND)

        now = timezone.now()
        sub, created = Subscription.objects.get_or_create(
            business=business,
            defaults={
                "plan": plan,
                "status": new_status,
                "trial_starts_at": now if new_status == SubscriptionStatus.TRIAL else None,
                "trial_ends_at": now + timedelta(days=plan.trial_days) if new_status == SubscriptionStatus.TRIAL else None,
                "current_period_start": now,
                "current_period_end": now + timedelta(days=30),
                "changed_by": request.admin,
            }
        )

        if not created:
            before_plan = sub.plan.code
            sub.plan = plan
            sub.status = new_status
            if new_status == SubscriptionStatus.TRIAL:
                sub.trial_ends_at = now + timedelta(days=plan.trial_days)
            sub.changed_by = request.admin
            sub.save()

        AuditService.log(
            action="subscription.assign",
            category=AuditCategory.BILLING,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.HIGH,
            actor=request.admin,
            target_type="Subscription",
            target_id=str(sub.id),
            business=business,
            reason=reason or f"Assigned plan {plan.name} to {business.name}",
            request=request
        )

        return Response({
            "success": True,
            "message": f"Plan '{plan.name}' assigned to '{business.name}'.",
            "data": SubscriptionSerializer(sub).data
        }, status=status.HTTP_200_OK)


class ExtendTrialView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/subscriptions/{id}/extend-trial/
    Extends trial expiration for a business.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("subscriptions.manage")]
    serializer_class = ExtendTrialSerializer

    @extend_schema(
        tags=["Platform Admin / SaaS Plans & Subscriptions"],
        operation_id="platform_admin_subscriptions_extend_trial",
        request=ExtendTrialSerializer,
        responses={200: SubscriptionSerializer}
    )
    def post(self, request, subscription_id):
        try:
            sub = Subscription.objects.select_related('business', 'plan').get(id=subscription_id)
        except Subscription.DoesNotExist:
            return Response({"success": False, "message": "Subscription not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = ExtendTrialSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        additional_days = serializer.validated_data["additional_days"]
        reason = serializer.validated_data.get("reason", "")

        now = timezone.now()
        base_time = sub.trial_ends_at if (sub.trial_ends_at and sub.trial_ends_at > now) else now
        sub.trial_ends_at = base_time + timedelta(days=additional_days)
        sub.status = SubscriptionStatus.TRIAL
        sub.changed_by = request.admin
        sub.save(update_fields=["trial_ends_at", "status", "changed_by", "updated_at"])

        AuditService.log(
            action="subscription.extend_trial",
            category=AuditCategory.BILLING,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.MEDIUM,
            actor=request.admin,
            target_type="Subscription",
            target_id=str(sub.id),
            business=sub.business,
            reason=f"Extended trial by {additional_days} days. Reason: {reason}",
            request=request
        )

        return Response({
            "success": True,
            "message": f"Trial extended by {additional_days} days. New expiry: {sub.trial_ends_at.strftime('%Y-%m-%d')}.",
            "data": SubscriptionSerializer(sub).data
        }, status=status.HTTP_200_OK)


class PlatformUsageAnalyticsView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/analytics/usage/
    Returns platform-wide resource usage metrics across subscription tiers.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("analytics.read")]

    @extend_schema(
        tags=["Platform Admin / SaaS Plans & Subscriptions"],
        operation_id="platform_admin_analytics_usage",
        responses={200: OpenApiResponse(description="Platform resource usage metrics")}
    )
    def get(self, request):
        total_businesses = Business.objects.count()
        total_products = Product.objects.count()
        total_invoices = Invoice.objects.count()
        total_users = User.objects.count()

        sub_counts = dict(
            Subscription.objects.values('plan__name').annotate(count=Count('id')).values_list('plan__name', 'count')
        )

        return Response({
            "success": True,
            "data": {
                "totals": {
                    "businesses": total_businesses,
                    "products_catalogued": total_products,
                    "invoices_generated": total_invoices,
                    "active_users": total_users,
                },
                "plan_distribution": sub_counts,
                "timestamp": timezone.now().isoformat(),
            }
        }, status=status.HTTP_200_OK)


class ListCreateCouponsView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/coupons/ - List all discount coupons
    POST /api/platform-admin/coupons/ - Create a new discount promo coupon
    """
    serializer_class = PlatformAdminCouponSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsPlatformAdminAuthenticated(), platform_permission_required("plans.manage")()]
        return [IsPlatformAdminAuthenticated(), platform_permission_required("plans.read")()]

    @extend_schema(
        tags=["Platform Admin / SaaS Plans & Subscriptions"],
        operation_id="platform_admin_coupons_list",
        responses={200: PlatformAdminCouponSerializer(many=True)}
    )
    def get(self, request):
        is_active = request.query_params.get("is_active")
        search = request.query_params.get("search")

        qs = DiscountCoupon.objects.prefetch_related("applicable_plans").order_by("-created_at")
        if is_active is not None:
            qs = qs.filter(is_active=is_active.lower() in ["true", "1"])
        if search:
            qs = qs.filter(code__icontains=search.strip())

        serializer = PlatformAdminCouponSerializer(qs, many=True)
        return Response({
            "success": True,
            "data": serializer.data
        }, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Platform Admin / SaaS Plans & Subscriptions"],
        operation_id="platform_admin_coupons_create",
        request=PlatformAdminCouponCreateUpdateSerializer,
        responses={201: PlatformAdminCouponSerializer}
    )
    def post(self, request):
        serializer = PlatformAdminCouponCreateUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        plan_ids = data.pop("applicable_plan_ids", [])
        code = data["code"]

        if DiscountCoupon.objects.filter(code=code).exists():
            return Response({
                "success": False,
                "message": f"Coupon code '{code}' already exists."
            }, status=status.HTTP_400_BAD_REQUEST)

        valid_from = data.get("valid_from") or timezone.now()

        coupon = DiscountCoupon.objects.create(
            code=code,
            description=data.get("description", ""),
            discount_type=data["discount_type"],
            discount_value=data["discount_value"],
            min_order_value=data.get("min_order_value", 0),
            max_discount_amount=data.get("max_discount_amount"),
            valid_from=valid_from,
            valid_to=data["valid_to"],
            max_uses=data.get("max_uses", 100),
            is_active=data.get("is_active", True),
        )

        if plan_ids:
            coupon.applicable_plans.set(plan_ids)

        AuditService.log(
            action="coupon.create",
            category=AuditCategory.BILLING,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.MEDIUM,
            actor=request.admin,
            target_type="DiscountCoupon",
            target_id=str(coupon.id),
            reason=f"Created promo coupon '{coupon.code}' ({coupon.discount_value} {coupon.discount_type})",
            request=request
        )

        return Response({
            "success": True,
            "message": f"Coupon '{coupon.code}' created successfully.",
            "data": PlatformAdminCouponSerializer(coupon).data
        }, status=status.HTTP_201_CREATED)


class CouponDetailView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/coupons/<uuid:coupon_id>/ - Retrieve coupon details
    PATCH /api/platform-admin/coupons/<uuid:coupon_id>/ - Update or toggle active/inactive
    DELETE /api/platform-admin/coupons/<uuid:coupon_id>/ - Deactivate or remove coupon
    """
    serializer_class = PlatformAdminCouponSerializer

    def get_permissions(self):
        if self.request.method in ["PATCH", "DELETE"]:
            return [IsPlatformAdminAuthenticated(), platform_permission_required("plans.manage")()]
        return [IsPlatformAdminAuthenticated(), platform_permission_required("plans.read")()]

    def get_object(self, coupon_id):
        try:
            return DiscountCoupon.objects.prefetch_related("applicable_plans").get(id=coupon_id)
        except DiscountCoupon.DoesNotExist:
            return None

    @extend_schema(
        tags=["Platform Admin / SaaS Plans & Subscriptions"],
        operation_id="platform_admin_coupons_retrieve",
        responses={200: PlatformAdminCouponSerializer}
    )
    def get(self, request, coupon_id):
        coupon = self.get_object(coupon_id)
        if not coupon:
            return Response({"success": False, "message": "Coupon not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response({"success": True, "data": PlatformAdminCouponSerializer(coupon).data}, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Platform Admin / SaaS Plans & Subscriptions"],
        operation_id="platform_admin_coupons_update",
        request=PlatformAdminCouponCreateUpdateSerializer,
        responses={200: PlatformAdminCouponSerializer}
    )
    def patch(self, request, coupon_id):
        coupon = self.get_object(coupon_id)
        if not coupon:
            return Response({"success": False, "message": "Coupon not found."}, status=status.HTTP_404_NOT_FOUND)

        for field in ["description", "discount_type", "discount_value", "min_order_value", "max_discount_amount", "valid_from", "valid_to", "max_uses", "is_active"]:
            if field in request.data:
                setattr(coupon, field, request.data[field])

        if "code" in request.data:
            new_code = request.data["code"].strip().upper()
            if DiscountCoupon.objects.filter(code=new_code).exclude(id=coupon.id).exists():
                return Response({"success": False, "message": f"Coupon code '{new_code}' already exists."}, status=status.HTTP_400_BAD_REQUEST)
            coupon.code = new_code

        if "applicable_plan_ids" in request.data:
            coupon.applicable_plans.set(request.data["applicable_plan_ids"])

        coupon.save()

        AuditService.log(
            action="coupon.update",
            category=AuditCategory.BILLING,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.MEDIUM,
            actor=request.admin,
            target_type="DiscountCoupon",
            target_id=str(coupon.id),
            reason=f"Updated promo coupon '{coupon.code}'",
            request=request
        )

        return Response({
            "success": True,
            "message": f"Coupon '{coupon.code}' updated successfully.",
            "data": PlatformAdminCouponSerializer(coupon).data
        }, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Platform Admin / SaaS Plans & Subscriptions"],
        operation_id="platform_admin_coupons_delete",
        responses={200: OpenApiResponse(description="Coupon deleted or deactivated")}
    )
    def delete(self, request, coupon_id):
        coupon = self.get_object(coupon_id)
        if not coupon:
            return Response({"success": False, "message": "Coupon not found."}, status=status.HTTP_404_NOT_FOUND)

        code = coupon.code
        # If coupon has historical transactions, soft-deactivate instead of hard deleting
        if coupon.used_count > 0:
            coupon.is_active = False
            coupon.save(update_fields=["is_active", "updated_at"])
            action_taken = "deactivated (has historical usage)"
        else:
            coupon.delete()
            action_taken = "deleted"

        AuditService.log(
            action="coupon.delete",
            category=AuditCategory.BILLING,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.HIGH,
            actor=request.admin,
            target_type="DiscountCoupon",
            target_id=str(coupon_id),
            reason=f"Coupon '{code}' was {action_taken}.",
            request=request
        )

        return Response({
            "success": True,
            "message": f"Coupon '{code}' {action_taken} successfully."
        }, status=status.HTTP_200_OK)
