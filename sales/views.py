from django.core.paginator import Paginator

from django.http import FileResponse
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import ValidationError

from .serializers import (
    InvoiceSerializer,
    InvoiceItemSerializer
)

from .services import (
    InvoiceService,
    InvoiceItemService
)


# =========================
# Invoice APIs
# =========================

class InvoiceListCreateAPIView(APIView):

    def get(self, request):

        search = request.query_params.get("search")

        try:
            page = int(request.query_params.get("page", 1))
            page_size = int(request.query_params.get("page_size", 10))

            if page < 1 or page_size < 1:
                raise ValueError

        except ValueError:
            raise ValidationError({
                "message": "page and page_size must be positive integers."
            })

        invoices = InvoiceService.get_all_invoices(request.user, search)

        paginator = Paginator(invoices, page_size)
        page_obj = paginator.get_page(page)

        serializer = InvoiceSerializer(
            page_obj.object_list,
            many=True,
            context={"request": request}
        )

        return Response({
            "count": paginator.count,
            "total_pages": paginator.num_pages,
            "current_page": page_obj.number,
            "next_page": page_obj.next_page_number()
            if page_obj.has_next() else None,
            "previous_page": page_obj.previous_page_number()
            if page_obj.has_previous() else None,
            "results": serializer.data
        })

    @extend_schema(
        request=InvoiceSerializer,
        responses=InvoiceSerializer
    )
    def post(self, request):

        serializer = InvoiceSerializer(
            data=request.data,
            context={"request": request}
        )

        if serializer.is_valid():

            invoice = InvoiceService.create_invoice(
                serializer.validated_data,
                request.user
            )

            return Response(
                InvoiceSerializer(invoice, context={"request": request}).data,
                status=status.HTTP_201_CREATED
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )


class InvoiceDetailAPIView(APIView):

    def get(self, request, pk):

        invoice = InvoiceService.get_invoice(pk, request.user)

        if not invoice:
            return Response(
                {"message": "Invoice not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = InvoiceSerializer(invoice, context={"request": request})

        return Response(serializer.data)

    @extend_schema(
        request=InvoiceSerializer,
        responses=InvoiceSerializer
    )
    def put(self, request, pk):

        invoice = InvoiceService.get_invoice(pk, request.user)

        if not invoice:
            return Response(
                {"message": "Invoice not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = InvoiceSerializer(
            invoice,
            data=request.data,
            context={"request": request}
        )

        if serializer.is_valid():

            invoice = InvoiceService.update_invoice(
                invoice,
                serializer.validated_data
            )

            return Response(
                InvoiceSerializer(invoice, context={"request": request}).data
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    @extend_schema(
        request=InvoiceSerializer,
        responses=InvoiceSerializer
    )
    def patch(self, request, pk):

        invoice = InvoiceService.get_invoice(pk, request.user)

        if not invoice:
            return Response(
                {"message": "Invoice not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = InvoiceSerializer(
            invoice,
            data=request.data,
            partial=True,
            context={"request": request}
        )

        if serializer.is_valid():

            invoice = InvoiceService.update_invoice(
                invoice,
                serializer.validated_data
            )

            return Response(
                InvoiceSerializer(invoice, context={"request": request}).data
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    def delete(self, request, pk):

        invoice = InvoiceService.get_invoice(pk, request.user)

        if not invoice:
            return Response(
                {"message": "Invoice not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        InvoiceService.delete_invoice(invoice)

        return Response(
            status=status.HTTP_204_NO_CONTENT
        )

# =========================
# Invoice PDF APIs
# =========================
class InvoicePDFAPIView(APIView):

    def get(self, request, pk):

        invoice = InvoiceService.get_invoice(pk, request.user)

        if not invoice:
            return Response(
                {"message": "Invoice not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        pdf = InvoiceService.generate_invoice_pdf(invoice)

        return FileResponse(
            pdf,
            as_attachment=True,
            filename=f"Invoice_{invoice.invoice_number}.pdf"
        )


# =========================
# Invoice Item APIs
# =========================

class InvoiceItemListCreateAPIView(APIView):

    def get(self, request):

        invoice_id = request.query_params.get("invoice_id")

        try:
            page = int(request.query_params.get("page", 1))
            page_size = int(request.query_params.get("page_size", 10))

            if page < 1 or page_size < 1:
                raise ValueError

        except ValueError:
            raise ValidationError({
                "message": "page and page_size must be positive integers."
            })

        items = InvoiceItemService.get_all_invoice_items(
            request.user,
            invoice_id
        )

        paginator = Paginator(items, page_size)
        page_obj = paginator.get_page(page)

        serializer = InvoiceItemSerializer(
            page_obj.object_list,
            many=True,
            context={"request": request}
        )

        return Response({
            "count": paginator.count,
            "total_pages": paginator.num_pages,
            "current_page": page_obj.number,
            "next_page": page_obj.next_page_number()
            if page_obj.has_next() else None,
            "previous_page": page_obj.previous_page_number()
            if page_obj.has_previous() else None,
            "results": serializer.data
        })

    @extend_schema(
        request=InvoiceItemSerializer,
        responses=InvoiceItemSerializer
    )
    def post(self, request):

        serializer = InvoiceItemSerializer(
            data=request.data,
            context={"request": request}
        )

        if serializer.is_valid():

            try:
                item = InvoiceItemService.create_invoice_item(
                    serializer.validated_data,
                    user=request.user
                )

                return Response(
                    InvoiceItemSerializer(item, context={"request": request}).data,
                    status=status.HTTP_201_CREATED
                )

            except ValueError as e:
                return Response(
                    {"error": str(e)},
                    status=status.HTTP_400_BAD_REQUEST
                )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
    )



class InvoiceItemDetailAPIView(APIView):

    def get(self, request, pk):

        item = InvoiceItemService.get_invoice_item(pk, request.user)

        if not item:
            return Response(
                {"message": "Invoice item not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = InvoiceItemSerializer(item, context={"request": request})

        return Response(serializer.data)

    @extend_schema(
        request=InvoiceItemSerializer,
        responses=InvoiceItemSerializer
    )
    def put(self, request, pk):

        item = InvoiceItemService.get_invoice_item(pk, request.user)

        if not item:
            return Response(
                {"message": "Invoice item not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = InvoiceItemSerializer(
            item,
            data=request.data,
            context={"request": request}
        )

        if serializer.is_valid():

            try:

                item = InvoiceItemService.update_invoice_item(
                    item,
                    serializer.validated_data
            )

                return Response(
                    InvoiceItemSerializer(item, context={"request": request}).data
                )

            except ValueError as e:

                return Response(
                    {"message": str(e)},
                    status=status.HTTP_400_BAD_REQUEST
                )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    @extend_schema(
        request=InvoiceItemSerializer,
        responses=InvoiceItemSerializer
    )
    def patch(self, request, pk):

        item = InvoiceItemService.get_invoice_item(pk, request.user)

        if not item:
            return Response(
                {"message": "Invoice item not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = InvoiceItemSerializer(
            item,
            data=request.data,
            partial=True,
            context={"request": request}
        )

        if serializer.is_valid():

            try:

                item = InvoiceItemService.update_invoice_item(
                    item,
                    serializer.validated_data
                )

                return Response(
                    InvoiceItemSerializer(item, context={"request": request}).data
                )

            except ValueError as e:

                return Response(
                    {"message": str(e)},
                    status=status.HTTP_400_BAD_REQUEST
                )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    def delete(self, request, pk):

        item = InvoiceItemService.get_invoice_item(pk, request.user)

        if not item:
            return Response(
                {"message": "Invoice item not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        InvoiceItemService.delete_invoice_item(item)

        return Response(
            {"message": "Invoice item deleted successfully."},
            status=status.HTTP_204_NO_CONTENT
        )