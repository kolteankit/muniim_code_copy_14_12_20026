from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from drf_spectacular.utils import extend_schema, OpenApiResponse

from ..models import PlatformAdmin, PlatformRole, ROLE_PERMISSIONS_MAP, AuditCategory, AuditOutcome, RiskLevel
from ..serializers import (
    PlatformAdminSerializer, InviteAdminSerializer, AssignRoleSerializer
)
from ..services.audit import AuditService
from ..services.mfa import MFAService
from .base import PlatformAdminBaseView
from ..permissions import IsPlatformAdminAuthenticated, platform_permission_required


class ListPlatformAdminsView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/rbac/admins/
    Lists all platform super admin accounts.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("admin.read")]
    serializer_class = PlatformAdminSerializer

    @extend_schema(
        tags=["Platform Admin / RBAC & Permissions"],
        operation_id="platform_admin_rbac_admins_list",
        responses={200: PlatformAdminSerializer(many=True)}
    )
    def get(self, request):
        admins = PlatformAdmin.objects.all().order_by('-created_at')
        serializer = PlatformAdminSerializer(admins, many=True)
        return Response({"success": True, "data": serializer.data}, status=status.HTTP_200_OK)


class InvitePlatformAdminView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/rbac/admins/invite/
    Invites/creates a new team member as a platform admin with assigned role.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("admin.invite")]
    serializer_class = InviteAdminSerializer

    @extend_schema(
        tags=["Platform Admin / RBAC & Permissions"],
        operation_id="platform_admin_rbac_admins_invite",
        request=InviteAdminSerializer,
        responses={201: PlatformAdminSerializer}
    )
    def post(self, request):
        serializer = InviteAdminSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        email = serializer.validated_data["email"].strip().lower()
        full_name = serializer.validated_data["full_name"].strip()
        role = serializer.validated_data["role"]
        temp_password = serializer.validated_data["temporary_password"]

        if PlatformAdmin.objects.filter(email=email).exists():
            return Response({"success": False, "message": "An admin account with this email already exists."}, status=status.HTTP_400_BAD_REQUEST)

        new_admin = PlatformAdmin(
            email=email,
            full_name=full_name,
            role=role,
            created_by=request.admin,
            mfa_enabled=False,
            mfa_secret=MFAService.generate_secret() # Pre-generate MFA secret
        )
        new_admin.set_password(temp_password)
        new_admin.save()

        AuditService.log(
            action="admin.create",
            category=AuditCategory.ADMIN,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.HIGH,
            actor=request.admin,
            target_type="PlatformAdmin",
            target_id=str(new_admin.id),
            reason=f"Invited new platform admin '{full_name}' with role '{role}'",
            request=request
        )

        return Response({
            "success": True,
            "message": f"Platform admin '{full_name}' created successfully.",
            "admin": PlatformAdminSerializer(new_admin).data
        }, status=status.HTTP_201_CREATED)


class ListPlatformRolesView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/rbac/roles/
    Returns the 7 pre-defined platform roles and their permissions.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("rbac.read")]

    @extend_schema(
        tags=["Platform Admin / RBAC & Permissions"],
        operation_id="platform_admin_rbac_roles_list",
        responses={200: OpenApiResponse(description="Pre-defined platform roles")}
    )
    def get(self, request):
        roles_data = [
            {
                "key": code,
                "name": label,
                "permissions_count": len(ROLE_PERMISSIONS_MAP.get(code, [])),
                "permissions": ROLE_PERMISSIONS_MAP.get(code, []),
            }
            for code, label in PlatformRole.choices
        ]
        return Response({"success": True, "data": roles_data}, status=status.HTTP_200_OK)


class PermissionCatalogView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/rbac/permissions/
    Returns all system permissions grouped by resource.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("rbac.read")]

    @extend_schema(
        tags=["Platform Admin / RBAC & Permissions"],
        operation_id="platform_admin_rbac_permission_catalog",
        responses={200: OpenApiResponse(description="System permission catalog")}
    )
    def get(self, request):
        all_perms = set()
        for perms in ROLE_PERMISSIONS_MAP.values():
            all_perms.update(perms)

        grouped = {}
        for p in sorted(list(all_perms)):
            resource = p.split('.')[0] if '.' in p else 'general'
            if resource not in grouped:
                grouped[resource] = []
            grouped[resource].append(p)

        return Response({"success": True, "data": grouped}, status=status.HTTP_200_OK)


class AssignRoleView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/rbac/admins/{id}/assign-role/
    Updates the platform role for an admin.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("rbac.manage")]
    serializer_class = AssignRoleSerializer

    @extend_schema(
        tags=["Platform Admin / RBAC & Permissions"],
        operation_id="platform_admin_rbac_assign_role",
        request=AssignRoleSerializer,
        responses={200: PlatformAdminSerializer}
    )
    def post(self, request, admin_id):
        try:
            target_admin = PlatformAdmin.objects.get(id=admin_id)
        except PlatformAdmin.DoesNotExist:
            return Response({"success": False, "message": "Admin not found."}, status=status.HTTP_404_NOT_FOUND)

        if target_admin.id == request.admin.id and request.admin.role != PlatformRole.PLATFORM_OWNER:
            return Response({"success": False, "message": "You cannot modify your own role."}, status=status.HTTP_403_FORBIDDEN)

        serializer = AssignRoleSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        new_role = serializer.validated_data["role"]
        reason = serializer.validated_data.get("reason", "")
        before_state = {"role": target_admin.role}

        target_admin.role = new_role
        target_admin.save(update_fields=["role", "updated_at"])
        after_state = {"role": target_admin.role}

        AuditService.log(
            action="admin.role.assign",
            category=AuditCategory.SECURITY,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.HIGH,
            actor=request.admin,
            target_type="PlatformAdmin",
            target_id=str(target_admin.id),
            reason=reason or f"Changed role to {new_role}",
            before_state=before_state,
            after_state=after_state,
            request=request
        )

        return Response({
            "success": True,
            "message": f"Assigned role '{new_role}' to {target_admin.full_name}.",
            "admin": PlatformAdminSerializer(target_admin).data
        }, status=status.HTTP_200_OK)


class RevokeRoleView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/rbac/admins/{id}/revoke-role/
    Demotes an admin back to READ_ONLY_ADMIN.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("rbac.manage")]

    @extend_schema(
        tags=["Platform Admin / RBAC & Permissions"],
        operation_id="platform_admin_rbac_revoke_role",
        request=None,
        responses={200: PlatformAdminSerializer}
    )
    def post(self, request, admin_id):
        try:
            target_admin = PlatformAdmin.objects.get(id=admin_id)
        except PlatformAdmin.DoesNotExist:
            return Response({"success": False, "message": "Admin not found."}, status=status.HTTP_404_NOT_FOUND)

        if target_admin.id == request.admin.id:
            return Response({"success": False, "message": "You cannot revoke your own role."}, status=status.HTTP_403_FORBIDDEN)

        before_state = {"role": target_admin.role}
        target_admin.role = PlatformRole.READ_ONLY_ADMIN
        target_admin.save(update_fields=["role", "updated_at"])
        after_state = {"role": target_admin.role}

        AuditService.log(
            action="admin.role.revoke",
            category=AuditCategory.SECURITY,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.HIGH,
            actor=request.admin,
            target_type="PlatformAdmin",
            target_id=str(target_admin.id),
            reason="Role revoked; downgraded to Read-Only Admin",
            before_state=before_state,
            after_state=after_state,
            request=request
        )

        return Response({
            "success": True,
            "message": f"Role revoked for {target_admin.full_name}. Downgraded to Read-Only Admin.",
            "admin": PlatformAdminSerializer(target_admin).data
        }, status=status.HTTP_200_OK)
