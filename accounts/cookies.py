import datetime
from django.conf import settings
from rest_framework_simplejwt.settings import api_settings


def get_cookie_setting(name, default):
    return getattr(settings, name, default)


def get_access_token_cookie_name():
    return get_cookie_setting("AUTH_COOKIE_ACCESS", "access_token")


def get_refresh_token_cookie_name():
    return get_cookie_setting("AUTH_COOKIE_REFRESH", "refresh_token")


def get_access_cookie_path():
    return get_cookie_setting("AUTH_COOKIE_ACCESS_PATH", "/")


def get_refresh_cookie_path():
    return get_cookie_setting("AUTH_COOKIE_REFRESH_PATH", "/api/auth/")


def get_cookie_secure():
    return get_cookie_setting("AUTH_COOKIE_SECURE", not settings.DEBUG)


def get_cookie_httponly():
    return get_cookie_setting("AUTH_COOKIE_HTTPONLY", True)


def get_cookie_samesite():
    return get_cookie_setting("AUTH_COOKIE_SAMESITE", "Lax")


def get_access_token_max_age():
    lifetime = api_settings.ACCESS_TOKEN_LIFETIME
    if isinstance(lifetime, datetime.timedelta):
        return int(lifetime.total_seconds())
    return int(lifetime)


def get_refresh_token_max_age():
    lifetime = api_settings.REFRESH_TOKEN_LIFETIME
    if isinstance(lifetime, datetime.timedelta):
        return int(lifetime.total_seconds())
    return int(lifetime)


def get_access_token_from_request(request):
    cookie_name = get_access_token_cookie_name()
    return request.COOKIES.get(cookie_name)


def get_refresh_token_from_request(request):
    cookie_name = get_refresh_token_cookie_name()
    return request.COOKIES.get(cookie_name)


def set_auth_cookies(response, access_token=None, refresh_token=None):
    """
    Sets HttpOnly cookies for access_token and refresh_token on the given response.
    """
    secure = get_cookie_secure()
    httponly = get_cookie_httponly()
    samesite = get_cookie_samesite()

    if access_token:
        access_cookie_name = get_access_token_cookie_name()
        access_path = get_access_cookie_path()
        access_max_age = get_access_token_max_age()

        response.set_cookie(
            key=access_cookie_name,
            value=str(access_token),
            max_age=access_max_age,
            path=access_path,
            secure=secure,
            httponly=httponly,
            samesite=samesite,
        )

    if refresh_token:
        refresh_cookie_name = get_refresh_token_cookie_name()
        refresh_path = get_refresh_cookie_path()
        refresh_max_age = get_refresh_token_max_age()

        response.set_cookie(
            key=refresh_cookie_name,
            value=str(refresh_token),
            max_age=refresh_max_age,
            path=refresh_path,
            secure=secure,
            httponly=httponly,
            samesite=samesite,
        )

    return response


def clear_auth_cookies(response):
    """
    Deletes the access_token and refresh_token cookies from the given response.
    """
    access_cookie_name = get_access_token_cookie_name()
    refresh_cookie_name = get_refresh_token_cookie_name()
    access_path = get_access_cookie_path()
    refresh_path = get_refresh_cookie_path()
    samesite = get_cookie_samesite()

    response.delete_cookie(
        access_cookie_name,
        path=access_path,
        samesite=samesite,
    )
    response.delete_cookie(
        refresh_cookie_name,
        path=refresh_path,
        samesite=samesite,
    )

    return response
