import hashlib
import jwt
from datetime import datetime, timedelta, timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone as dj_timezone

from ..models import PlatformAdmin, PlatformAdminSession, AuditCategory, AuditOutcome, RiskLevel
from ..serializers import (
    AdminLoginSerializer, MFAVerifySerializer, PlatformAdminSerializer,
    PlatformAdminSessionSerializer, AdminTokenRefreshSerializer,
    MFASetupResponseSerializer, MFAEnableSerializer, MFADisableSerializer
)
from ..tokens import (
    generate_admin_tokens, set_admin_auth_cookies, clear_admin_auth_cookies,
    decode_admin_token, PLATFORM_JWT_SECRET
)
from ..services.audit import AuditService
from ..services.mfa import MFAService
from drf_spectacular.utils import extend_schema, OpenApiResponse
from ..permissions import IsPlatformAdminAuthenticated


class AdminLoginView(APIView):
    """
    POST /api/platform-admin/auth/login/
    Verifies admin credentials. Returns MFA challenge if MFA active, or issues auth session.
    """
    authentication_classes = []
    permission_classes = []
    serializer_class = AdminLoginSerializer

    @extend_schema(
        tags=["Platform Admin / Authentication & Sessions"],
        operation_id="platform_admin_auth_login",
        responses={200: PlatformAdminSerializer}
    )
    def post(self, request):
        serializer = AdminLoginSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        email = serializer.validated_data["email"].strip().lower()
        password = serializer.validated_data["password"]

        try:
            admin = PlatformAdmin.objects.get(email=email)
        except PlatformAdmin.DoesNotExist:
            AuditService.log(
                action="auth.login.failed",
                category=AuditCategory.AUTH,
                outcome=AuditOutcome.DENIED,
                risk_level=RiskLevel.MEDIUM,
                target_type="PlatformAdmin",
                reason=f"Attempted login with non-existent email: {email}",
                request=request
            )
            return Response(
                {"success": False, "message": "Invalid email or password."},
                status=status.HTTP_401_UNAUTHORIZED
            )

        if not admin.is_active:
            return Response(
                {"success": False, "message": "This platform admin account is disabled."},
                status=status.HTTP_403_FORBIDDEN
            )

        if admin.is_locked:
            return Response(
                {"success": False, "message": f"Account locked until {admin.locked_until}. Contact Platform Owner."},
                status=status.HTTP_403_FORBIDDEN
            )

        # Check password
        if not admin.check_password(password):
            admin.failed_login_count += 1
            if admin.failed_login_count >= 5:
                admin.locked_until = dj_timezone.now() + timedelta(minutes=15)
            admin.save(update_fields=["failed_login_count", "locked_until"])

            AuditService.log(
                action="auth.login.failed_password",
                category=AuditCategory.AUTH,
                outcome=AuditOutcome.FAILED,
                risk_level=RiskLevel.HIGH if admin.failed_login_count >= 5 else RiskLevel.LOW,
                actor=admin,
                target_type="PlatformAdmin",
                target_id=str(admin.id),
                reason=f"Failed login attempt {admin.failed_login_count}/5",
                request=request
            )
            return Response(
                {"success": False, "message": "Invalid email or password."},
                status=status.HTTP_401_UNAUTHORIZED
            )

        # If MFA is enabled, return challenge token
        if admin.mfa_enabled:
            if not admin.mfa_secret:
                admin.mfa_secret = MFAService.generate_secret()
                admin.save(update_fields=["mfa_secret"])
            challenge_payload = {
                "admin_id": str(admin.id),
                "token_type": "platform_admin_mfa_challenge",
                "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            }
            challenge_token = jwt.encode(challenge_payload, PLATFORM_JWT_SECRET, algorithm="HS256")
            return Response({
                "success": True,
                "mfa_required": True,
                "challenge_token": challenge_token,
                "message": "Enter your 6-digit authenticator code."
            }, status=status.HTTP_200_OK)

        # Successful direct login
        return self._complete_login(admin, request)

    def _complete_login(self, admin, request):
        admin.failed_login_count = 0
        admin.locked_until = None
        admin.last_login_at = dj_timezone.now()
        admin.last_login_ip = AuditService.get_client_ip(request)
        admin.save(update_fields=["failed_login_count", "locked_until", "last_login_at", "last_login_ip"])

        access_token, refresh_token = generate_admin_tokens(admin)
        token_hash = hashlib.sha256(access_token.encode()).hexdigest()

        # Create session record
        PlatformAdminSession.objects.create(
            admin=admin,
            session_token_hash=token_hash,
            ip_address=admin.last_login_ip,
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:500],
            expires_at=dj_timezone.now() + timedelta(hours=2),
        )

        AuditService.log(
            action="auth.login.success",
            category=AuditCategory.AUTH,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.LOW,
            actor=admin,
            target_type="PlatformAdmin",
            target_id=str(admin.id),
            reason="Platform Admin logged in successfully",
            request=request
        )

        response = Response({
            "success": True,
            "message": "Login successful.",
            "admin": PlatformAdminSerializer(admin).data,
            "tokens": {
                "access": access_token,
                "refresh": refresh_token,
            }
        }, status=status.HTTP_200_OK)

        return set_admin_auth_cookies(response, access_token, refresh_token)


class MFAVerifyView(APIView):
    """
    POST /api/platform-admin/auth/mfa/verify/
    Verifies 6-digit TOTP code and completes login.
    """
    authentication_classes = []
    permission_classes = []
    serializer_class = MFAVerifySerializer

    @extend_schema(
        tags=["Platform Admin / Authentication & Sessions"],
        operation_id="platform_admin_auth_mfa_verify",
        responses={200: PlatformAdminSerializer}
    )
    def post(self, request):
        serializer = MFAVerifySerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        challenge_token = serializer.validated_data["challenge_token"]
        totp_code = serializer.validated_data["totp_code"]

        payload = decode_admin_token(challenge_token, token_type="platform_admin_mfa_challenge")
        if not payload:
            return Response(
                {"success": False, "message": "MFA challenge has expired or is invalid. Please log in again."},
                status=status.HTTP_401_UNAUTHORIZED
            )

        try:
            admin = PlatformAdmin.objects.get(id=payload["admin_id"])
        except PlatformAdmin.DoesNotExist:
            return Response({"success": False, "message": "Admin account not found."}, status=status.HTTP_404_NOT_FOUND)

        if not MFAService.verify_totp(admin.mfa_secret, totp_code):
            AuditService.log(
                action="auth.mfa.failed",
                category=AuditCategory.AUTH,
                outcome=AuditOutcome.FAILED,
                risk_level=RiskLevel.HIGH,
                actor=admin,
                target_type="PlatformAdmin",
                target_id=str(admin.id),
                reason="Invalid TOTP MFA code entered",
                request=request
            )
            return Response(
                {"success": False, "message": "Invalid 6-digit verification code."},
                status=status.HTTP_401_UNAUTHORIZED
            )

        # Login completion
        admin.failed_login_count = 0
        admin.locked_until = None
        admin.last_login_at = dj_timezone.now()
        admin.last_login_ip = AuditService.get_client_ip(request)
        admin.save(update_fields=["failed_login_count", "locked_until", "last_login_at", "last_login_ip"])

        access_token, refresh_token = generate_admin_tokens(admin)
        token_hash = hashlib.sha256(access_token.encode()).hexdigest()

        PlatformAdminSession.objects.create(
            admin=admin,
            session_token_hash=token_hash,
            ip_address=admin.last_login_ip,
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:500],
            expires_at=dj_timezone.now() + timedelta(hours=2),
        )

        AuditService.log(
            action="auth.mfa.success",
            category=AuditCategory.AUTH,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.LOW,
            actor=admin,
            target_type="PlatformAdmin",
            target_id=str(admin.id),
            reason="MFA verification passed; session created",
            request=request
        )

        response = Response({
            "success": True,
            "message": "MFA verified. Login successful.",
            "admin": PlatformAdminSerializer(admin).data,
            "tokens": {
                "access": access_token,
                "refresh": refresh_token,
            }
        }, status=status.HTTP_200_OK)

        return set_admin_auth_cookies(response, access_token, refresh_token)


from .base import PlatformAdminBaseView


class AdminLogoutView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/auth/logout/
    Terminates current admin session and clears cookies.
    """

    @extend_schema(
        tags=["Platform Admin / Authentication & Sessions"],
        operation_id="platform_admin_auth_logout",
        request=None,
        responses={200: PlatformAdminSerializer}
    )
    def post(self, request):
        admin = request.admin
        # Invalidate active session for this token
        auth_header = request.headers.get('Authorization', '')
        token = auth_header.split(' ')[1] if auth_header.startswith('Bearer ') else request.COOKIES.get('muniim_admin_access', '')
        if token:
            token_hash = hashlib.sha256(token.encode()).hexdigest()
            PlatformAdminSession.objects.filter(admin=admin, session_token_hash=token_hash).update(is_active=False)

        AuditService.log(
            action="auth.logout",
            category=AuditCategory.AUTH,
            outcome=AuditOutcome.SUCCESS,
            actor=admin,
            target_type="PlatformAdmin",
            target_id=str(admin.id),
            reason="Admin logged out",
            request=request
        )

        response = Response({"success": True, "message": "Logged out successfully."}, status=status.HTTP_200_OK)
        return clear_admin_auth_cookies(response)


class AdminMeView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/auth/me/
    Returns authenticated super admin's profile and effective permissions.
    """
    serializer_class = PlatformAdminSerializer

    @extend_schema(
        tags=["Platform Admin / Authentication & Sessions"],
        operation_id="platform_admin_auth_me",
        responses={200: PlatformAdminSerializer}
    )
    def get(self, request):
        return Response({
            "success": True,
            "admin": PlatformAdminSerializer(request.admin).data
        }, status=status.HTTP_200_OK)


class AdminSessionsListView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/auth/sessions/
    Lists all active sessions.
    """
    serializer_class = PlatformAdminSessionSerializer

    @extend_schema(
        tags=["Platform Admin / Authentication & Sessions"],
        operation_id="platform_admin_auth_sessions_list",
        responses={200: PlatformAdminSessionSerializer(many=True)}
    )
    def get(self, request):
        admin = request.admin
        if admin.role == "PLATFORM_OWNER" or admin.has_perm("admin.manage"):
            sessions = PlatformAdminSession.objects.filter(is_active=True).select_related('admin')
        else:
            sessions = PlatformAdminSession.objects.filter(admin=admin, is_active=True)

        return Response({
            "success": True,
            "sessions": PlatformAdminSessionSerializer(sessions, many=True).data
        }, status=status.HTTP_200_OK)


class TerminateSessionView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/auth/sessions/{id}/terminate/
    Terminates an active session.
    """

    @extend_schema(
        tags=["Platform Admin / Authentication & Sessions"],
        operation_id="platform_admin_auth_session_terminate",
        request=None,
        responses={200: PlatformAdminSessionSerializer}
    )
    def post(self, request, session_id):
        admin = request.admin
        try:
            session = PlatformAdminSession.objects.get(id=session_id, is_active=True)
        except PlatformAdminSession.DoesNotExist:
            return Response({"success": False, "message": "Session not found or already inactive."}, status=status.HTTP_404_NOT_FOUND)

        if session.admin_id != admin.id and admin.role != "PLATFORM_OWNER" and not admin.has_perm("admin.manage"):
            return Response({"success": False, "message": "You cannot terminate another admin's session."}, status=status.HTTP_403_FORBIDDEN)

        session.is_active = False
        session.save(update_fields=['is_active'])

        AuditService.log(
            action="session.terminate",
            category=AuditCategory.SECURITY,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.MEDIUM,
            actor=admin,
            target_type="PlatformAdminSession",
            target_id=str(session.id),
            reason=f"Session terminated by {admin.email}",
            request=request
        )

        return Response({"success": True, "message": "Session terminated successfully."}, status=status.HTTP_200_OK)


class AdminTokenRefreshView(APIView):
    """
    POST /api/platform-admin/auth/refresh/
    Refreshes admin access token using HttpOnly refresh cookie or body payload.
    Issues a new access token and creates an active session.
    """
    authentication_classes = []
    permission_classes = []
    serializer_class = AdminTokenRefreshSerializer

    @extend_schema(
        tags=["Platform Admin / Authentication & Sessions"],
        operation_id="platform_admin_auth_refresh",
        request=AdminTokenRefreshSerializer,
        responses={200: PlatformAdminSerializer}
    )
    def post(self, request):
        refresh_token = request.COOKIES.get("muniim_admin_refresh")
        if not refresh_token and hasattr(request, 'data'):
            refresh_token = request.data.get("refresh_token") or request.data.get("refresh")

        if not refresh_token:
            return Response(
                {"success": False, "message": "Refresh token is missing."},
                status=status.HTTP_400_BAD_REQUEST
            )

        payload = decode_admin_token(refresh_token, token_type="platform_admin_refresh")
        if not payload:
            return Response(
                {"success": False, "message": "Refresh token is invalid or expired."},
                status=status.HTTP_401_UNAUTHORIZED
            )

        admin_id = payload.get("admin_id")
        try:
            admin = PlatformAdmin.objects.get(id=admin_id)
        except PlatformAdmin.DoesNotExist:
            return Response(
                {"success": False, "message": "Admin account not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        if not admin.is_active:
            return Response(
                {"success": False, "message": "Platform admin account is disabled."},
                status=status.HTTP_403_FORBIDDEN
            )

        if admin.is_locked:
            return Response(
                {"success": False, "message": f"Account locked until {admin.locked_until}."},
                status=status.HTTP_403_FORBIDDEN
            )

        # Issue new token pair
        access_token, new_refresh_token = generate_admin_tokens(admin)
        token_hash = hashlib.sha256(access_token.encode()).hexdigest()

        # Create session record
        PlatformAdminSession.objects.create(
            admin=admin,
            session_token_hash=token_hash,
            ip_address=AuditService.get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:500],
            expires_at=dj_timezone.now() + timedelta(hours=2),
        )

        AuditService.log(
            action="auth.token.refresh",
            category=AuditCategory.AUTH,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.LOW,
            actor=admin,
            target_type="PlatformAdmin",
            target_id=str(admin.id),
            reason="Admin access token refreshed",
            request=request
        )

        response = Response({
            "success": True,
            "message": "Token refreshed successfully.",
            "admin": PlatformAdminSerializer(admin).data,
            "tokens": {
                "access": access_token,
                "refresh": new_refresh_token,
            }
        }, status=status.HTTP_200_OK)

        return set_admin_auth_cookies(response, access_token, new_refresh_token)


class MFASetupView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/auth/mfa/setup/
    Generates or fetches the MFA TOTP secret and otpauth:// provisioning URI for QR code setup.
    """
    serializer_class = MFASetupResponseSerializer

    @extend_schema(
        tags=["Platform Admin / Authentication & Sessions"],
        operation_id="platform_admin_auth_mfa_setup",
        responses={200: MFASetupResponseSerializer}
    )
    def get(self, request):
        admin = request.admin
        if not admin.mfa_secret:
            admin.mfa_secret = MFAService.generate_secret()
            admin.save(update_fields=["mfa_secret"])

        provisioning_uri = MFAService.get_provisioning_uri(admin.mfa_secret, admin.email)

        return Response({
            "success": True,
            "secret": admin.mfa_secret,
            "provisioning_uri": provisioning_uri,
            "mfa_enabled": admin.mfa_enabled
        }, status=status.HTTP_200_OK)


class MFAEnableView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/auth/mfa/enable/
    Verifies initial TOTP code from authenticator app and enables MFA for the admin.
    """
    serializer_class = MFAEnableSerializer

    @extend_schema(
        tags=["Platform Admin / Authentication & Sessions"],
        operation_id="platform_admin_auth_mfa_enable",
        request=MFAEnableSerializer,
        responses={200: OpenApiResponse(description="MFA enabled successfully")}
    )
    def post(self, request):
        admin = request.admin
        serializer = MFAEnableSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        totp_code = serializer.validated_data["totp_code"]
        if not admin.mfa_secret:
            return Response(
                {"success": False, "message": "MFA secret not initialized. Call GET /auth/mfa/setup/ first."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not MFAService.verify_totp(admin.mfa_secret, totp_code):
            return Response(
                {"success": False, "message": "Invalid 6-digit verification code."},
                status=status.HTTP_400_BAD_REQUEST
            )

        admin.mfa_enabled = True
        admin.save(update_fields=["mfa_enabled"])

        AuditService.log(
            action="auth.mfa.enabled",
            category=AuditCategory.SECURITY,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.MEDIUM,
            actor=admin,
            target_type="PlatformAdmin",
            target_id=str(admin.id),
            reason="Admin enabled TOTP Multi-Factor Authentication",
            request=request
        )

        return Response({
            "success": True,
            "message": "Multi-Factor Authentication enabled successfully."
        }, status=status.HTTP_200_OK)


class MFADisableView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/auth/mfa/disable/
    Disables MFA after verifying admin password.
    """
    serializer_class = MFADisableSerializer

    @extend_schema(
        tags=["Platform Admin / Authentication & Sessions"],
        operation_id="platform_admin_auth_mfa_disable",
        request=MFADisableSerializer,
        responses={200: OpenApiResponse(description="MFA disabled successfully")}
    )
    def post(self, request):
        admin = request.admin
        serializer = MFADisableSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        password = serializer.validated_data["password"]
        if not admin.check_password(password):
            return Response({"success": False, "message": "Incorrect password."}, status=status.HTTP_400_BAD_REQUEST)

        admin.mfa_enabled = False
        admin.save(update_fields=["mfa_enabled"])

        AuditService.log(
            action="auth.mfa.disabled",
            category=AuditCategory.SECURITY,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.HIGH,
            actor=admin,
            target_type="PlatformAdmin",
            target_id=str(admin.id),
            reason="Admin disabled TOTP Multi-Factor Authentication",
            request=request
        )

        return Response({
            "success": True,
            "message": "Multi-Factor Authentication disabled."
        }, status=status.HTTP_200_OK)
