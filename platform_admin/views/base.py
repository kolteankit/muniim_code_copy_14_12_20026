from rest_framework.views import APIView
from ..authentication import PlatformAdminJWTAuthentication
from ..permissions import IsPlatformAdminAuthenticated


class PlatformAdminBaseView(APIView):
    """
    Base APIView for all Platform Admin endpoints.
    Enforces dedicated PlatformAdminJWTAuthentication and IsPlatformAdminAuthenticated.
    """
    authentication_classes = [PlatformAdminJWTAuthentication]
    permission_classes = [IsPlatformAdminAuthenticated]
