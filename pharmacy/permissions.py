from rest_framework.permissions import BasePermission
from tenants.models import Business


class IsPharmacyBusiness(BasePermission):
    """
    Grants access only if the current active business (request.business_id) has industry_type == "PHARMACY".
    General retail or other business types will receive 403 Forbidden.
    """
    message = "Pharmacy endpoints are only accessible to businesses registered with industry type 'PHARMACY'."

    def has_permission(self, request, view):
        business_id = getattr(request, "business_id", None)
        if not business_id:
            return False

        return Business.objects.filter(
            id=business_id,
            industry_type="PHARMACY",
            is_active=True,
        ).exists()
