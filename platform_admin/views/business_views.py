from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from django.db.models import Q
from django.core.paginator import Paginator

from tenants.models import Business, BusinessStatus
from ..models import AuditCategory, AuditOutcome, RiskLevel, ApprovalRequest, ApprovalStatus
from ..serializers import (
    PlatformBusinessListSerializer, PlatformBusinessDetailSerializer,
    BusinessSuspendSerializer, BusinessFeaturesSerializer,
    BusinessDeleteRequestSerializer
)
from drf_spectacular.utils import extend_schema, OpenApiResponse
from ..services.audit import AuditService
from ..services.business_guard import BusinessGuardService
from .base import PlatformAdminBaseView
from ..permissions import IsPlatformAdminAuthenticated, platform_permission_required


class ListAllBusinessesView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/businesses/
    Lists and searches all registered businesses with filtering and pagination.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("business.read")]
    serializer_class = PlatformBusinessListSerializer

    @extend_schema(
        tags=["Platform Admin / Business & Tenants"],
        operation_id="platform_admin_businesses_list",
        responses={200: PlatformBusinessListSerializer(many=True)}
    )
    def get(self, request):
        queryset = Business.objects.select_related('owner', 'subscription__plan').prefetch_related('locations', 'members').order_by('-created_at')

        # Filters
        search_query = request.query_params.get('q', '').strip()
        if search_query:
            queryset = queryset.filter(
                Q(name__icontains=search_query) |
                Q(gstin__icontains=search_query) |
                Q(owner__email__icontains=search_query) |
                Q(city__icontains=search_query) |
                Q(state__icontains=search_query)
            )

        industry = request.query_params.get('industry')
        if industry:
            queryset = queryset.filter(industry_type=industry)

        biz_status = request.query_params.get('status')
        if biz_status:
            queryset = queryset.filter(status=biz_status)

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 20)), 100)

        paginator = Paginator(queryset, page_size)
        paginated_page = paginator.get_page(page)

        serializer = PlatformBusinessListSerializer(paginated_page.object_list, many=True)
        return Response({
            "success": True,
            "data": serializer.data,
            "meta": {
                "total_records": paginator.count,
                "total_pages": paginator.num_pages,
                "current_page": page,
                "page_size": page_size,
            }
        }, status=status.HTTP_200_OK)


class BusinessDetailView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/businesses/{id}/
    Returns complete store profile, locations, staff count, active modules, and 30d sales.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("business.read")]
    serializer_class = PlatformBusinessDetailSerializer

    @extend_schema(
        tags=["Platform Admin / Business & Tenants"],
        operation_id="platform_admin_businesses_detail",
        responses={200: PlatformBusinessDetailSerializer}
    )
    def get(self, request, business_id):
        try:
            business = Business.objects.select_related('owner', 'subscription__plan').prefetch_related('locations', 'members__user').get(id=business_id)
        except Business.DoesNotExist:
            return Response({"success": False, "message": "Business not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = PlatformBusinessDetailSerializer(business)
        return Response({"success": True, "data": serializer.data}, status=status.HTTP_200_OK)


class SuspendBusinessView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/businesses/{id}/suspend/
    Suspends a store, blocking member logins while preserving data.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("business.suspend")]
    serializer_class = BusinessSuspendSerializer

    @extend_schema(
        tags=["Platform Admin / Business & Tenants"],
        operation_id="platform_admin_businesses_suspend",
        request=BusinessSuspendSerializer,
        responses={200: OpenApiResponse(description="Business suspended")}
    )
    def post(self, request, business_id):
        try:
            business = Business.objects.get(id=business_id)
        except Business.DoesNotExist:
            return Response({"success": False, "message": "Business not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = BusinessSuspendSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        reason = serializer.validated_data["reason"]
        before_state = {"status": business.status, "is_active": business.is_active}

        business.status = BusinessStatus.SUSPENDED
        business.is_active = False
        business.suspended_at = timezone.now()
        business.suspension_reason = reason
        business.save(update_fields=["status", "is_active", "suspended_at", "suspension_reason", "updated_at"])

        after_state = {"status": business.status, "is_active": business.is_active, "reason": reason}

        AuditService.log(
            action="business.suspend",
            category=AuditCategory.ADMIN,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.HIGH,
            actor=request.admin,
            target_type="Business",
            target_id=str(business.id),
            business=business,
            reason=reason,
            before_state=before_state,
            after_state=after_state,
            request=request
        )

        return Response({
            "success": True,
            "message": f"Business '{business.name}' has been suspended.",
            "status": business.status
        }, status=status.HTTP_200_OK)


class ActivateBusinessView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/businesses/{id}/activate/
    Reactivates a suspended or archived store.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("business.activate")]

    @extend_schema(
        tags=["Platform Admin / Business & Tenants"],
        operation_id="platform_admin_businesses_activate",
        request=None,
        responses={200: OpenApiResponse(description="Business activated")}
    )
    def post(self, request, business_id):
        try:
            business = Business.objects.get(id=business_id)
        except Business.DoesNotExist:
            return Response({"success": False, "message": "Business not found."}, status=status.HTTP_404_NOT_FOUND)

        before_state = {"status": business.status, "is_active": business.is_active}

        business.status = BusinessStatus.ACTIVE
        business.is_active = True
        business.suspended_at = None
        business.suspension_reason = None
        business.archived_at = None
        business.save(update_fields=["status", "is_active", "suspended_at", "suspension_reason", "archived_at", "updated_at"])

        after_state = {"status": business.status, "is_active": business.is_active}

        AuditService.log(
            action="business.activate",
            category=AuditCategory.ADMIN,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.MEDIUM,
            actor=request.admin,
            target_type="Business",
            target_id=str(business.id),
            business=business,
            reason="Business reactivated by platform admin",
            before_state=before_state,
            after_state=after_state,
            request=request
        )

        return Response({
            "success": True,
            "message": f"Business '{business.name}' is now active.",
            "status": business.status
        }, status=status.HTTP_200_OK)


class ArchiveBusinessView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/businesses/{id}/archive/
    Soft-deletes/archives a business while preserving statutory tax/invoice records.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("business.archive")]

    @extend_schema(
        tags=["Platform Admin / Business & Tenants"],
        operation_id="platform_admin_businesses_archive",
        request=None,
        responses={200: OpenApiResponse(description="Business archived")}
    )
    def post(self, request, business_id):
        try:
            business = Business.objects.get(id=business_id)
        except Business.DoesNotExist:
            return Response({"success": False, "message": "Business not found."}, status=status.HTTP_404_NOT_FOUND)

        before_state = {"status": business.status, "is_active": business.is_active}

        business.status = BusinessStatus.ARCHIVED
        business.is_active = False
        business.archived_at = timezone.now()
        business.save(update_fields=["status", "is_active", "archived_at", "updated_at"])

        after_state = {"status": business.status, "is_active": business.is_active}

        AuditService.log(
            action="business.archive",
            category=AuditCategory.ADMIN,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.HIGH,
            actor=request.admin,
            target_type="Business",
            target_id=str(business.id),
            business=business,
            reason="Business archived for retention",
            before_state=before_state,
            after_state=after_state,
            request=request
        )

        return Response({
            "success": True,
            "message": f"Business '{business.name}' has been archived.",
            "status": business.status
        }, status=status.HTTP_200_OK)


class OverrideFeaturesView(PlatformAdminBaseView):
    """
    PATCH /api/platform-admin/businesses/{id}/features/
    Overrides module feature flags for a business. Enforces batch safety guards.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("business.features")]
    serializer_class = BusinessFeaturesSerializer

    @extend_schema(
        tags=["Platform Admin / Business & Tenants"],
        operation_id="platform_admin_businesses_override_features",
        request=BusinessFeaturesSerializer,
        responses={200: OpenApiResponse(description="Features updated successfully")}
    )
    def patch(self, request, business_id):
        try:
            business = Business.objects.get(id=business_id)
        except Business.DoesNotExist:
            return Response({"success": False, "message": "Business not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = BusinessFeaturesSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        new_features = serializer.validated_data["features"]
        reason = serializer.validated_data.get("reason", "")

        # Guard check: prevent disabling batches if active stock exists
        is_safe, error_msg = BusinessGuardService.validate_feature_toggle(business, new_features)
        if not is_safe:
            AuditService.log(
                action="business.features.blocked",
                category=AuditCategory.ADMIN,
                outcome=AuditOutcome.DENIED,
                risk_level=RiskLevel.HIGH,
                actor=request.admin,
                target_type="Business",
                target_id=str(business.id),
                business=business,
                reason=error_msg,
                request=request
            )
            return Response({
                "success": False,
                "message": error_msg,
                "error_code": "ACTIVE_BATCHES_EXIST"
            }, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        before_state = {"features": business.features}
        updated_features = (business.features or {}).copy()
        updated_features.update(new_features)
        business.features = updated_features
        business.save(update_fields=["features", "updated_at"])
        after_state = {"features": business.features}

        AuditService.log(
            action="business.features.update",
            category=AuditCategory.CONFIG,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.HIGH,
            actor=request.admin,
            target_type="Business",
            target_id=str(business.id),
            business=business,
            reason=reason or "Feature flags updated",
            before_state=before_state,
            after_state=after_state,
            request=request
        )

        return Response({
            "success": True,
            "message": "Feature flags updated successfully.",
            "features": business.features
        }, status=status.HTTP_200_OK)


class RequestDeleteBusinessView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/businesses/{id}/delete-request/
    Queues permanent deletion into 4-Eyes Approval workflow.
    Executes compliant PII tombstoning (never hard drops financial records).
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("business.delete")]
    serializer_class = BusinessDeleteRequestSerializer

    @extend_schema(
        tags=["Platform Admin / Business & Tenants"],
        operation_id="platform_admin_businesses_request_delete",
        request=BusinessDeleteRequestSerializer,
        responses={202: OpenApiResponse(description="Delete request queued for approval")}
    )
    def post(self, request, business_id):
        try:
            business = Business.objects.get(id=business_id)
        except Business.DoesNotExist:
            return Response({"success": False, "message": "Business not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = BusinessDeleteRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        reason = serializer.validated_data["reason"]
        typed_confirmation = serializer.validated_data["typed_confirmation"].strip()

        if typed_confirmation != business.name.strip():
            return Response({
                "success": False,
                "message": f"Typed confirmation '{typed_confirmation}' did not match business name '{business.name}'."
            }, status=status.HTTP_400_BAD_REQUEST)

        # Create 4-Eyes Approval Request
        approval = ApprovalRequest.objects.create(
            action_type="BUSINESS_PERMANENT_DELETE",
            risk_level=RiskLevel.CRITICAL,
            target_type="Business",
            target_id=str(business.id),
            business=business,
            payload={
                "business_id": str(business.id),
                "business_name": business.name,
                "reason": reason,
            },
            reason=reason,
            status=ApprovalStatus.PENDING,
            requested_by=request.admin,
            expires_at=timezone.now() + timezone.timedelta(days=7),
        )

        AuditService.log(
            action="business.delete.requested",
            category=AuditCategory.ADMIN,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.CRITICAL,
            actor=request.admin,
            target_type="Business",
            target_id=str(business.id),
            business=business,
            reason=f"Permanent deletion requested. Queued in 4-Eyes approvals (ID: {approval.id})",
            request=request
        )

        return Response({
            "success": True,
            "message": "Deletion request submitted. A second platform admin must approve this action.",
            "approval_request_id": str(approval.id),
            "status": "PENDING_APPROVAL"
        }, status=status.HTTP_202_ACCEPTED)
