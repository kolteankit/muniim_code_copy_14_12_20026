from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Count, Sum
from django.utils import timezone
from datetime import timedelta
from drf_spectacular.utils import extend_schema, OpenApiResponse

from tenants.models import Business, BusinessStatus, IndustryType
from accounts.models import User
from sales.models import Invoice
from ..models import PlatformAuditLog, PlatformAlert
from .base import PlatformAdminBaseView
from ..permissions import IsPlatformAdminAuthenticated, platform_permission_required


class PlatformOverviewStatsView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/overview/stats/
    Returns real-time platform key metrics across all businesses.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("dashboard.read")]

    @extend_schema(
        tags=["Platform Admin / Command Center & Dashboard"],
        operation_id="platform_admin_dashboard_stats",
        responses={200: OpenApiResponse(description="Platform overview metrics")}
    )
    def get(self, request):
        now = timezone.now()
        thirty_days_ago = now - timedelta(days=30)

        total_businesses = Business.objects.count()
        active_businesses = Business.objects.filter(status=BusinessStatus.ACTIVE, is_active=True).count()
        suspended_businesses = Business.objects.filter(status=BusinessStatus.SUSPENDED).count()
        archived_businesses = Business.objects.filter(status=BusinessStatus.ARCHIVED).count()

        total_users = User.objects.count()
        active_users = User.objects.filter(is_active=True).count()

        # 30-day GMV & Invoices
        recent_invoices = Invoice.objects.filter(created_at__gte=thirty_days_ago)
        gmv_agg = recent_invoices.aggregate(
            total_gmv=Sum('total_amount'),
            total_invoices=Count('id')
        )

        return Response({
            "success": True,
            "data": {
                "businesses": {
                    "total": total_businesses,
                    "active": active_businesses,
                    "suspended": suspended_businesses,
                    "archived": archived_businesses,
                },
                "users": {
                    "total": total_users,
                    "active": active_users,
                },
                "financials_30d": {
                    "platform_gmv": float(gmv_agg['total_gmv'] or 0.0),
                    "invoice_count": gmv_agg['total_invoices'] or 0,
                    "currency": "INR",
                },
                "timestamp": now.isoformat(),
            }
        }, status=status.HTTP_200_OK)


class IndustryBreakdownView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/overview/industry-stats/
    Returns store count and sales volume grouped by industry vertical.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("dashboard.read")]

    @extend_schema(
        tags=["Platform Admin / Command Center & Dashboard"],
        operation_id="platform_admin_dashboard_industry_breakdown",
        responses={200: OpenApiResponse(description="Industry breakdown statistics")}
    )
    def get(self, request):
        now = timezone.now()
        thirty_days_ago = now - timedelta(days=30)

        # Count per industry
        industry_counts = dict(
            Business.objects.values('industry_type').annotate(count=Count('id')).values_list('industry_type', 'count')
        )

        # GMV per industry
        industry_gmv = dict(
            Invoice.objects.filter(created_at__gte=thirty_days_ago)
            .values('business__industry_type')
            .annotate(gmv=Sum('total_amount'))
            .values_list('business__industry_type', 'gmv')
        )

        breakdown = []
        for code, label in IndustryType.choices:
            breakdown.append({
                "industry_code": code,
                "industry_name": label,
                "business_count": industry_counts.get(code, 0),
                "gmv_30d": float(industry_gmv.get(code, 0.0) or 0.0),
            })

        return Response({
            "success": True,
            "data": breakdown
        }, status=status.HTTP_200_OK)


class LiveActivityFeedView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/overview/activity-feed/
    Returns the latest 20 platform activities and security/ops alerts.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("dashboard.read")]

    @extend_schema(
        tags=["Platform Admin / Command Center & Dashboard"],
        operation_id="platform_admin_dashboard_activity_feed",
        responses={200: OpenApiResponse(description="Live platform activity feed")}
    )
    def get(self, request):
        recent_logs = PlatformAuditLog.objects.select_related('business').order_by('-occurred_at')[:20]
        
        feed = [
            {
                "id": str(log.id),
                "actor_email": log.actor_email,
                "category": log.category,
                "action": log.action,
                "outcome": log.outcome,
                "risk_level": log.risk_level,
                "target_type": log.target_type,
                "target_id": log.target_id,
                "business_name": log.business.name if log.business else None,
                "reason": log.reason,
                "occurred_at": log.occurred_at.isoformat(),
            }
            for log in recent_logs
        ]

        return Response({
            "success": True,
            "data": feed
        }, status=status.HTTP_200_OK)
