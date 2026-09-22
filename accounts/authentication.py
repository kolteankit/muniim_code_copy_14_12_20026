from rest_framework_simplejwt.authentication import JWTAuthentication
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from accounts.cookies import get_access_token_from_request, get_access_token_cookie_name


class CookieJWTAuthentication(JWTAuthentication):
    """
    Custom JWT Authentication class that extracts the JWT access token
    from HttpOnly cookies first. If not found in cookies, falls back to
    checking the standard Authorization: Bearer <token> header for backward compatibility.
    """

    def authenticate(self, request):
        # 1. Try reading access token from HttpOnly cookie
        raw_token = get_access_token_from_request(request)

        if raw_token is not None:
            validated_token = self.get_validated_token(raw_token)
            return self.get_user(validated_token), validated_token

        # 2. Fallback to Authorization header if cookie is absent
        header = self.get_header(request)
        if header is not None:
            raw_token = self.get_raw_token(header)
            if raw_token is not None:
                validated_token = self.get_validated_token(raw_token)
                return self.get_user(validated_token), validated_token

        return None


class CookieJWTAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = 'accounts.authentication.CookieJWTAuthentication'
    name = 'cookieAuth'

    def get_security_definition(self, auto_schema):
        return {
            'type': 'apiKey',
            'in': 'cookie',
            'name': get_access_token_cookie_name(),
            'description': 'HttpOnly JWT access token stored in browser cookie',
        }
