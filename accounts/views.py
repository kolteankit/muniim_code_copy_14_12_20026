# from django.http import request
from django.shortcuts import render
from drf_spectacular.utils import extend_schema, OpenApiResponse
from rest_framework import generics, status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .serializers import RegisterSerializer, UserSerializer, LogoutSerializer
from rest_framework_simplejwt.exceptions import TokenError
from .models import User, LoginAttempt
from rest_framework.throttling import ScopedRateThrottle
from django.utils import timezone
from datetime import timedelta
from rest_framework_simplejwt.tokens import RefreshToken


@extend_schema(tags=['Auth'])
class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {"success": True, "message": "User registered", "data": UserSerializer(user).data},
            status=status.HTTP_201_CREATED
        )


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    username_field = 'email'

    def validate(self, attrs):
        data = super().validate(attrs)
        data['user'] = UserSerializer(self.user).data
        return data


def get_client_ip(request):
    return request.META.get('REMOTE_ADDR')

@extend_schema(tags=['Auth'])
class LoginView(TokenObtainPairView):
    permission_classes = [AllowAny]
    serializer_class = CustomTokenObtainPairSerializer

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'

    MAX_FAILED_ATTEMPTS = 5
    LOCKOUT_MINUTES = 15

    def is_account_locked(self, email):
        cutoff_time = timezone.now() - timedelta(
            minutes=self.LOCKOUT_MINUTES
        )

        failed_attempts = LoginAttempt.objects.filter(
            email=email,
            is_success=False,
            attempted_at__gte=cutoff_time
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
                    )
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )

        try:
            response = super().post(
                request,
                *args,
                **kwargs
            )

            # Successful login
            LoginAttempt.objects.create(
                email=email,
                user=user_obj,
                is_success=True,
                ip_address=ip
            )

            return response

        except AuthenticationFailed:

            # Failed login
            LoginAttempt.objects.create(
                email=email,
                user=user_obj,
                is_success=False,
                ip_address=ip
            )

            raise


@extend_schema(
    tags=['Auth'],
    request=LogoutSerializer,
    responses={
        205: OpenApiResponse(description="Logout successful."),
        400: OpenApiResponse(description="Invalid or missing refresh token.")
    }
)
class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get('refresh')

        if not refresh_token:
            return Response(
                {
                    "success": False,
                    "message": "Refresh token is required."
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            token = RefreshToken(refresh_token)
            token.blacklist()

            return Response(
                {
                    "success": True,
                    "message": "Logout successful."
                },
                status=status.HTTP_205_RESET_CONTENT
            )

        except Exception:
            return Response(
                {
                    "success": False,
                    "message": "Invalid or already blacklisted refresh token."
                },
                status=status.HTTP_400_BAD_REQUEST
            )

@extend_schema(
    tags=['Auth'],
    responses={200: UserSerializer}
)
class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"success": True, "data": UserSerializer(request.user).data})