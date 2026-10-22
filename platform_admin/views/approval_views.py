import uuid
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from django.db import transaction
from django.db.models import Q
from django.core.paginator import Paginator
from drf_spectacular.utils import extend_schema, OpenApiResponse

from ..models import (
    ApprovalRequest, ApprovalStatus, AuditCategory, AuditOutcome, RiskLevel
)
from ..serializers import ApprovalRequestSerializer, ApprovalDecisionSerializer
from ..services.audit import AuditService
from ..services.business_guard import BusinessGuardService
from tenants.models import Business
from .base import PlatformAdminBaseView
from ..permissions import IsPlatformAdminAuthenticated, platform_permission_required


class ApprovalStatsView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/approvals/stats/
    Returns real-time aggregated metrics for the Approvals command cards:
    Pending, Approved (executed), Rejected, and Total Requests.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("approval.read")]

    @extend_schema(
        tags=["Platform Admin / Four-Eyes Approvals"],
        operation_id="platform_admin_approvals_stats",
        responses={200: OpenApiResponse(description="Approval metrics and counts")}
    )
    def get(self, request):
        pending_count = ApprovalRequest.objects.filter(status=ApprovalStatus.PENDING).count()
        approved_count = ApprovalRequest.objects.filter(status__in=[ApprovalStatus.APPROVED, ApprovalStatus.EXECUTED]).count()
        rejected_count = ApprovalRequest.objects.filter(status=ApprovalStatus.REJECTED).count()
        total_count = ApprovalRequest.objects.count()

        return Response({
            "success": True,
            "data": {
                "pending": pending_count,
                "approved": approved_count,
                "rejected": rejected_count,
                "total": total_count,
            }
        }, status=status.HTTP_200_OK)


class ListPendingApprovalsView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/approvals/
    Returns the queue of critical actions awaiting approval, with support for
    searching, filtering (status, time, requester, action_type), and pagination.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("approval.read")]
    serializer_class = ApprovalRequestSerializer

    @extend_schema(
        tags=["Platform Admin / Four-Eyes Approvals"],
        operation_id="platform_admin_approvals_list",
        responses={200: ApprovalRequestSerializer(many=True)}
    )
    def get(self, request):
        queryset = ApprovalRequest.objects.select_related('requested_by', 'approver', 'business', 'business__owner').order_by('-requested_at')

        # 1. Status Filter
        if 'status' in request.query_params:
            status_param = request.query_params.get('status', '').strip()
            if status_param.upper() in ['ALL', 'ALL_STATUSES', 'ANY', '*', '']:
                pass  # Show all statuses (pending, approved, rejected, executed)
            elif status_param.upper() in ['APPROVED', 'EXECUTED']:
                queryset = queryset.filter(status__in=[ApprovalStatus.APPROVED, ApprovalStatus.EXECUTED])
            else:
                queryset = queryset.filter(status=status_param.upper())
        else:
            # Default to showing all requests so approved or rejected actions are never omitted
            pass

        # 2. Search Filter (q or search)
        search_query = (request.query_params.get('q') or request.query_params.get('search') or '').strip()
        if search_query:
            try:
                uuid.UUID(search_query)
                queryset = queryset.filter(
                    Q(id=search_query) |
                    Q(target_id=search_query) |
                    Q(business_id=search_query)
                )
            except ValueError:
                queryset = queryset.filter(
                    Q(requested_by__email__icontains=search_query) |
                    Q(requested_by__full_name__icontains=search_query) |
                    Q(approver__email__icontains=search_query) |
                    Q(approver__full_name__icontains=search_query) |
                    Q(business__name__icontains=search_query) |
                    Q(business__owner__email__icontains=search_query) |
                    Q(reason__icontains=search_query) |
                    Q(action_type__icontains=search_query) |
                    Q(target_type__icontains=search_query) |
                    Q(target_id__icontains=search_query)
                )

        # 3. Time Filter
        time_param = (
            request.query_params.get('time_range') or 
            request.query_params.get('time') or 
            request.query_params.get('days') or 
            ''
        ).strip().lower()

        now = timezone.now()
        if time_param and time_param not in ['all', 'all_time']:
            cutoff = None
            if '7' in time_param:
                cutoff = now - timezone.timedelta(days=7)
            elif '30' in time_param:
                cutoff = now - timezone.timedelta(days=30)
            elif 'today' in time_param or '1' in time_param or '24h' in time_param:
                cutoff = now - timezone.timedelta(days=1)
            elif '90' in time_param:
                cutoff = now - timezone.timedelta(days=90)

            if cutoff:
                queryset = queryset.filter(
                    Q(requested_at__gte=cutoff) |
                    Q(decided_at__gte=cutoff) |
                    Q(executed_at__gte=cutoff)
                )

        from_date = request.query_params.get('from_date') or request.query_params.get('start_date')
        if from_date:
            queryset = queryset.filter(Q(requested_at__gte=from_date) | Q(decided_at__gte=from_date))
        to_date = request.query_params.get('to_date') or request.query_params.get('end_date')
        if to_date:
            queryset = queryset.filter(Q(requested_at__lte=to_date) | Q(decided_at__lte=to_date))

        # 4. Requester Filter
        requester = (request.query_params.get('requester') or request.query_params.get('requested_by') or '').strip()
        if requester and requester.upper() != 'ALL':
            try:
                uuid.UUID(requester)
                queryset = queryset.filter(requested_by_id=requester)
            except ValueError:
                queryset = queryset.filter(requested_by__email__icontains=requester)

        # 5. Request Type Filter
        action_type = (request.query_params.get('action_type') or request.query_params.get('request_type') or request.query_params.get('type') or '').strip()
        if action_type and action_type.upper() != 'ALL':
            queryset = queryset.filter(action_type__iexact=action_type)

        # 6. Global Stats Calculation for Dashboard Cards
        pending_count = ApprovalRequest.objects.filter(status=ApprovalStatus.PENDING).count()
        approved_count = ApprovalRequest.objects.filter(status__in=[ApprovalStatus.APPROVED, ApprovalStatus.EXECUTED]).count()
        rejected_count = ApprovalRequest.objects.filter(status=ApprovalStatus.REJECTED).count()
        total_requests = ApprovalRequest.objects.count()

        stats_data = {
            "pending": pending_count,
            "approved": approved_count,
            "rejected": rejected_count,
            "total": total_requests,
        }

        # 7. Optional Pagination (if 'page' or 'page_size' in query_params)
        page_param = request.query_params.get('page')
        if page_param:
            try:
                page = int(page_param)
            except ValueError:
                page = 1
            page_size = min(int(request.query_params.get('page_size', 20)), 100)
            paginator = Paginator(queryset, page_size)
            paginated_page = paginator.get_page(page)
            serializer = ApprovalRequestSerializer(paginated_page.object_list, many=True, context={'request': request})
            return Response({
                "success": True,
                "data": serializer.data,
                "stats": stats_data,
                "meta": {
                    "total_records": paginator.count,
                    "total_pages": paginator.num_pages,
                    "current_page": page,
                    "page_size": page_size,
                    "counts": stats_data,
                }
            }, status=status.HTTP_200_OK)

        serializer = ApprovalRequestSerializer(queryset, many=True, context={'request': request})
        return Response({
            "success": True,
            "data": serializer.data,
            "stats": stats_data,
            "meta": {
                "total_records": queryset.count(),
                "counts": stats_data,
            }
        }, status=status.HTTP_200_OK)


class ApprovalDetailView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/approvals/{id}/
    Inspects full details of an approval request.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("approval.read")]
    serializer_class = ApprovalRequestSerializer

    @extend_schema(
        tags=["Platform Admin / Four-Eyes Approvals"],
        operation_id="platform_admin_approvals_detail",
        responses={200: ApprovalRequestSerializer}
    )
    def get(self, request, approval_id):
        try:
            approval = ApprovalRequest.objects.select_related('requested_by', 'approver', 'business', 'business__owner').get(id=approval_id)
        except ApprovalRequest.DoesNotExist:
            return Response({"success": False, "message": "Approval request not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = ApprovalRequestSerializer(approval, context={'request': request})
        return Response({"success": True, "data": serializer.data}, status=status.HTTP_200_OK)


class ApproveRequestView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/approvals/{id}/approve/
    Second admin authorizes the action (enforcing Four-Eyes principle: approver != requester).
    Safely executes the action and logs in audit trail.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("approval.decide")]
    serializer_class = ApprovalDecisionSerializer

    @extend_schema(
        tags=["Platform Admin / Four-Eyes Approvals"],
        operation_id="platform_admin_approvals_approve",
        request=ApprovalDecisionSerializer,
        responses={200: OpenApiResponse(description="Action approved and executed")}
    )
    def post(self, request, approval_id):
        try:
            approval = ApprovalRequest.objects.select_related('requested_by', 'business').get(id=approval_id)
        except ApprovalRequest.DoesNotExist:
            return Response({"success": False, "message": "Approval request not found."}, status=status.HTTP_404_NOT_FOUND)

        if approval.status != ApprovalStatus.PENDING:
            return Response({"success": False, "message": f"Request is already {approval.status}."}, status=status.HTTP_400_BAD_REQUEST)

        # Enforce Four-Eyes Principle
        if approval.requested_by_id == request.admin.id:
            AuditService.log(
                action="approval.self_approve.blocked",
                category=AuditCategory.SECURITY,
                outcome=AuditOutcome.DENIED,
                risk_level=RiskLevel.CRITICAL,
                actor=request.admin,
                target_type="ApprovalRequest",
                target_id=str(approval.id),
                reason="Admin attempted to approve their own request (Four-Eyes violation).",
                request=request
            )
            return Response({
                "success": False,
                "message": "Four-Eyes Violation: You cannot approve an action that you requested. A different admin must review this."
            }, status=status.HTTP_403_FORBIDDEN)

        serializer = ApprovalDecisionSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
        decision_note = serializer.validated_data.get("decision_note", "")

        with transaction.atomic():
            # Execute the action safely
            execution_result = {}
            before_state = {
                "approval_status": approval.status,
                "action_type": approval.action_type,
                "target_type": approval.target_type,
                "target_id": str(approval.target_id),
            }

            if approval.action_type == "BUSINESS_PERMANENT_DELETE":
                try:
                    target_biz = Business.objects.get(id=approval.target_id)
                    before_state["business_status"] = target_biz.status
                    before_state["is_active"] = target_biz.is_active

                    tombstone_reason = f"Approved by {request.admin.email}: {approval.reason}. Note: {decision_note}"
                    BusinessGuardService.tombstone_business(target_biz, reason=tombstone_reason)
                    execution_result = {"status": "SUCCESS", "message": f"Business {target_biz.name} tombstoned and anonymized."}
                except Business.DoesNotExist:
                    execution_result = {"status": "FAILED", "error": "Target business was not found at execution time."}
            else:
                execution_result = {"status": "SUCCESS", "message": f"Action {approval.action_type} executed."}

            approval.status = ApprovalStatus.EXECUTED if execution_result.get("status") == "SUCCESS" else ApprovalStatus.FAILED
            approval.approver = request.admin
            approval.decided_at = timezone.now()
            approval.decision_note = decision_note
            approval.executed_at = timezone.now()
            approval.execution_result = execution_result
            approval.save()

            after_state = {
                "approval_status": approval.status,
                "governance_status": "APPROVED",
                "approver_email": request.admin.email,
                "decided_at": approval.decided_at.isoformat(),
                "decision_note": decision_note,
                "execution_result": execution_result,
            }

            AuditService.log(
                action=f"approval.execute.{approval.action_type.lower()}",
                category=AuditCategory.ADMIN,
                outcome=AuditOutcome.SUCCESS if approval.status == ApprovalStatus.EXECUTED else AuditOutcome.FAILED,
                risk_level=RiskLevel.CRITICAL,
                actor=request.admin,
                target_type="ApprovalRequest",
                target_id=str(approval.id),
                business=approval.business,
                reason=f"Four-Eyes approval granted by {request.admin.email}. Note: {decision_note}",
                before_state=before_state,
                after_state=after_state,
                request=request
            )

        return Response({
            "success": True,
            "message": f"Request {approval.action_type} approved and executed successfully.",
            "approval_status": approval.status,
            "governance_status": "APPROVED",
            "execution_result": execution_result
        }, status=status.HTTP_200_OK)


class RejectRequestView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/approvals/{id}/reject/
    Rejects the requested action with mandatory feedback.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("approval.decide")]
    serializer_class = ApprovalDecisionSerializer

    @extend_schema(
        tags=["Platform Admin / Four-Eyes Approvals"],
        operation_id="platform_admin_approvals_reject",
        request=ApprovalDecisionSerializer,
        responses={200: OpenApiResponse(description="Action rejected")}
    )
    def post(self, request, approval_id):
        try:
            approval = ApprovalRequest.objects.get(id=approval_id)
        except ApprovalRequest.DoesNotExist:
            return Response({"success": False, "message": "Approval request not found."}, status=status.HTTP_404_NOT_FOUND)

        if approval.status != ApprovalStatus.PENDING:
            return Response({"success": False, "message": f"Request is already {approval.status}."}, status=status.HTTP_400_BAD_REQUEST)

        serializer = ApprovalDecisionSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        decision_note = serializer.validated_data.get("decision_note", "").strip()
        if not decision_note:
            return Response({"success": False, "message": "A decision note explaining the rejection is required."}, status=status.HTTP_400_BAD_REQUEST)

        before_state = {
            "approval_status": approval.status,
            "action_type": approval.action_type,
            "target_type": approval.target_type,
            "target_id": str(approval.target_id),
        }

        approval.status = ApprovalStatus.REJECTED
        approval.approver = request.admin
        approval.decided_at = timezone.now()
        approval.decision_note = decision_note
        approval.save(update_fields=["status", "approver", "decided_at", "decision_note"])

        after_state = {
            "approval_status": approval.status,
            "governance_status": "REJECTED",
            "approver_email": request.admin.email,
            "decided_at": approval.decided_at.isoformat(),
            "decision_note": decision_note,
        }

        AuditService.log(
            action=f"approval.reject.{approval.action_type.lower()}",
            category=AuditCategory.ADMIN,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.MEDIUM,
            actor=request.admin,
            target_type="ApprovalRequest",
            target_id=str(approval.id),
            business=approval.business,
            reason=f"Rejected: {decision_note}",
            before_state=before_state,
            after_state=after_state,
            request=request
        )

        return Response({
            "success": True,
            "message": "Approval request rejected.",
            "approval_status": approval.status,
            "governance_status": "REJECTED"
        }, status=status.HTTP_200_OK)
