from rest_framework.permissions import BasePermission
from tenants.models import Business


class IsPharmacyBusiness(BasePermission):
    """
    Grants access if the current active business has industry_type == "PHARMACY" or has prescription capability.
    General retail or other non-pharmacy business types will receive 403 Forbidden.
    """
    message = "Pharmacy endpoints are only accessible to businesses registered with industry type 'PHARMACY'."

    def has_permission(self, request, view):
        business_id = getattr(request, "business_id", None)
        if not business_id:
            return False

        business = Business.objects.filter(id=business_id, is_active=True).first()
        return bool(business and business.is_pharmacy)
