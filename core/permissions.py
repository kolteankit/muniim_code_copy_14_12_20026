from rest_framework.permissions import BasePermission
from tenants.models import BusinessMember


class IsBusinessMember(BasePermission):
    """
    Permission class that grants access only if:
    1. request.user is authenticated.
    2. request.business_id exists.
    3. An active BusinessMember record exists matching business_id and user.
    """
    message = "You are not a member of this business, or no business was specified."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        business_id = getattr(request, "business_id", None)
        if not business_id:
            return False

        return BusinessMember.objects.filter(
            business_id=business_id,
            user=request.user,
            is_active=True,
        ).exists()
