from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Q
from django.core.paginator import Paginator
from drf_spectacular.utils import extend_schema, OpenApiResponse

from ..models import PlatformAuditLog
from ..serializers import PlatformAuditLogSerializer
from .base import PlatformAdminBaseView
from ..permissions import IsPlatformAdminAuthenticated, platform_permission_required


class QueryAuditLogsView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/audit/logs/
    Searchable append-only audit trail with filtering and pagination.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("audit.read")]
    serializer_class = PlatformAuditLogSerializer

    @extend_schema(
        tags=["Platform Admin / Immutable Audit Logs"],
        operation_id="platform_admin_audit_logs_list",
        responses={200: PlatformAuditLogSerializer(many=True)}
    )
    def get(self, request):
        queryset = PlatformAuditLog.objects.select_related('business', 'actor').order_by('-occurred_at')

        # Filters
        category = request.query_params.get('category')
        if category:
            queryset = queryset.filter(category=category)

        action = request.query_params.get('action')
        if action:
            queryset = queryset.filter(action__icontains=action)

        actor_email = request.query_params.get('actor_email')
        if actor_email:
            queryset = queryset.filter(actor_email__icontains=actor_email)

        business_id = request.query_params.get('business_id')
        if business_id:
            queryset = queryset.filter(business_id=business_id)

        risk_level = request.query_params.get('risk_level')
        if risk_level:
            queryset = queryset.filter(risk_level=risk_level)

        outcome = request.query_params.get('outcome')
        if outcome:
            queryset = queryset.filter(outcome=outcome)

        from_date = request.query_params.get('from_date')
        if from_date:
            queryset = queryset.filter(occurred_at__gte=from_date)

        to_date = request.query_params.get('to_date')
        if to_date:
            queryset = queryset.filter(occurred_at__lte=to_date)

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 25)), 100)

        paginator = Paginator(queryset, page_size)
        paginated_page = paginator.get_page(page)

        serializer = PlatformAuditLogSerializer(paginated_page.object_list, many=True)
        return Response({
            "success": True,
            "data": serializer.data,
            "meta": {
                "total_records": paginator.count,
                "total_pages": paginator.num_pages,
                "current_page": page,
                "page_size": page_size,
            }
        }, status=status.HTTP_200_OK)


class AuditStateDiffView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/audit/logs/{id}/
    Returns full details and before-and-after JSON state diffs for a specific action.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("audit.read")]
    serializer_class = PlatformAuditLogSerializer

    @extend_schema(
        tags=["Platform Admin / Immutable Audit Logs"],
        operation_id="platform_admin_audit_logs_diff_detail",
        responses={200: OpenApiResponse(description="Audit state diff and details")}
    )
    def get(self, request, log_id):
        try:
            log_entry = PlatformAuditLog.objects.select_related('business', 'actor').get(id=log_id)
        except PlatformAuditLog.DoesNotExist:
            return Response({"success": False, "message": "Audit log entry not found."}, status=status.HTTP_404_NOT_FOUND)

        return Response({
            "success": True,
            "data": {
                "id": str(log_entry.id),
                "actor": {
                    "id": str(log_entry.actor_id) if log_entry.actor_id else None,
                    "email": log_entry.actor_email,
                    "role": log_entry.actor_role,
                },
                "category": log_entry.category,
                "action": log_entry.action,
                "outcome": log_entry.outcome,
                "risk_level": log_entry.risk_level,
                "target_type": log_entry.target_type,
                "target_id": log_entry.target_id,
                "business": {
                    "id": str(log_entry.business_id) if log_entry.business_id else None,
                    "name": log_entry.business.name if log_entry.business else None,
                } if log_entry.business else None,
                "reason": log_entry.reason,
                "before_state": log_entry.before_state,
                "after_state": log_entry.after_state,
                "network": {
                    "ip_address": log_entry.ip_address,
                    "user_agent": log_entry.user_agent,
                },
                "occurred_at": log_entry.occurred_at.isoformat(),
            }
        }, status=status.HTTP_200_OK)


class RetentionPoliciesView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/audit/retention-policies/
    Displays statutory data retention schedules.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("audit.read")]

    @extend_schema(
        tags=["Platform Admin / Immutable Audit Logs"],
        operation_id="platform_admin_audit_retention_policies",
        responses={200: OpenApiResponse(description="Statutory retention schedules")}
    )
    def get(self, request):
        policies = [
            {
                "subject": "SALES_INVOICES_AND_LEDGERS",
                "retention_years": 6,
                "statutory_basis": "Indian Central Goods and Services Tax (CGST) Act, 2017 (Sec 36)",
                "action": "IMMUTABLE_PRESERVE",
                "description": "Tax invoices, credit notes, and ledgers must be legally retained for 72 months from the annual return due date.",
            },
            {
                "subject": "PLATFORM_AUDIT_LOGS",
                "retention_years": 5,
                "statutory_basis": "Platform Governance & Security Compliance Standard",
                "action": "APPEND_ONLY_ARCHIVE",
                "description": "All administrative state changes, auth attempts, and approvals are retained in append-only storage.",
            },
            {
                "subject": "EXPORT_FILES",
                "retention_days": 7,
                "statutory_basis": "Data Protection & Ephemeral Storage Policy",
                "action": "AUTO_PURGE",
                "description": "Generated CSV/XLSX export files are automatically deleted after 7 days.",
            },
            {
                "subject": "ACTIVE_SESSIONS",
                "retention_days": 90,
                "statutory_basis": "Security Log Retention Policy",
                "action": "ARCHIVE_THEN_PURGE",
                "description": "Expired session tokens and metadata are purged after 90 days.",
            }
        ]
        return Response({"success": True, "data": policies}, status=status.HTTP_200_OK)
