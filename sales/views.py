from django.core.paginator import Paginator
from django.http import FileResponse
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError
from drf_spectacular.utils import extend_schema, OpenApiResponse, OpenApiTypes

from core.permissions import IsBusinessMember
from core.renderers import PDFRenderer
from rest_framework.renderers import JSONRenderer
from .models import InvoiceSettings
from .serializers import (
    InvoiceItemSerializer,
    InvoiceSerializer,
    InvoiceSettingsSerializer,
    TaxSerializer,
)
from .services import InvoiceItemService, InvoiceService, TaxService


def _is_owner_or_manager(request):
    """Return True when the authenticated user owns the business or holds an active Owner/Manager role."""
    from tenants.models import Business, BusinessMember, MemberRole

    biz = Business.objects.filter(id=request.business_id).first()
    if biz and biz.owner == request.user:
        return True
    return BusinessMember.objects.filter(
        business_id=request.business_id,
        user=request.user,
        role__in=[MemberRole.OWNER, MemberRole.MANAGER],
        is_active=True,
    ).exists()


# =========================
# Invoice Settings API
# =========================

@extend_schema(tags=["Invoice Settings"])
class InvoiceSettingsAPIView(APIView):
    """
    API for managing invoice presentation settings scoped to request.business_id.
    - GET: Retrieve active invoice settings for the business (creates defaults if missing).
    - PUT / PATCH: Update invoice branding, display toggles, logo layout, and footer terms (Owner/Manager).
    """
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def _get_or_create_settings(self, business_id):
        from tenants.models import Business
        business = Business.objects.filter(id=business_id, is_active=True).first()
        if not business:
            return None
        settings_obj, _ = InvoiceSettings.objects.get_or_create(
            business=business,
            defaults={
                "show_logo": True,
                "logo_position": "LEFT",
                "logo_size": "MEDIUM",
                "show_business_name": True,
                "show_address": True,
                "show_phone": True,
                "show_email": True,
                "show_website": True,
                "show_gstin": True,
                "invoice_prefix": "INV",
                "footer_message": "Thank you for doing business with us.",
            },
        )
        return settings_obj

    def _check_manage_permission(self, request):
        return _is_owner_or_manager(request)

    @extend_schema(
        responses={
            200: InvoiceSettingsSerializer,
            404: OpenApiResponse(description="Business not found."),
        },
    )
    def get(self, request):
        settings_obj = self._get_or_create_settings(request.business_id)
        if not settings_obj:
            return Response(
                {"success": False, "message": "Business not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = InvoiceSettingsSerializer(settings_obj, context={"request": request})
        return Response(
            {
                "success": True,
                "message": "Invoice settings retrieved successfully",
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        request=InvoiceSettingsSerializer,
        responses={
            200: InvoiceSettingsSerializer,
            400: OpenApiResponse(description="Validation error."),
            403: OpenApiResponse(description="Permission denied."),
            404: OpenApiResponse(description="Business not found."),
        },
    )
    def put(self, request):
        return self._update(request, partial=False)

    @extend_schema(
        request=InvoiceSettingsSerializer,
        responses={
            200: InvoiceSettingsSerializer,
            400: OpenApiResponse(description="Validation error."),
            403: OpenApiResponse(description="Permission denied."),
            404: OpenApiResponse(description="Business not found."),
        },
    )
    def patch(self, request):
        return self._update(request, partial=True)

    def _update(self, request, partial):
        if not self._check_manage_permission(request):
            return Response(
                {"success": False, "message": "Only business owners and managers can update invoice settings."},
                status=status.HTTP_403_FORBIDDEN,
            )
        settings_obj = self._get_or_create_settings(request.business_id)
        if not settings_obj:
            return Response(
                {"success": False, "message": "Business not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = InvoiceSettingsSerializer(
            settings_obj,
            data=request.data,
            partial=partial,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({
            "success": True,
            "message": "Invoice settings updated successfully",
            "data": serializer.data,
        })


# =========================
# Tax Master APIs
# =========================

class TaxListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    @extend_schema(
        tags=["Taxes"],
        operation_id="taxes_list",
        responses={200: TaxSerializer(many=True)},
    )
    def get(self, request):
        search = request.query_params.get("search")

        try:
            page = int(request.query_params.get("page", 1))
            page_size = int(request.query_params.get("page_size", 10))
            if page < 1 or page_size < 1:
                raise ValueError
        except ValueError:
            raise ValidationError({"message": "page and page_size must be positive integers."})

        taxes = TaxService.get_all_taxes(
            business_id=request.business_id,
            search=search,
        )

        paginator = Paginator(taxes, page_size)
        page_obj = paginator.get_page(page)

        serializer = TaxSerializer(page_obj.object_list, many=True, context={"request": request})
        return Response({
            "count": paginator.count,
            "total_pages": paginator.num_pages,
            "current_page": page_obj.number,
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
            "previous_page": page_obj.previous_page_number() if page_obj.has_previous() else None,
            "results": serializer.data,
        })

    @extend_schema(
        tags=["Taxes"],
        operation_id="taxes_create",
        request=TaxSerializer,
        responses={
            201: TaxSerializer,
            400: OpenApiResponse(description="Validation error."),
            403: OpenApiResponse(description="Permission denied."),
        },
    )
    def post(self, request):
        if not _is_owner_or_manager(request):
            return Response(
                {"success": False, "message": "Only business owners and managers can manage taxes."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = TaxSerializer(data=request.data, context={"request": request})
        if serializer.is_valid():
            tax = TaxService.create_tax(
                serializer.validated_data,
                business_id=request.business_id,
                user=request.user,
            )
            return Response(
                TaxSerializer(tax, context={"request": request}).data,
                status=status.HTTP_201_CREATED,
            )

        return Response(
            {
                "success": False,
                "message": "Validation failed",
                "errors": serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )


class TaxDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    @extend_schema(
        tags=["Taxes"],
        operation_id="taxes_retrieve",
        responses={
            200: TaxSerializer,
            404: OpenApiResponse(description="Tax not found."),
        },
    )
    def get(self, request, pk):
        tax = TaxService.get_tax(pk, business_id=request.business_id)
        if not tax:
            return Response(
                {"success": False, "message": "Tax not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(TaxSerializer(tax, context={"request": request}).data)

    @extend_schema(
        tags=["Taxes"],
        operation_id="taxes_update",
        request=TaxSerializer,
        responses={
            200: TaxSerializer,
            400: OpenApiResponse(description="Validation error."),
            403: OpenApiResponse(description="Permission denied."),
            404: OpenApiResponse(description="Tax not found."),
        },
    )
    def put(self, request, pk):
        return self._update(request, pk, partial=False)

    @extend_schema(
        tags=["Taxes"],
        operation_id="taxes_partial_update",
        request=TaxSerializer,
        responses={
            200: TaxSerializer,
            400: OpenApiResponse(description="Validation error."),
            403: OpenApiResponse(description="Permission denied."),
            404: OpenApiResponse(description="Tax not found."),
        },
    )
    def patch(self, request, pk):
        return self._update(request, pk, partial=True)

    def _update(self, request, pk, partial):
        if not _is_owner_or_manager(request):
            return Response(
                {"success": False, "message": "Only business owners and managers can manage taxes."},
                status=status.HTTP_403_FORBIDDEN,
            )

        tax = TaxService.get_tax(pk, business_id=request.business_id)
        if not tax:
            return Response(
                {"success": False, "message": "Tax not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = TaxSerializer(
            tax,
            data=request.data,
            partial=partial,
            context={"request": request},
        )
        if serializer.is_valid():
            tax = TaxService.update_tax(tax, serializer.validated_data, user=request.user)
            return Response(TaxSerializer(tax, context={"request": request}).data)

        return Response(
            {
                "success": False,
                "message": "Validation failed",
                "errors": serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    @extend_schema(
        tags=["Taxes"],
        operation_id="taxes_destroy",
        responses={
            200: OpenApiResponse(description="Tax deleted successfully."),
            403: OpenApiResponse(description="Permission denied."),
            404: OpenApiResponse(description="Tax not found."),
        },
    )
    def delete(self, request, pk):
        if not _is_owner_or_manager(request):
            return Response(
                {"success": False, "message": "Only business owners and managers can manage taxes."},
                status=status.HTTP_403_FORBIDDEN,
            )

        tax = TaxService.get_tax(pk, business_id=request.business_id)
        if not tax:
            return Response(
                {"success": False, "message": "Tax not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        TaxService.delete_tax(tax, user=request.user)
        return Response(
            {"success": True, "message": "Tax deleted successfully."},
            status=status.HTTP_200_OK,
        )


# =========================
# Invoice APIs
# =========================

class InvoiceListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    @extend_schema(
        tags=["Invoices"],
        operation_id="invoices_list",
        responses={200: InvoiceSerializer(many=True)},
    )
    def get(self, request):
        search = request.query_params.get("search")
        location_id = request.query_params.get("location_id")

        try:
            page = int(request.query_params.get("page", 1))
            page_size = int(request.query_params.get("page_size", 10))
            if page < 1 or page_size < 1:
                raise ValueError
        except ValueError:
            raise ValidationError({"message": "page and page_size must be positive integers."})

        invoices = InvoiceService.get_all_invoices(
            business_id=request.business_id,
            search=search,
            location_id=location_id,
        )

        paginator = Paginator(invoices, page_size)
        page_obj = paginator.get_page(page)

        serializer = InvoiceSerializer(
            page_obj.object_list, many=True, context={"request": request}
        )

        return Response({
            "count": paginator.count,
            "total_pages": paginator.num_pages,
            "current_page": page_obj.number,
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
            "previous_page": page_obj.previous_page_number() if page_obj.has_previous() else None,
            "results": serializer.data,
        })

    @extend_schema(
        tags=["Invoices"],
        operation_id="invoices_create",
        request={"application/json": InvoiceSerializer},
        responses={201: InvoiceSerializer},
    )
    def post(self, request):
        serializer = InvoiceSerializer(data=request.data, context={"request": request})
        if serializer.is_valid():
            try:
                invoice = InvoiceService.create_invoice(
                    serializer.validated_data,
                    business_id=request.business_id,
                    user=request.user,
                )
                return Response(
                    InvoiceSerializer(invoice, context={"request": request}).data,
                    status=status.HTTP_201_CREATED,
                )
            except (ValueError, DjangoValidationError) as e:
                msg = e.messages[0] if hasattr(e, "messages") and e.messages else str(e)
                if isinstance(msg, list) and len(msg) > 0:
                    msg = msg[0]
                elif isinstance(msg, str) and msg.startswith("['") and msg.endswith("']"):
                    msg = msg[2:-2]
                return Response(
                    {
                        "success": False,
                        "message": str(msg),
                        "error": str(msg),
                        "detail": str(msg),
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
        return Response(
            {
                "success": False,
                "message": "Validation failed",
                "errors": serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )


class InvoiceDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    @extend_schema(
        tags=["Invoices"],
        operation_id="invoices_retrieve",
        responses={
            200: InvoiceSerializer,
            404: OpenApiResponse(description="Invoice not found."),
        },
    )
    def get(self, request, pk):
        invoice = InvoiceService.get_invoice(pk, business_id=request.business_id)
        if not invoice:
            return Response({"success": False, "message": "Invoice not found."}, status=status.HTTP_404_NOT_FOUND)
        serializer = InvoiceSerializer(invoice, context={"request": request})
        return Response(serializer.data)

    @extend_schema(
        tags=["Invoices"],
        operation_id="invoices_update",
        request={"application/json": InvoiceSerializer},
        responses={
            200: InvoiceSerializer,
            400: OpenApiResponse(description="Validation error."),
            404: OpenApiResponse(description="Invoice not found."),
        },
    )
    def put(self, request, pk):
        invoice = InvoiceService.get_invoice(pk, business_id=request.business_id)
        if not invoice:
            return Response({"success": False, "message": "Invoice not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = InvoiceSerializer(invoice, data=request.data, context={"request": request})
        if serializer.is_valid():
            try:
                invoice = InvoiceService.update_invoice(invoice, serializer.validated_data, user=request.user)
                return Response(InvoiceSerializer(invoice, context={"request": request}).data)
            except (ValueError, DjangoValidationError) as e:
                msg = e.messages[0] if hasattr(e, "messages") and e.messages else str(e)
                if isinstance(msg, list) and len(msg) > 0:
                    msg = msg[0]
                elif isinstance(msg, str) and msg.startswith("['") and msg.endswith("']"):
                    msg = msg[2:-2]
                return Response(
                    {
                        "success": False,
                        "message": str(msg),
                        "error": str(msg),
                        "detail": str(msg),
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
        return Response(
            {
                "success": False,
                "message": "Validation failed",
                "errors": serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    @extend_schema(
        tags=["Invoices"],
        operation_id="invoices_partial_update",
        request={"application/json": InvoiceSerializer},
        responses={
            200: InvoiceSerializer,
            400: OpenApiResponse(description="Validation error."),
            404: OpenApiResponse(description="Invoice not found."),
        },
    )
    def patch(self, request, pk):
        invoice = InvoiceService.get_invoice(pk, business_id=request.business_id)
        if not invoice:
            return Response({"success": False, "message": "Invoice not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = InvoiceSerializer(invoice, data=request.data, partial=True, context={"request": request})
        if serializer.is_valid():
            try:
                invoice = InvoiceService.update_invoice(invoice, serializer.validated_data, user=request.user)
                return Response(InvoiceSerializer(invoice, context={"request": request}).data)
            except (ValueError, DjangoValidationError) as e:
                msg = e.messages[0] if hasattr(e, "messages") and e.messages else str(e)
                if isinstance(msg, list) and len(msg) > 0:
                    msg = msg[0]
                elif isinstance(msg, str) and msg.startswith("['") and msg.endswith("']"):
                    msg = msg[2:-2]
                return Response(
                    {
                        "success": False,
                        "message": str(msg),
                        "error": str(msg),
                        "detail": str(msg),
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
        return Response(
            {
                "success": False,
                "message": "Validation failed",
                "errors": serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    @extend_schema(
        tags=["Invoices"],
        operation_id="invoices_destroy",
        responses={
            200: OpenApiResponse(description="Empty invoice deleted successfully."),
            403: OpenApiResponse(description="Invoices with line items cannot be deleted."),
            404: OpenApiResponse(description="Invoice not found."),
        },
    )
    def delete(self, request, pk):
        invoice = InvoiceService.get_invoice(pk, business_id=request.business_id)
        if not invoice:
            return Response(
                {"success": False, "message": "Invoice not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        active_items_count = invoice.items.filter(is_active=True).count()
        if active_items_count > 0:
            return Response(
                {
                    "success": False,
                    "message": "Invoices cannot be deleted once created to preserve financial audit trail.",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        InvoiceService.delete_invoice(invoice, user=request.user)
        return Response(
            {
                "success": True,
                "message": "Empty invoice removed successfully.",
            },
            status=status.HTTP_200_OK,
        )


# =========================
# Invoice PDF APIs
# =========================
class InvoicePDFAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]
    renderer_classes = [PDFRenderer, JSONRenderer]

    @extend_schema(
        tags=["Invoices"],
        operation_id="invoices_pdf",
        responses={(200, "application/pdf"): OpenApiTypes.BINARY},
    )
    def get(self, request, pk):
        invoice = InvoiceService.get_invoice(pk, business_id=request.business_id)
        if not invoice:
            return Response({"message": "Invoice not found."}, status=status.HTTP_404_NOT_FOUND)

        pdf = InvoiceService.generate_invoice_pdf(invoice)
        return FileResponse(
            pdf,
            as_attachment=True,
            filename=f"Invoice_{invoice.invoice_number}.pdf",
        )


# =========================
# Invoice Item APIs
# =========================

class InvoiceItemListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    @extend_schema(
        tags=["Invoice Items"],
        operation_id="invoice_items_list",
        responses={200: InvoiceItemSerializer(many=True)},
    )
    def get(self, request):
        invoice_id = request.query_params.get("invoice_id")

        try:
            page = int(request.query_params.get("page", 1))
            page_size = int(request.query_params.get("page_size", 10))
            if page < 1 or page_size < 1:
                raise ValueError
        except ValueError:
            raise ValidationError({"message": "page and page_size must be positive integers."})

        items = InvoiceItemService.get_all_invoice_items(
            business_id=request.business_id,
            invoice_id=invoice_id,
        )

        paginator = Paginator(items, page_size)
        page_obj = paginator.get_page(page)

        serializer = InvoiceItemSerializer(
            page_obj.object_list, many=True, context={"request": request}
        )

        return Response({
            "count": paginator.count,
            "total_pages": paginator.num_pages,
            "current_page": page_obj.number,
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
            "previous_page": page_obj.previous_page_number() if page_obj.has_previous() else None,
            "results": serializer.data,
        })

    @extend_schema(
        tags=["Invoice Items"],
        operation_id="invoice_items_create",
        request=InvoiceItemSerializer,
        responses={201: InvoiceItemSerializer},
    )
    def post(self, request):
        serializer = InvoiceItemSerializer(data=request.data, context={"request": request})
        if serializer.is_valid():
            try:
                item = InvoiceItemService.create_invoice_item(
                    serializer.validated_data,
                    business_id=request.business_id,
                    user=request.user,
                )
                return Response(
                    InvoiceItemSerializer(item, context={"request": request}).data,
                    status=status.HTTP_201_CREATED,
                )
            except (ValueError, DjangoValidationError) as e:
                msg = e.messages[0] if hasattr(e, "messages") and e.messages else str(e)
                if isinstance(msg, list) and len(msg) > 0:
                    msg = msg[0]
                elif isinstance(msg, str) and msg.startswith("['") and msg.endswith("']"):
                    msg = msg[2:-2]
                return Response(
                    {
                        "success": False,
                        "message": str(msg),
                        "error": str(msg),
                        "detail": str(msg),
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        return Response(
            {
                "success": False,
                "message": "Validation failed",
                "errors": serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )


class InvoiceItemDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    @extend_schema(
        tags=["Invoice Items"],
        operation_id="invoice_items_retrieve",
        responses={
            200: InvoiceItemSerializer,
            404: OpenApiResponse(description="Invoice item not found."),
        },
    )
    def get(self, request, pk):
        item = InvoiceItemService.get_invoice_item(pk, business_id=request.business_id)
        if not item:
            return Response({"message": "Invoice item not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = InvoiceItemSerializer(item, context={"request": request})
        return Response(serializer.data)

    @extend_schema(
        tags=["Invoice Items"],
        operation_id="invoice_items_destroy",
        responses={
            204: None,
            400: OpenApiResponse(description="Validation error."),
            404: OpenApiResponse(description="Invoice item not found."),
        },
    )
    def delete(self, request, pk):
        item = InvoiceItemService.get_invoice_item(pk, business_id=request.business_id)
        if not item:
            return Response({"message": "Invoice item not found."}, status=status.HTTP_404_NOT_FOUND)

        try:
            InvoiceItemService.delete_invoice_item(item, user=request.user)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except (ValueError, DjangoValidationError) as e:
            msg = e.messages[0] if hasattr(e, "messages") else str(e)
            return Response({"error": msg}, status=status.HTTP_400_BAD_REQUEST)