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
from .serializers import PurchaseSerializer, PurchaseItemSerializer
from .services import PurchaseService, PurchaseItemService


# =========================
# Purchase APIs
# =========================

class PurchaseListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    @extend_schema(
        tags=["Purchases"],
        operation_id="purchases_list",
        responses={200: PurchaseSerializer(many=True)},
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

        purchases = PurchaseService.get_all_purchases(
            business_id=request.business_id,
            search=search,
            location_id=location_id,
        )

        paginator = Paginator(purchases, page_size)
        page_obj = paginator.get_page(page)

        serializer = PurchaseSerializer(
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
        tags=["Purchases"],
        operation_id="purchases_create",
        request=PurchaseSerializer,
        responses={201: PurchaseSerializer},
    )
    def post(self, request):
        serializer = PurchaseSerializer(data=request.data, context={"request": request})
        if serializer.is_valid():
            try:
                purchase = PurchaseService.create_purchase(
                    serializer.validated_data,
                    business_id=request.business_id,
                    user=request.user,
                )
                return Response(
                    PurchaseSerializer(purchase, context={"request": request}).data,
                    status=status.HTTP_201_CREATED,
                )
            except (ValueError, DjangoValidationError) as e:
                msg = e.messages[0] if hasattr(e, "messages") else str(e)
                return Response({"error": msg}, status=status.HTTP_400_BAD_REQUEST)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PurchaseDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    @extend_schema(
        tags=["Purchases"],
        operation_id="purchases_retrieve",
        responses={
            200: PurchaseSerializer,
            404: OpenApiResponse(description="Purchase not found."),
        },
    )
    def get(self, request, pk):
        purchase = PurchaseService.get_purchase(pk, request.business_id)
        if not purchase:
            return Response({"message": "Purchase not found."}, status=status.HTTP_404_NOT_FOUND)
        serializer = PurchaseSerializer(purchase, context={"request": request})
        return Response(serializer.data)

    @extend_schema(
        tags=["Purchases"],
        operation_id="purchases_update",
        request=PurchaseSerializer,
        responses={
            200: PurchaseSerializer,
            400: OpenApiResponse(description="Validation error."),
            404: OpenApiResponse(description="Purchase not found."),
        },
    )
    def put(self, request, pk):
        purchase = PurchaseService.get_purchase(pk, request.business_id)
        if not purchase:
            return Response({"message": "Purchase not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = PurchaseSerializer(purchase, data=request.data, context={"request": request})
        if serializer.is_valid():
            try:
                purchase = PurchaseService.update_purchase(purchase, serializer.validated_data, request.user)
                return Response(PurchaseSerializer(purchase, context={"request": request}).data)
            except (ValueError, DjangoValidationError) as e:
                msg = e.messages[0] if hasattr(e, "messages") else str(e)
                return Response({"error": msg}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(
        tags=["Purchases"],
        operation_id="purchases_partial_update",
        request=PurchaseSerializer,
        responses={
            200: PurchaseSerializer,
            400: OpenApiResponse(description="Validation error."),
            404: OpenApiResponse(description="Purchase not found."),
        },
    )
    def patch(self, request, pk):
        purchase = PurchaseService.get_purchase(pk, request.business_id)
        if not purchase:
            return Response({"message": "Purchase not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = PurchaseSerializer(purchase, data=request.data, partial=True, context={"request": request})
        if serializer.is_valid():
            try:
                purchase = PurchaseService.update_purchase(purchase, serializer.validated_data, request.user)
                return Response(PurchaseSerializer(purchase, context={"request": request}).data)
            except (ValueError, DjangoValidationError) as e:
                msg = e.messages[0] if hasattr(e, "messages") else str(e)
                return Response({"error": msg}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(
        tags=["Purchases"],
        operation_id="purchases_destroy",
        responses={
            204: None,
            400: OpenApiResponse(description="Validation error."),
            404: OpenApiResponse(description="Purchase not found."),
        },
    )
    def delete(self, request, pk):
        purchase = PurchaseService.get_purchase(pk, request.business_id)
        if not purchase:
            return Response({"message": "Purchase not found."}, status=status.HTTP_404_NOT_FOUND)
        try:
            PurchaseService.delete_purchase(purchase, request.user)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except (ValueError, DjangoValidationError) as e:
            msg = e.messages[0] if hasattr(e, "messages") else str(e)
            return Response({"error": msg}, status=status.HTTP_400_BAD_REQUEST)


class PurchasePDFAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]
    renderer_classes = [PDFRenderer, JSONRenderer]

    @extend_schema(
        tags=["Purchases"],
        operation_id="purchases_pdf",
        responses={(200, "application/pdf"): OpenApiTypes.BINARY},
    )
    def get(self, request, pk):
        purchase = PurchaseService.get_purchase(pk, request.business_id)
        if not purchase:
            return Response({"message": "Purchase not found."}, status=status.HTTP_404_NOT_FOUND)
        pdf = PurchaseService.generate_purchase_pdf(purchase)
        return FileResponse(pdf, as_attachment=True, filename=f"Purchase_{purchase.purchase_number}.pdf")


# =========================
# Purchase Item APIs
# =========================

class PurchaseItemListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    @extend_schema(
        tags=["Purchase Items"],
        operation_id="purchase_items_list",
        responses={200: PurchaseItemSerializer(many=True)},
    )
    def get(self, request):
        purchase_id = request.query_params.get("purchase_id")
        try:
            page = int(request.query_params.get("page", 1))
            page_size = int(request.query_params.get("page_size", 10))
            if page < 1 or page_size < 1:
                raise ValueError
        except ValueError:
            raise ValidationError({"message": "page and page_size must be positive integers."})

        items = PurchaseItemService.get_all_purchase_items(request.business_id, purchase_id)
        paginator = Paginator(items, page_size)
        page_obj = paginator.get_page(page)
        serializer = PurchaseItemSerializer(page_obj.object_list, many=True, context={"request": request})

        return Response({
            "count": paginator.count,
            "total_pages": paginator.num_pages,
            "current_page": page_obj.number,
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
            "previous_page": page_obj.previous_page_number() if page_obj.has_previous() else None,
            "results": serializer.data,
        })

    @extend_schema(
        tags=["Purchase Items"],
        operation_id="purchase_items_create",
        request=PurchaseItemSerializer,
        responses={201: PurchaseItemSerializer},
    )
    def post(self, request):
        serializer = PurchaseItemSerializer(data=request.data, context={"request": request})
        if serializer.is_valid():
            try:
                item = PurchaseItemService.create_purchase_item(
                    serializer.validated_data,
                    request.business_id,
                    request.user,
                )
                return Response(
                    PurchaseItemSerializer(item, context={"request": request}).data,
                    status=status.HTTP_201_CREATED,
                )
            except (ValueError, DjangoValidationError) as e:
                msg = e.messages[0] if hasattr(e, "messages") else str(e)
                return Response({"error": msg}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PurchaseItemDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    @extend_schema(
        tags=["Purchase Items"],
        operation_id="purchase_items_retrieve",
        responses={
            200: PurchaseItemSerializer,
            404: OpenApiResponse(description="Purchase item not found."),
        },
    )
    def get(self, request, pk):
        item = PurchaseItemService.get_purchase_item(pk, request.business_id)
        if not item:
            return Response({"message": "Purchase item not found."}, status=status.HTTP_404_NOT_FOUND)
        serializer = PurchaseItemSerializer(item, context={"request": request})
        return Response(serializer.data)

    @extend_schema(
        tags=["Purchase Items"],
        operation_id="purchase_items_destroy",
        responses={
            204: None,
            400: OpenApiResponse(description="Validation error."),
            404: OpenApiResponse(description="Purchase item not found."),
        },
    )
    def delete(self, request, pk):
        item = PurchaseItemService.get_purchase_item(pk, request.business_id)
        if not item:
            return Response({"message": "Purchase item not found."}, status=status.HTTP_404_NOT_FOUND)
        try:
            PurchaseItemService.delete_purchase_item(item, request.user)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except (ValueError, DjangoValidationError) as e:
            msg = e.messages[0] if hasattr(e, "messages") else str(e)
            return Response({"error": msg}, status=status.HTTP_400_BAD_REQUEST)
