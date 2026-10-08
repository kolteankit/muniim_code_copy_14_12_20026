from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Q
from django.core.paginator import Paginator
from drf_spectacular.utils import extend_schema, OpenApiResponse

from accounts.models import User
from tenants.models import BusinessStatus
from ..models import AuditCategory, AuditOutcome, RiskLevel
from ..serializers import (
    PlatformUserListSerializer, PlatformUserDetailSerializer,
    UserDeactivateSerializer
)
from ..services.audit import AuditService
from .base import PlatformAdminBaseView
from ..permissions import IsPlatformAdminAuthenticated, platform_permission_required


class ListAllUsersView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/users/
    Searches and filters all registered platform users across tenants.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("user.read")]
    serializer_class = PlatformUserListSerializer

    @extend_schema(
        tags=["Platform Admin / Global User Directory"],
        operation_id="platform_admin_users_list",
        responses={200: PlatformUserListSerializer(many=True)}
    )
    def get(self, request):
        queryset = User.objects.prefetch_related('business_memberships').order_by('-created_at')

        search_query = request.query_params.get('q', '').strip()
        if search_query:
            queryset = queryset.filter(
                Q(name__icontains=search_query) |
                Q(email__icontains=search_query) |
                Q(phone__icontains=search_query)
            )

        is_active_param = request.query_params.get('is_active')
        if is_active_param is not None:
            queryset = queryset.filter(is_active=is_active_param.lower() in ['true', '1'])

        role = request.query_params.get('role')
        if role:
            queryset = queryset.filter(role=role)

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 20)), 100)

        paginator = Paginator(queryset, page_size)
        paginated_page = paginator.get_page(page)

        serializer = PlatformUserListSerializer(paginated_page.object_list, many=True)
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


class UserDetailView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/users/{id}/
    Returns full user profile, security stats, and owned businesses.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("user.read")]
    serializer_class = PlatformUserDetailSerializer

    @extend_schema(
        tags=["Platform Admin / Global User Directory"],
        operation_id="platform_admin_users_detail",
        responses={200: PlatformUserDetailSerializer}
    )
    def get(self, request, user_id):
        try:
            user = User.objects.prefetch_related('business_memberships__business', 'owned_businesses').get(id=user_id)
        except User.DoesNotExist:
            return Response({"success": False, "message": "User not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = PlatformUserDetailSerializer(user)
        return Response({"success": True, "data": serializer.data}, status=status.HTTP_200_OK)


class UserStoreAffiliationsView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/users/{id}/memberships/
    Returns every store this user belongs to and their role.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("user.read")]

    @extend_schema(
        tags=["Platform Admin / Global User Directory"],
        operation_id="platform_admin_users_affiliations",
        responses={200: OpenApiResponse(description="User store memberships")}
    )
    def get(self, request, user_id):
        try:
            user = User.objects.prefetch_related('business_memberships__business').get(id=user_id)
        except User.DoesNotExist:
            return Response({"success": False, "message": "User not found."}, status=status.HTTP_404_NOT_FOUND)

        memberships = [
            {
                "membership_id": str(m.id),
                "business_id": str(m.business.id),
                "business_name": m.business.name,
                "industry_type": m.business.industry_type,
                "business_status": m.business.status,
                "role": m.role,
                "is_active": m.is_active,
                "joined_at": m.joined_at.isoformat(),
            }
            for m in user.business_memberships.all()
        ]

        return Response({"success": True, "data": memberships}, status=status.HTTP_200_OK)


class DeactivateUserView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/users/{id}/deactivate/
    Instantly disables a user account across all stores.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("user.deactivate")]
    serializer_class = UserDeactivateSerializer

    @extend_schema(
        tags=["Platform Admin / Global User Directory"],
        operation_id="platform_admin_users_deactivate",
        request=UserDeactivateSerializer,
        responses={200: OpenApiResponse(description="User deactivated")}
    )
    def post(self, request, user_id):
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({"success": False, "message": "User not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = UserDeactivateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        reason = serializer.validated_data["reason"]
        before_state = {"is_active": user.is_active}

        user.is_active = False
        user.save(update_fields=["is_active", "updated_at"])

        # Also deactivate memberships
        user.business_memberships.filter(is_active=True).update(is_active=False)

        after_state = {"is_active": user.is_active, "reason": reason}

        AuditService.log(
            action="user.deactivate",
            category=AuditCategory.ADMIN,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.MEDIUM,
            actor=request.admin,
            target_type="User",
            target_id=str(user.id),
            reason=reason,
            before_state=before_state,
            after_state=after_state,
            request=request
        )

        return Response({
            "success": True,
            "message": f"User '{user.name}' ({user.email}) has been deactivated across all stores."
        }, status=status.HTTP_200_OK)


class ReactivateUserView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/users/{id}/activate/
    Restores an inactive user's login access.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("user.activate")]

    @extend_schema(
        tags=["Platform Admin / Global User Directory"],
        operation_id="platform_admin_users_reactivate",
        request=None,
        responses={200: OpenApiResponse(description="User reactivated")}
    )
    def post(self, request, user_id):
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({"success": False, "message": "User not found."}, status=status.HTTP_404_NOT_FOUND)

        before_state = {"is_active": user.is_active}

        user.is_active = True
        user.save(update_fields=["is_active", "updated_at"])

        # Also reactivate active store memberships (do not reactivate memberships in suspended/archived/deleted stores)
        user.business_memberships.filter(
            business__is_active=True,
            business__status=BusinessStatus.ACTIVE
        ).update(is_active=True)

        after_state = {"is_active": user.is_active}

        AuditService.log(
            action="user.activate",
            category=AuditCategory.ADMIN,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.MEDIUM,
            actor=request.admin,
            target_type="User",
            target_id=str(user.id),
            reason="User and store memberships reactivated by platform admin",
            before_state=before_state,
            after_state=after_state,
            request=request
        )

        return Response({
            "success": True,
            "message": f"User '{user.name}' ({user.email}) and store memberships have been reactivated."
        }, status=status.HTTP_200_OK)
