from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from drf_spectacular.utils import extend_schema, OpenApiResponse

from ..models import PlatformAlert, AlertStatus, AuditCategory, AuditOutcome, RiskLevel
from ..serializers import PlatformAlertSerializer, AlertSuppressSerializer
from ..services.audit import AuditService
from .base import PlatformAdminBaseView
from ..permissions import IsPlatformAdminAuthenticated, platform_permission_required


class ListActiveAlertsView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/alerts/
    Returns active deduplicated warnings and alerts across security, infrastructure, and billing.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("alerts.read")]
    serializer_class = PlatformAlertSerializer

    @extend_schema(
        tags=["Platform Admin / Alert Center"],
        operation_id="platform_admin_alerts_list",
        responses={200: PlatformAlertSerializer(many=True)}
    )
    def get(self, request):
        queryset = PlatformAlert.objects.select_related('business', 'acknowledged_by').order_by('-last_seen_at')

        status_param = request.query_params.get('status')
        if status_param and status_param.upper() != 'ALL':
            queryset = queryset.filter(status=status_param.upper())
        elif not status_param:
            # Default to open and acknowledged
            queryset = queryset.filter(status__in=[AlertStatus.OPEN, AlertStatus.ACKNOWLEDGED])

        severity = request.query_params.get('severity')
        if severity and severity.upper() != 'ALL':
            queryset = queryset.filter(severity=severity.upper())

        category = request.query_params.get('category')
        if category and category.upper() != 'ALL':
            queryset = queryset.filter(category=category.upper())

        serializer = PlatformAlertSerializer(queryset, many=True)
        return Response({"success": True, "data": serializer.data}, status=status.HTTP_200_OK)


class AcknowledgeAlertView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/alerts/{id}/acknowledge/
    Marks an alert as acknowledged by the current admin.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("alerts.manage")]

    @extend_schema(
        tags=["Platform Admin / Alert Center"],
        operation_id="platform_admin_alerts_acknowledge",
        request=None,
        responses={200: OpenApiResponse(description="Alert acknowledged")}
    )
    def post(self, request, alert_id):
        try:
            alert = PlatformAlert.objects.get(id=alert_id)
        except PlatformAlert.DoesNotExist:
            return Response({"success": False, "message": "Alert not found."}, status=status.HTTP_404_NOT_FOUND)

        alert.status = AlertStatus.ACKNOWLEDGED
        alert.acknowledged_by = request.admin
        alert.acknowledged_at = timezone.now()
        alert.save(update_fields=["status", "acknowledged_by", "acknowledged_at"])

        AuditService.log(
            action="alert.acknowledge",
            category=AuditCategory.ADMIN,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.LOW,
            actor=request.admin,
            target_type="PlatformAlert",
            target_id=str(alert.id),
            reason=f"Acknowledged alert: {alert.title}",
            request=request
        )

        return Response({"success": True, "message": "Alert acknowledged."}, status=status.HTTP_200_OK)


class ResolveAlertView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/alerts/{id}/resolve/
    Closes an alert once root cause is resolved.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("alerts.manage")]

    @extend_schema(
        tags=["Platform Admin / Alert Center"],
        operation_id="platform_admin_alerts_resolve",
        request=None,
        responses={200: OpenApiResponse(description="Alert resolved")}
    )
    def post(self, request, alert_id):
        try:
            alert = PlatformAlert.objects.get(id=alert_id)
        except PlatformAlert.DoesNotExist:
            return Response({"success": False, "message": "Alert not found."}, status=status.HTTP_404_NOT_FOUND)

        alert.status = AlertStatus.RESOLVED
        alert.save(update_fields=["status"])

        AuditService.log(
            action="alert.resolve",
            category=AuditCategory.ADMIN,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.MEDIUM,
            actor=request.admin,
            target_type="PlatformAlert",
            target_id=str(alert.id),
            reason=f"Resolved alert: {alert.title}",
            request=request
        )

        return Response({"success": True, "message": "Alert resolved."}, status=status.HTTP_200_OK)


class SuppressAlertView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/alerts/{id}/suppress/
    Silences recurring alerts.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("alerts.manage")]
    serializer_class = AlertSuppressSerializer

    @extend_schema(
        tags=["Platform Admin / Alert Center"],
        operation_id="platform_admin_alerts_suppress",
        request=AlertSuppressSerializer,
        responses={200: OpenApiResponse(description="Alert suppressed")}
    )
    def post(self, request, alert_id):
        try:
            alert = PlatformAlert.objects.get(id=alert_id)
        except PlatformAlert.DoesNotExist:
            return Response({"success": False, "message": "Alert not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = AlertSuppressSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
        reason = serializer.validated_data.get("reason", "Suppressed by admin")

        alert.status = AlertStatus.SUPPRESSED
        alert.save(update_fields=["status"])

        AuditService.log(
            action="alert.suppress",
            category=AuditCategory.ADMIN,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.MEDIUM,
            actor=request.admin,
            target_type="PlatformAlert",
            target_id=str(alert.id),
            reason=f"Suppressed alert: {reason}",
            request=request
        )

        return Response({"success": True, "message": "Alert suppressed."}, status=status.HTTP_200_OK)
