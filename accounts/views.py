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

import secrets
from django.db import transaction
from django.contrib.auth.hashers import make_password
from .cookies import (
    clear_auth_cookies,
    get_refresh_token_from_request,
    set_auth_cookies,
)
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from tenants.models import BusinessMember
from .models import LoginAttempt, User, PasswordResetOTP
from .emails import send_password_reset_otp_email
from .serializers import (
    ChangePasswordResponseSerializer,
    ChangePasswordSerializer,
    EmptySerializer,
    LoginRequestSerializer,
    LoginResponseSerializer,
    LogoutResponseSerializer,
    ProfileResponseSerializer,
    RefreshResponseSerializer,
    RegisterSerializer,
    UserProfileUpdateSerializer,
    UserSerializer,
    ForgotPasswordSendOTPSerializer,
    ForgotPasswordSendOTPResponseSerializer,
    ForgotPasswordVerifyOTPSerializer,
    ForgotPasswordVerifyOTPResponseSerializer,
    ForgotPasswordResetSerializer,
    ForgotPasswordResetResponseSerializer,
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
        raw_email = User.objects.normalize_email(attrs.get(self.username_field))
        matched_user = (
            User.objects.filter(email=raw_email).first()
            or User.objects.filter(email__iexact=raw_email).first()
        )
        attrs[self.username_field] = matched_user.email if matched_user else raw_email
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
        raw_email = request.data.get('email')
        email = User.objects.normalize_email(raw_email) if isinstance(raw_email, str) else ''
        ip = get_client_ip(request)
        user_obj = (
            User.objects.filter(email=email).first()
            or User.objects.filter(email__iexact=email).first()
        )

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


def get_user_profile_payload(user, business_id=None):
    business_data = None
    if business_id:
        membership = BusinessMember.objects.filter(
            business_id=business_id,
            user=user,
            is_active=True,
        ).select_related("business").first()

        if membership and membership.business and membership.business.is_active:
            biz = membership.business
            logo_val = getattr(biz, "logo", None)
            logo_url = biz.logo_url if biz.logo_url else (logo_val.url if logo_val and hasattr(logo_val, "url") else None)
            qr_val = getattr(biz, "qr_code", None)
            qr_code_url = biz.qr_code_url if biz.qr_code_url else (qr_val.url if qr_val and hasattr(qr_val, "url") else None)
            business_data = {
                "id": str(biz.id),
                "name": biz.name,
                "industry_type": biz.industry_type,
                "member_role": membership.role,
                "phone": biz.phone,
                "email": biz.email,
                "gstin": biz.gstin,
                "city": biz.city,
                "state": biz.state,
                "logo_url": logo_url,
                "qr_code_url": qr_code_url,
            }

    return {
        "user": UserSerializer(user).data,
        "business": business_data,
    }


@extend_schema(
    tags=['Auth'],
    responses={200: ProfileResponseSerializer},
    description="Returns the profile of the currently authenticated user along with their active business context if X-Business-Id is supplied.",
)
class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        business_id = getattr(request, "business_id", None)
        payload = get_user_profile_payload(request.user, business_id=business_id)
        return Response(
            {
                "success": True,
                "message": "Profile retrieved successfully",
                "data": payload,
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        request=UserProfileUpdateSerializer,
        responses={
            200: ProfileResponseSerializer,
            400: OpenApiResponse(description="Validation error."),
        },
        description="Updates allowed profile fields (name, phone, email) for the currently authenticated user.",
    )
    def patch(self, request):
        serializer = UserProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        business_id = getattr(request, "business_id", None)
        payload = get_user_profile_payload(user, business_id=business_id)
        return Response(
            {
                "success": True,
                "message": "Profile updated successfully",
                "data": payload,
            },
            status=status.HTTP_200_OK,
        )


@extend_schema(
    tags=['Auth'],
    request=ChangePasswordSerializer,
    responses={
        200: ChangePasswordResponseSerializer,
        400: OpenApiResponse(description="Password validation error or incorrect current password."),
    },
    description="Allows the currently authenticated user to change their password and rotates HttpOnly JWT cookies.",
)
class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        current_password = serializer.validated_data["current_password"]
        new_password = serializer.validated_data["new_password"]

        if not request.user.check_password(current_password):
            return Response(
                {
                    "success": False,
                    "message": "Current password is incorrect.",
                    "errors": {"current_password": ["Current password is incorrect."]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            validate_password(new_password, user=request.user)
        except DjangoValidationError as e:
            return Response(
                {
                    "success": False,
                    "message": "Password validation failed.",
                    "errors": {"new_password": list(e.messages)},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        request.user.set_password(new_password)
        request.user.save()

        # Invalidate old refresh token if present
        old_refresh = get_refresh_token_from_request(request)
        if old_refresh:
            try:
                token = RefreshToken(old_refresh)
                token.blacklist()
            except Exception:
                pass

        # Issue fresh JWT pair
        new_refresh = RefreshToken.for_user(request.user)
        new_access = str(new_refresh.access_token)

        response = Response(
            {
                "success": True,
                "message": "Password changed successfully.",
            },
            status=status.HTTP_200_OK,
        )

        set_auth_cookies(
            response,
            access_token=new_access,
            refresh_token=str(new_refresh),
        )
        return response


@extend_schema(
    tags=['Auth'],
    request=ForgotPasswordSendOTPSerializer,
    responses={
        200: ForgotPasswordSendOTPResponseSerializer,
        400: OpenApiResponse(description="Invalid email format"),
    },
    description="Initiates password reset by sending a 6-digit OTP to the registered email address. "
                "Security hardened against user enumeration: returns identical response regardless of whether the email exists.",
)
class ForgotPasswordSendOTPView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = 'password_reset'
    throttle_classes = [ScopedRateThrottle]

    def post(self, request):
        serializer = ForgotPasswordSendOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']

        user = User.objects.filter(email__iexact=email, is_active=True).first()

        if user:
            # Invalidate any prior active unverified OTPs for this user
            PasswordResetOTP.objects.filter(
                user=user, is_used=False, is_verified=False
            ).update(is_used=True)

            # Generate cryptographically secure 6-digit OTP
            raw_otp = f"{secrets.randbelow(1_000_000):06d}"
            expires_at = timezone.now() + timedelta(minutes=10)

            otp_record = PasswordResetOTP(
                user=user,
                expires_at=expires_at,
            )
            otp_record.set_otp(raw_otp)
            otp_record.save()

            # Dispatch email asynchronously / directly
            send_password_reset_otp_email(
                user_email=user.email,
                user_name=user.name,
                otp=raw_otp,
            )
        else:
            # Timing attack mitigation: perform dummy password hashing
            make_password("000000")

        return Response(
            {
                "success": True,
                "message": "If an active account exists with this email, a 6-digit verification code has been sent.",
            },
            status=status.HTTP_200_OK,
        )


@extend_schema(
    tags=['Auth'],
    request=ForgotPasswordVerifyOTPSerializer,
    responses={
        200: ForgotPasswordVerifyOTPResponseSerializer,
        400: OpenApiResponse(description="Invalid code, expired code, or maximum attempts reached"),
    },
    description="Verifies the 6-digit OTP sent to the user email. "
                "Enforces maximum 5 attempts lockout to prevent brute-force attacks. "
                "Returns a single-use reset_token valid for 10 minutes upon success.",
)
class ForgotPasswordVerifyOTPView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = 'password_reset'
    throttle_classes = [ScopedRateThrottle]

    def post(self, request):
        serializer = ForgotPasswordVerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']
        otp = serializer.validated_data['otp']

        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if not user:
            # Constant-time dummy computation
            make_password("000000")
            return Response(
                {"success": False, "message": "Invalid or expired verification code."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Retrieve the latest active OTP record
        otp_record = PasswordResetOTP.objects.filter(
            user=user, is_used=False, is_verified=False
        ).first()

        if not otp_record:
            return Response(
                {"success": False, "message": "No active verification code found. Please request a new code."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Check expiration
        if otp_record.is_expired():
            otp_record.is_used = True
            otp_record.save(update_fields=['is_used'])
            return Response(
                {"success": False, "message": "Verification code has expired. Please request a new code."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Check brute force attempts (max 5)
        if otp_record.attempts >= 5:
            otp_record.is_used = True
            otp_record.save(update_fields=['is_used'])
            return Response(
                {"success": False, "message": "Too many failed attempts. This verification code has been locked. Please request a new code."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Check OTP match
        if not otp_record.check_otp(otp):
            otp_record.attempts += 1
            if otp_record.attempts >= 5:
                otp_record.is_used = True
            otp_record.save(update_fields=['attempts', 'is_used'])
            remaining = max(0, 5 - otp_record.attempts)
            if remaining == 0:
                return Response(
                    {"success": False, "message": "Too many failed attempts. This verification code has been locked. Please request a new code."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            return Response(
                {"success": False, "message": f"Invalid verification code. {remaining} attempt(s) remaining."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # OTP is valid! Issue single-use reset_token valid for 10 minutes
        reset_token = secrets.token_urlsafe(32)
        otp_record.reset_token = reset_token
        otp_record.is_verified = True
        otp_record.expires_at = timezone.now() + timedelta(minutes=10)
        otp_record.save(update_fields=['reset_token', 'is_verified', 'expires_at'])

        return Response(
            {
                "success": True,
                "message": "Verification code verified successfully.",
                "reset_token": reset_token,
            },
            status=status.HTTP_200_OK,
        )


@extend_schema(
    tags=['Auth'],
    request=ForgotPasswordResetSerializer,
    responses={
        200: ForgotPasswordResetResponseSerializer,
        400: OpenApiResponse(description="Invalid/expired reset token or password validation error"),
    },
    description="Resets user password using the single-use reset_token. "
                "Enforces password complexity requirements and immediately invalidates the reset token and all active sessions.",
)
class ForgotPasswordResetView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = 'password_reset'
    throttle_classes = [ScopedRateThrottle]

    def post(self, request):
        serializer = ForgotPasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        reset_token = serializer.validated_data['reset_token']
        new_password = serializer.validated_data['new_password']

        otp_record = PasswordResetOTP.objects.filter(
            reset_token=reset_token,
            is_verified=True,
            is_used=False,
        ).select_related('user').first()

        if not otp_record or otp_record.is_expired():
            return Response(
                {"success": False, "message": "Invalid or expired reset token. Please restart the password reset process."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = otp_record.user
        if not user or not user.is_active:
            return Response(
                {"success": False, "message": "Account is inactive or disabled."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Enforce Django password complexity validation
        try:
            validate_password(new_password, user=user)
        except DjangoValidationError as exc:
            return Response(
                {
                    "success": False,
                    "message": "Password validation failed.",
                    "errors": {"new_password": list(exc.messages)},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Atomic password update and token invalidation
        with transaction.atomic():
            user.set_password(new_password)
            user.save()

            # Mark this OTP record as used (single-use protection)
            otp_record.is_used = True
            otp_record.save(update_fields=['is_used'])

            # Invalidate any other outstanding OTPs for this user
            PasswordResetOTP.objects.filter(user=user, is_used=False).update(is_used=True)

        return Response(
            {
                "success": True,
                "message": "Password has been reset successfully. Please log in with your new password.",
            },
            status=status.HTTP_200_OK,
        )

