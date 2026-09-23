from django.core.paginator import Paginator
from django.http import FileResponse
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError
from drf_spectacular.utils import extend_schema, OpenApiResponse, OpenApiTypes

from core.permissions import IsBusinessMember
from core.renderers import PDFRenderer
from rest_framework.renderers import JSONRenderer
from .serializers import InvoiceSerializer, InvoiceItemSerializer
from .services import InvoiceService, InvoiceItemService


# =========================
# Invoice APIs
# =========================

class InvoiceListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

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
        request=InvoiceSerializer,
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
                msg = e.messages[0] if hasattr(e, "messages") else str(e)
                return Response({"error": msg}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class InvoiceDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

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
            return Response({"message": "Invoice not found."}, status=status.HTTP_404_NOT_FOUND)
        serializer = InvoiceSerializer(invoice, context={"request": request})
        return Response(serializer.data)

    @extend_schema(
        tags=["Invoices"],
        operation_id="invoices_update",
        request=InvoiceSerializer,
        responses={
            200: InvoiceSerializer,
            400: OpenApiResponse(description="Validation error."),
            404: OpenApiResponse(description="Invoice not found."),
        },
    )
    def put(self, request, pk):
        invoice = InvoiceService.get_invoice(pk, business_id=request.business_id)
        if not invoice:
            return Response({"message": "Invoice not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = InvoiceSerializer(invoice, data=request.data, context={"request": request})
        if serializer.is_valid():
            try:
                invoice = InvoiceService.update_invoice(invoice, serializer.validated_data, user=request.user)
                return Response(InvoiceSerializer(invoice, context={"request": request}).data)
            except (ValueError, DjangoValidationError) as e:
                msg = e.messages[0] if hasattr(e, "messages") else str(e)
                return Response({"error": msg}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(
        tags=["Invoices"],
        operation_id="invoices_partial_update",
        request=InvoiceSerializer,
        responses={
            200: InvoiceSerializer,
            400: OpenApiResponse(description="Validation error."),
            404: OpenApiResponse(description="Invoice not found."),
        },
    )
    def patch(self, request, pk):
        invoice = InvoiceService.get_invoice(pk, business_id=request.business_id)
        if not invoice:
            return Response({"message": "Invoice not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = InvoiceSerializer(invoice, data=request.data, partial=True, context={"request": request})
        if serializer.is_valid():
            try:
                invoice = InvoiceService.update_invoice(invoice, serializer.validated_data, user=request.user)
                return Response(InvoiceSerializer(invoice, context={"request": request}).data)
            except (ValueError, DjangoValidationError) as e:
                msg = e.messages[0] if hasattr(e, "messages") else str(e)
                return Response({"error": msg}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(
        tags=["Invoices"],
        operation_id="invoices_destroy",
        responses={
            204: None,
            400: OpenApiResponse(description="Validation error."),
            404: OpenApiResponse(description="Invoice not found."),
        },
    )
    def delete(self, request, pk):
        invoice = InvoiceService.get_invoice(pk, business_id=request.business_id)
        if not invoice:
            return Response({"message": "Invoice not found."}, status=status.HTTP_404_NOT_FOUND)

        try:
            InvoiceService.delete_invoice(invoice, user=request.user)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except (ValueError, DjangoValidationError) as e:
            msg = e.messages[0] if hasattr(e, "messages") else str(e)
            return Response({"error": msg}, status=status.HTTP_400_BAD_REQUEST)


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
                msg = e.messages[0] if hasattr(e, "messages") else str(e)
                return Response({"error": msg}, status=status.HTTP_400_BAD_REQUEST)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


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