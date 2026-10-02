from rest_framework.permissions import BasePermission
from .models import PlatformAdmin, PlatformRole


class IsPlatformAdminAuthenticated(BasePermission):
    """
    Allows access only to authenticated, active Platform Admins.
    """
    message = "Authentication required. You must be logged in as a Platform Admin."

    def has_permission(self, request, view):
        admin = getattr(request, 'admin', None) or getattr(request, 'user', None)
        if not admin or not isinstance(admin, PlatformAdmin):
            return False
        return admin.is_active and not admin.is_locked


class HasPlatformPerm(BasePermission):
    """
    Base class for permission checking against platform role permissions.
    """
    required_perm = None

    def has_permission(self, request, view):
        admin = getattr(request, 'admin', None) or getattr(request, 'user', None)
        if not admin or not isinstance(admin, PlatformAdmin):
            return False
        if not admin.is_active or admin.is_locked:
            return False
        if admin.role == PlatformRole.PLATFORM_OWNER:
            return True
        if self.required_perm:
            return admin.has_perm(self.required_perm)
        return True


def platform_permission_required(perm_key: str):
    """
    Factory creating a DRF Permission Class for a specific platform permission key.
    Usage: permission_classes = [platform_permission_required('business.suspend')]
    """
    class SpecificPlatformPermission(HasPlatformPerm):
        required_perm = perm_key
        message = f"Permission denied. Required platform capability: '{perm_key}'."
    return SpecificPlatformPermission
