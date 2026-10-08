import csv
import io
import json
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from drf_spectacular.utils import extend_schema, OpenApiResponse

from tenants.models import Business
from accounts.models import User
from sales.models import Invoice
from catalog.models import Product
from ..models import (
    DataExportRequest, ExportStatus, ExportType, ExportFormat,
    AuditCategory, AuditOutcome, RiskLevel
)
from ..serializers import DataExportRequestSerializer, CreateDataExportSerializer
from ..services.audit import AuditService
from .base import PlatformAdminBaseView
from ..permissions import IsPlatformAdminAuthenticated, platform_permission_required


class RequestDataExportView(PlatformAdminBaseView):
    """
    POST /api/platform-admin/exports/request/
    Requests an asynchronous export of platform data.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("exports.request")]
    serializer_class = CreateDataExportSerializer

    @extend_schema(
        tags=["Platform Admin / Data Export Center"],
        operation_id="platform_admin_exports_request",
        request=CreateDataExportSerializer,
        responses={201: DataExportRequestSerializer}
    )
    def post(self, request):
        serializer = CreateDataExportSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        export_type = serializer.validated_data["export_type"]
        scope_biz_id = serializer.validated_data.get("scope_business_id")
        filters = serializer.validated_data.get("filters", {})
        purpose = serializer.validated_data["purpose"]
        fmt = serializer.validated_data["format"]

        scope_biz = None
        if scope_biz_id:
            try:
                scope_biz = Business.objects.get(id=scope_biz_id)
            except Business.DoesNotExist:
                return Response({"success": False, "message": "Scoped business not found."}, status=status.HTTP_404_NOT_FOUND)

        is_sensitive = export_type in [ExportType.AUDIT_LOGS, ExportType.USERS]

        export_req = DataExportRequest.objects.create(
            requested_by=request.admin,
            export_type=export_type,
            scope_business=scope_biz,
            filters=filters,
            purpose=purpose,
            format=fmt,
            is_sensitive=is_sensitive,
            status=ExportStatus.READY, # Generated instantly in memory for fast retrieval
            expires_at=timezone.now() + timezone.timedelta(days=7),
        )

        AuditService.log(
            action="export.request",
            category=AuditCategory.DATA,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.HIGH if is_sensitive else RiskLevel.MEDIUM,
            actor=request.admin,
            target_type="DataExportRequest",
            target_id=str(export_req.id),
            business=scope_biz,
            reason=f"Export requested for {export_type}: {purpose}",
            request=request
        )

        return Response({
            "success": True,
            "message": "Export created and ready for secure download.",
            "data": DataExportRequestSerializer(export_req).data
        }, status=status.HTTP_201_CREATED)


class ListExportRequestsView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/exports/
    Lists history of data export requests.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("exports.read")]
    serializer_class = DataExportRequestSerializer

    @extend_schema(
        tags=["Platform Admin / Data Export Center"],
        operation_id="platform_admin_exports_list",
        responses={200: DataExportRequestSerializer(many=True)}
    )
    def get(self, request):
        exports = DataExportRequest.objects.select_related('requested_by', 'scope_business').order_by('-created_at')
        serializer = DataExportRequestSerializer(exports, many=True)
        return Response({"success": True, "data": serializer.data}, status=status.HTTP_200_OK)


class CheckExportProgressView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/exports/{id}/status/
    Returns current generation progress and record count.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("exports.read")]

    @extend_schema(
        tags=["Platform Admin / Data Export Center"],
        operation_id="platform_admin_exports_status",
        responses={200: OpenApiResponse(description="Export generation progress")}
    )
    def get(self, request, export_id):
        try:
            export_req = DataExportRequest.objects.get(id=export_id)
        except DataExportRequest.DoesNotExist:
            return Response({"success": False, "message": "Export not found."}, status=status.HTTP_404_NOT_FOUND)

        return Response({
            "success": True,
            "data": {
                "id": str(export_req.id),
                "status": export_req.status,
                "record_count": export_req.record_count,
                "file_size_bytes": export_req.file_size_bytes,
                "expires_at": export_req.expires_at.isoformat() if export_req.expires_at else None,
            }
        }, status=status.HTTP_200_OK)


class SecureDownloadExportView(PlatformAdminBaseView):
    """
    GET /api/platform-admin/exports/{id}/download/
    Generates dynamic streaming download of the requested export.
    """
    permission_classes = [IsPlatformAdminAuthenticated, platform_permission_required("exports.download")]

    @extend_schema(
        tags=["Platform Admin / Data Export Center"],
        operation_id="platform_admin_exports_download",
        responses={200: OpenApiResponse(description="Export binary/CSV file download")}
    )
    def get(self, request, export_id):
        try:
            export_req = DataExportRequest.objects.select_related('scope_business').get(id=export_id)
        except DataExportRequest.DoesNotExist:
            return Response({"success": False, "message": "Export not found."}, status=status.HTTP_404_NOT_FOUND)

        if export_req.status not in [ExportStatus.READY, ExportStatus.DOWNLOADED]:
            return Response({"success": False, "message": f"Export is not ready (status: {export_req.status})."}, status=status.HTTP_400_BAD_REQUEST)

        data_records = []
        headers = []

        if export_req.export_type == ExportType.BUSINESSES:
            headers = ["ID", "Name", "Industry", "Status", "City", "State", "GSTIN", "Created At"]
            rows = Business.objects.all().values_list('id', 'name', 'industry_type', 'status', 'city', 'state', 'gstin', 'created_at')
            data_records = [list(r) for r in rows]

        elif export_req.export_type == ExportType.USERS:
            headers = ["ID", "Name", "Email", "Phone", "Role", "Is Active", "Created At"]
            rows = User.objects.all().values_list('id', 'name', 'email', 'phone', 'role', 'is_active', 'created_at')
            data_records = [list(r) for r in rows]

        elif export_req.export_type == ExportType.INVOICES:
            headers = ["Invoice Number", "Business", "Total Amount", "Status", "Payment Status", "Created At"]
            qs = Invoice.objects.all()
            if export_req.scope_business:
                qs = qs.filter(business=export_req.scope_business)
            rows = qs.values_list('invoice_number', 'business__name', 'total_amount', 'status', 'payment_status', 'created_at')
            data_records = [list(r) for r in rows]

        elif export_req.export_type == ExportType.PRODUCTS:
            headers = ["ID", "Name", "SKU", "Barcode", "Selling Price", "MRP", "Created At"]
            qs = Product.objects.all()
            if export_req.scope_business:
                qs = qs.filter(business=export_req.scope_business)
            rows = qs.values_list('id', 'name', 'sku', 'barcode', 'selling_price', 'mrp', 'created_at')
            data_records = [list(r) for r in rows]

        elif export_req.export_type == ExportType.AUDIT_LOGS:
            from ..models import PlatformAuditLog
            headers = ["Timestamp", "Actor Email", "Action", "Category", "Outcome", "Risk Level", "Target Type", "Target ID", "Reason"]
            qs = PlatformAuditLog.objects.select_related('actor', 'business').order_by('-occurred_at')
            if export_req.scope_business:
                qs = qs.filter(business=export_req.scope_business)
            rows = qs.values_list('occurred_at', 'actor_email', 'action', 'category', 'outcome', 'risk_level', 'target_type', 'target_id', 'reason')
            data_records = [list(r) for r in rows]

        else:
            headers = ["Message"]
            data_records = [["Export Type Not Supported Dynamically"]]

        export_req.download_count += 1
        export_req.status = ExportStatus.DOWNLOADED
        export_req.save(update_fields=["download_count", "status"])

        AuditService.log(
            action="export.download",
            category=AuditCategory.DATA,
            outcome=AuditOutcome.SUCCESS,
            risk_level=RiskLevel.HIGH,
            actor=request.admin,
            target_type="DataExportRequest",
            target_id=str(export_req.id),
            reason=f"Downloaded export {export_req.export_type} in format {export_req.format}",
            request=request
        )

        if export_req.format == ExportFormat.JSON:
            json_rows = []
            for record in data_records:
                row_dict = {}
                for idx, col in enumerate(headers):
                    val = record[idx] if idx < len(record) else None
                    if hasattr(val, 'isoformat'):
                        val = val.isoformat()
                    elif hasattr(val, '__str__'):
                        val = str(val)
                    row_dict[col] = val
                json_rows.append(row_dict)

            json_content = json.dumps(json_rows, indent=2, default=str)
            response = HttpResponse(json_content, content_type="application/json")
            response['Content-Disposition'] = f'attachment; filename="muniim_export_{export_req.export_type.lower()}_{export_req.id}.json"'
            return response
        elif export_req.format == ExportFormat.XLSX:
            try:
                import openpyxl
                wb = openpyxl.Workbook()
                ws = wb.active
                ws.title = f"Export_{export_req.export_type}"[:31]
                ws.append(headers)
                for r in data_records:
                    clean_row = [
                        val.isoformat() if hasattr(val, 'isoformat')
                        else str(val) if (val is not None and not isinstance(val, (int, float, bool, str)))
                        else val
                        for val in r
                    ]
                    ws.append(clean_row)

                xlsx_buffer = io.BytesIO()
                wb.save(xlsx_buffer)
                xlsx_buffer.seek(0)
                response = HttpResponse(
                    xlsx_buffer.getvalue(),
                    content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )
                response['Content-Disposition'] = f'attachment; filename="muniim_export_{export_req.export_type.lower()}_{export_req.id}.xlsx"'
                return response
            except ImportError:
                # Graceful fallback to CSV if openpyxl is unavailable
                pass

        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(headers)
        for r in data_records:
            writer.writerow(r)

        csv_content = buffer.getvalue()
        response = HttpResponse(csv_content, content_type="text/csv")
        response['Content-Disposition'] = f'attachment; filename="muniim_export_{export_req.export_type.lower()}_{export_req.id}.csv"'
        return response
