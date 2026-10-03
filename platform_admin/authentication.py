import hashlib
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from .models import PlatformAdmin, PlatformAdminSession
from .tokens import decode_admin_token, ADMIN_ACCESS_COOKIE


class PlatformAdminJWTAuthentication(BaseAuthentication):
    """
    Dedicated authentication backend for Platform Control Center (Super Admin).
    Reads JWT from HttpOnly cookie 'muniim_admin_access' or Authorization header.
    Validates against the PlatformAdmin table and ensures account is active, unlocked,
    and the specific session token is still active and unexpired in the database.
    """

    def authenticate(self, request):
        token = None

        # 1. Check HttpOnly cookie first
        if ADMIN_ACCESS_COOKIE in request.COOKIES:
            token = request.COOKIES.get(ADMIN_ACCESS_COOKIE)

        # 2. Fallback to Authorization: Bearer <token> header
        if not token:
            auth_header = request.headers.get('Authorization') or request.META.get('HTTP_AUTHORIZATION')
            if auth_header and auth_header.startswith('Bearer '):
                token = auth_header.split(' ')[1].strip()

        if not token:
            return None

        # 3. Decode token
        payload = decode_admin_token(token, token_type="platform_admin_access")
        if not payload:
            raise AuthenticationFailed("Invalid or expired platform admin token.")

        admin_id = payload.get("admin_id")
        try:
            admin = PlatformAdmin.objects.get(id=admin_id)
        except PlatformAdmin.DoesNotExist:
            raise AuthenticationFailed("Platform admin account no longer exists.")

        if not admin.is_active:
            raise AuthenticationFailed("Platform admin account is disabled.")

        if admin.is_locked:
            raise AuthenticationFailed("Platform admin account is temporarily locked due to failed login attempts.")

        # 4. Enforce Session Invalidation Check (DB Session must exist, be active, and not expired)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        session_exists = PlatformAdminSession.objects.filter(
            admin=admin,
            session_token_hash=token_hash,
            is_active=True,
            expires_at__gt=timezone.now()
        ).exists()

        if not session_exists:
            raise AuthenticationFailed("Session has been terminated, logged out, or expired. Please log in again.")

        # Attach admin instance to request
        request.admin = admin
        return (admin, token)


try:
    from drf_spectacular.extensions import OpenApiAuthenticationExtension

    class PlatformAdminJWTAuthenticationScheme(OpenApiAuthenticationExtension):
        target_class = 'platform_admin.authentication.PlatformAdminJWTAuthentication'
        name = 'PlatformAdminAuth'

        def get_security_definition(self, auto_schema):
            return {
                'type': 'apiKey',
                'in': 'cookie',
                'name': 'muniim_admin_access',
                'description': 'HttpOnly JWT cookie for Platform Control Center (Super Admin). Header fallback: Authorization: Bearer <token>',
            }
except ImportError:
    pass
