import uuid
import jwt
from datetime import datetime, timedelta, timezone
from django.conf import settings
from rest_framework.response import Response

PLATFORM_JWT_SECRET = getattr(settings, 'SECRET_KEY', 'platform-secret-key-fallback')
ADMIN_ACCESS_COOKIE = "muniim_admin_access"
ADMIN_REFRESH_COOKIE = "muniim_admin_refresh"
ACCESS_TOKEN_LIFETIME = timedelta(hours=2)
REFRESH_TOKEN_LIFETIME = timedelta(days=7)


def generate_admin_tokens(admin):
    """
    Generates isolated JWT access and refresh tokens for Platform Admins.
    Payload is explicitly tagged with token_type='platform_admin' and a unique JTI.
    """
    now = datetime.now(timezone.utc)
    
    access_payload = {
        "jti": uuid.uuid4().hex,
        "admin_id": str(admin.id),
        "email": admin.email,
        "role": admin.role,
        "token_type": "platform_admin_access",
        "iat": now,
        "exp": now + ACCESS_TOKEN_LIFETIME,
    }
    
    refresh_payload = {
        "jti": uuid.uuid4().hex,
        "admin_id": str(admin.id),
        "token_type": "platform_admin_refresh",
        "iat": now,
        "exp": now + REFRESH_TOKEN_LIFETIME,
    }
    
    access_token = jwt.encode(access_payload, PLATFORM_JWT_SECRET, algorithm="HS256")
    refresh_token = jwt.encode(refresh_payload, PLATFORM_JWT_SECRET, algorithm="HS256")
    
    return access_token, refresh_token


def decode_admin_token(token: str, token_type="platform_admin_access"):
    """
    Decodes and validates a Platform Admin JWT token.
    """
    try:
        payload = jwt.decode(token, PLATFORM_JWT_SECRET, algorithms=["HS256"])
        if payload.get("token_type") != token_type:
            return None
        return payload
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None


def set_admin_auth_cookies(response: Response, access_token: str, refresh_token: str = None):
    """
    Sets isolated HttpOnly cookies for the Platform Control Center.
    Cookies are scoped specifically to prevent collision with regular ERP store cookies.
    """
    is_secure = getattr(settings, 'AUTH_COOKIE_SECURE', not getattr(settings, 'DEBUG', False))
    samesite = getattr(settings, 'AUTH_COOKIE_SAMESITE', 'Lax')
    
    response.set_cookie(
        key=ADMIN_ACCESS_COOKIE,
        value=access_token,
        max_age=int(ACCESS_TOKEN_LIFETIME.total_seconds()),
        httponly=True,
        secure=is_secure,
        samesite=samesite,
        path="/api/platform-admin/",
    )
    
    if refresh_token:
        response.set_cookie(
            key=ADMIN_REFRESH_COOKIE,
            value=refresh_token,
            max_age=int(REFRESH_TOKEN_LIFETIME.total_seconds()),
            httponly=True,
            secure=is_secure,
            samesite=samesite,
            path="/api/platform-admin/auth/",
        )
    return response


def clear_admin_auth_cookies(response: Response):
    """
    Clears Platform Admin authentication cookies on logout.
    """
    response.delete_cookie(key=ADMIN_ACCESS_COOKIE, path="/api/platform-admin/")
    response.delete_cookie(key=ADMIN_REFRESH_COOKIE, path="/api/platform-admin/auth/")
    return response
