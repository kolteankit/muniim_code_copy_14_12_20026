from rest_framework.permissions import BasePermission
from tenants.models import BusinessMember, BusinessStatus


class IsBusinessMember(BasePermission):
    """
    Permission class that grants access only if:
    1. request.user is authenticated.
    2. request.business_id exists.
    3. An active BusinessMember record exists matching business_id and user.
    4. The business itself is active and has ACTIVE status (not SUSPENDED, ARCHIVED, or DELETED).
    """
    message = "You are not a member of this business, or the business is suspended/inactive."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        business_id = getattr(request, "business_id", None)
        if not business_id:
            return False

        return BusinessMember.objects.filter(
            business_id=business_id,
            business__is_active=True,
            business__status=BusinessStatus.ACTIVE,
            user=request.user,
            is_active=True,
        ).exists()
