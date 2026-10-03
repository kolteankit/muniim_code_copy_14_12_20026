from rest_framework.permissions import BasePermission
from .models import Business, BusinessMember, MemberRole, BusinessStatus


class IsBusinessOwner(BasePermission):
    """
    Allows access only to authenticated users who have an active OWNER role
    in the requested business, and the business itself is active.
    """
    message = "You must be an owner of an active business to perform this action."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        business_id = getattr(request, "business_id", None)
        if business_id:
            return BusinessMember.objects.filter(
                business_id=business_id,
                business__is_active=True,
                business__status=BusinessStatus.ACTIVE,
                user=request.user,
                role=MemberRole.OWNER,
                is_active=True,
            ).exists()

        # If business_id header is not set (e.g. accessing /api/tenants/businesses/<pk>/ directly),
        # defer to has_object_permission.
        return True

    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False

        target_business = obj if isinstance(obj, Business) else getattr(obj, "business", None)
        if not target_business:
            return False

        if not target_business.is_active or target_business.status != BusinessStatus.ACTIVE:
            return False

        if target_business.owner == request.user:
            return True

        return BusinessMember.objects.filter(
            business=target_business,
            user=request.user,
            role=MemberRole.OWNER,
            is_active=True,
        ).exists()
