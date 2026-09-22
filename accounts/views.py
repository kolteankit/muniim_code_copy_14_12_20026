from datetime import timedelta
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import extend_schema, OpenApiResponse
from rest_framework import generics, status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import (
    TokenObtainPairSerializer,
    TokenRefreshSerializer,
)
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from .cookies import (
    clear_auth_cookies,
    get_refresh_token_from_request,
    set_auth_cookies,
)
from .models import LoginAttempt, User
from .serializers import (
    EmptySerializer,
    LoginRequestSerializer,
    LoginResponseSerializer,
    LogoutResponseSerializer,
    RefreshResponseSerializer,
    RegisterSerializer,
    UserSerializer,
)


@extend_schema(tags=['Auth'])
class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                "success": True,
                "message": "User registered",
                "data": UserSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    username_field = 'email'

    def validate(self, attrs):
        data = super().validate(attrs)
        data['user'] = UserSerializer(self.user).data
        return data


def get_client_ip(request):
    return request.META.get('REMOTE_ADDR')


@extend_schema(
    tags=['Auth'],
    request=LoginRequestSerializer,
    responses={
        200: LoginResponseSerializer,
        401: OpenApiResponse(description="Invalid email or password."),
        429: OpenApiResponse(description="Too many failed login attempts. Account locked."),
    },
    description="Authenticates the user and sets HttpOnly access_token and refresh_token cookies. No tokens are returned in the response body.",
)
class LoginView(TokenObtainPairView):
    permission_classes = [AllowAny]
    serializer_class = CustomTokenObtainPairSerializer

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'

    MAX_FAILED_ATTEMPTS = 5
    LOCKOUT_MINUTES = 15

    def is_account_locked(self, email):
        cutoff_time = timezone.now() - timedelta(minutes=self.LOCKOUT_MINUTES)
        failed_attempts = LoginAttempt.objects.filter(
            email=email,
            is_success=False,
            attempted_at__gte=cutoff_time,
        ).count()
        return failed_attempts >= self.MAX_FAILED_ATTEMPTS

    def post(self, request, *args, **kwargs):
        email = request.data.get('email', '').strip().lower()
        ip = get_client_ip(request)
        user_obj = User.objects.filter(email=email).first()

        if self.is_account_locked(email):
            return Response(
                {
                    "success": False,
                    "message": (
                        "Too many failed login attempts. "
                        "Please try again later."
                    ),
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        serializer = self.get_serializer(data=request.data)

        try:
            serializer.is_valid(raise_exception=True)
        except AuthenticationFailed:
            LoginAttempt.objects.create(
                email=email,
                user=user_obj,
                is_success=False,
                ip_address=ip,
            )
            raise
        except Exception:
            LoginAttempt.objects.create(
                email=email,
                user=user_obj,
                is_success=False,
                ip_address=ip,
            )
            raise

        # Successful login attempt
        LoginAttempt.objects.create(
            email=email,
            user=serializer.user,
            is_success=True,
            ip_address=ip,
        )

        access_token = serializer.validated_data.get('access')
        refresh_token = serializer.validated_data.get('refresh')

        response = Response(
            {
                "success": True,
                "message": "Login successful",
                "data": {
                    "user": UserSerializer(serializer.user).data,
                },
            },
            status=status.HTTP_200_OK,
        )

        set_auth_cookies(
            response,
            access_token=access_token,
            refresh_token=refresh_token,
        )
        return response


@extend_schema(
    tags=['Auth'],
    request=EmptySerializer,
    responses={
        200: RefreshResponseSerializer,
        401: OpenApiResponse(description="Refresh token missing or invalid."),
    },
    description="Reads the refresh_token from HttpOnly cookie, validates/rotates it, and sets new HttpOnly access and refresh token cookies. No tokens in response body.",
)
class TokenRefreshCookieView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        refresh_token = get_refresh_token_from_request(request)

        if not refresh_token:
            return Response(
                {
                    "success": False,
                    "message": "Refresh token missing.",
                    "errors": {"detail": "Refresh token missing."},
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        serializer = TokenRefreshSerializer(data={'refresh': refresh_token})

        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as e:
            return Response(
                {
                    "success": False,
                    "message": "Invalid or expired refresh token.",
                    "errors": {"detail": str(e)},
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )
        except Exception as e:
            return Response(
                {
                    "success": False,
                    "message": "Authentication credentials are invalid or missing.",
                    "errors": {"detail": str(e)},
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        new_access = serializer.validated_data.get('access')
        new_refresh = serializer.validated_data.get('refresh')

        response = Response(
            {
                "success": True,
                "message": "Token refreshed successfully",
            },
            status=status.HTTP_200_OK,
        )

        set_auth_cookies(
            response,
            access_token=new_access,
            refresh_token=new_refresh,
        )
        return response


@extend_schema(
    tags=['Auth'],
    request=EmptySerializer,
    responses={
        200: LogoutResponseSerializer,
    },
    description="Reads refresh_token from HttpOnly cookie, blacklists it, and clears both access and refresh cookies. Accepts empty body.",
)
class LogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        refresh_token = get_refresh_token_from_request(request)

        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except Exception:
                # Logout remains safe if token is expired, invalid, or already blacklisted
                pass

        response = Response(
            {
                "success": True,
                "message": "Logout successful.",
            },
            status=status.HTTP_200_OK,
        )

        clear_auth_cookies(response)
        return response


@extend_schema(
    tags=['Auth'],
    responses={
        200: OpenApiResponse(description="CSRF cookie set successfully."),
    },
    description="Sets the csrftoken cookie for subsequent state-changing HTTP requests.",
)
@method_decorator(ensure_csrf_cookie, name='dispatch')
class CsrfTokenView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        return Response(
            {
                "success": True,
                "message": "CSRF cookie set.",
            },
            status=status.HTTP_200_OK,
        )


@extend_schema(
    tags=['Auth'],
    responses={200: UserSerializer},
    description="Returns the profile of the currently authenticated user based on the HttpOnly access_token cookie.",
)
class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(
            {
                "success": True,
                "data": UserSerializer(request.user).data,
            }
        )