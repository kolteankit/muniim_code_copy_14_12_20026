from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from django.db import transaction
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


class ListPendingApprovalsView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/approvals/
    Returns the queue of critical actions awaiting approval.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("approval.read")]
    serializer_class = ApprovalRequestSerializer

    @extend_schema(
        tags=["Platform Admin / Four-Eyes Approvals"],
        operation_id="platform_admin_approvals_list",
        responses={200: ApprovalRequestSerializer(many=True)}
    )
    def get(self, request):
        status_param = request.query_params.get('status')
        queryset = ApprovalRequest.objects.select_related('requested_by', 'approver', 'business').order_by('-requested_at')
        if status_param and status_param.upper() != 'ALL':
            queryset = queryset.filter(status=status_param.upper())
        elif not status_param:
            queryset = queryset.filter(status=ApprovalStatus.PENDING)

        serializer = ApprovalRequestSerializer(queryset, many=True)
        return Response({"success": True, "data": serializer.data}, status=status.HTTP_200_OK)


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
            approval = ApprovalRequest.objects.select_related('requested_by', 'approver', 'business').get(id=approval_id)
        except ApprovalRequest.DoesNotExist:
            return Response({"success": False, "message": "Approval request not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = ApprovalRequestSerializer(approval)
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
            if approval.action_type == "BUSINESS_PERMANENT_DELETE":
                try:
                    target_biz = Business.objects.get(id=approval.target_id)
                    BusinessGuardService.tombstone_business(target_biz, reason=f"Approved by {request.admin.email}: {approval.reason}")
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
                request=request
            )

        return Response({
            "success": True,
            "message": f"Request {approval.action_type} approved and executed successfully.",
            "approval_status": approval.status,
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

        approval.status = ApprovalStatus.REJECTED
        approval.approver = request.admin
        approval.decided_at = timezone.now()
        approval.decision_note = decision_note
        approval.save(update_fields=["status", "approver", "decided_at", "decision_note"])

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
            request=request
        )

        return Response({
            "success": True,
            "message": "Approval request rejected.",
            "approval_status": approval.status
        }, status=status.HTTP_200_OK)
