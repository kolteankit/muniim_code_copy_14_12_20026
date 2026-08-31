#from django.shortcuts import render
from django.core.paginator import Paginator

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import ValidationError
from django.http import FileResponse

from .serializers import (
    PurchaseSerializer,
    PurchaseItemSerializer,
)

from .services import (
    PurchaseService,
    PurchaseItemService,
)

# Create your views here.


class PurchaseListCreateAPIView(APIView):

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

        purchases = PurchaseService.get_all_purchases(request.user, search)

        paginator = Paginator(purchases, page_size)
        page_obj = paginator.get_page(page)

        serializer = PurchaseSerializer(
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
        request=PurchaseSerializer,
        responses=PurchaseSerializer,
    )
    def post(self, request):

        serializer = PurchaseSerializer(
            data=request.data,
            context={"request": request}
        )

        if serializer.is_valid():

            purchase = PurchaseService.create_purchase(
                serializer.validated_data,
                request.user  
            )

            return Response(
                PurchaseSerializer(purchase, context={"request": request}).data,
                status=status.HTTP_201_CREATED
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )


class PurchaseDetailAPIView(APIView):

    def get(self, request, pk):

        purchase = PurchaseService.get_purchase(pk, request.user)

        if not purchase:
            return Response(
                {"message": "Purchase not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = PurchaseSerializer(purchase, context={"request": request})
        return Response(serializer.data)

    @extend_schema(
        request=PurchaseSerializer,
        responses=PurchaseSerializer,
    )
    def put(self, request, pk):

        purchase = PurchaseService.get_purchase(pk, request.user)

        if not purchase:
            return Response(
                {"message": "Purchase not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = PurchaseSerializer(
            purchase,
            data=request.data,
            context={"request": request}
        )

        if serializer.is_valid():

            purchase = PurchaseService.update_purchase(
                purchase,
                serializer.validated_data
            )

            return Response(
                PurchaseSerializer(purchase, context={"request": request}).data
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    @extend_schema(
        request=PurchaseSerializer,
        responses=PurchaseSerializer,
    )
    def patch(self, request, pk):

        purchase = PurchaseService.get_purchase(pk, request.user)

        if not purchase:
            return Response(
                {"message": "Purchase not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = PurchaseSerializer(
            purchase,
            data=request.data,
            partial=True,
            context={"request": request}
        )

        if serializer.is_valid():

            purchase = PurchaseService.update_purchase(
                purchase,
                serializer.validated_data
            )

            return Response(
                PurchaseSerializer(purchase, context={"request": request}).data
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    def delete(self, request, pk):

        purchase = PurchaseService.get_purchase(pk, request.user)

        if not purchase:
            return Response(
                {"message": "Purchase not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        try:

            PurchaseService.delete_purchase(purchase)

        except ValueError as e:

            return Response(
                {"message": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response(
            status=status.HTTP_204_NO_CONTENT
        )


# =========================
# Purchase PDF APIs
# =========================

class PurchasePDFAPIView(APIView):

    def get(self, request, pk):

        purchase = PurchaseService.get_purchase(pk, request.user)

        if not purchase:
            return Response(
                {"message": "Purchase not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        pdf = PurchaseService.generate_purchase_pdf(purchase)

        return FileResponse(
            pdf,
            as_attachment=True,
            filename=f"Purchase_{purchase.purchase_number}.pdf"
        )

class PurchaseItemListCreateAPIView(APIView):

    def get(self, request):

        purchase_id = request.query_params.get("purchase_id")

        try:
            page = int(request.query_params.get("page", 1))
            page_size = int(request.query_params.get("page_size", 10))

            if page < 1 or page_size < 1:
                raise ValueError

        except ValueError:
            raise ValidationError({
                "message": "page and page_size must be positive integers."
            })

        items = PurchaseItemService.get_all_purchase_items(
            request.user,
            purchase_id
        )

        paginator = Paginator(items, page_size)
        page_obj = paginator.get_page(page)

        serializer = PurchaseItemSerializer(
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
        request=PurchaseItemSerializer,
        responses=PurchaseItemSerializer,
    )
    def post(self, request):

        serializer = PurchaseItemSerializer(
            data=request.data,
            context={"request": request}
        )

        if serializer.is_valid():

            item = PurchaseItemService.create_purchase_item(
                serializer.validated_data,
                user=request.user
            )

            return Response(
                PurchaseItemSerializer(item, context={"request": request}).data,
                status=status.HTTP_201_CREATED
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )


class PurchaseItemDetailAPIView(APIView):

    def get(self, request, pk):

        item = PurchaseItemService.get_purchase_item(pk, request.user)

        if not item:
            return Response(
                {"message": "Purchase item not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = PurchaseItemSerializer(item, context={"request": request})
        return Response(serializer.data)

    @extend_schema(
        request=PurchaseItemSerializer,
        responses=PurchaseItemSerializer,
    )
    def put(self, request, pk):

        item = PurchaseItemService.get_purchase_item(pk, request.user)

        if not item:
            return Response(
                {"message": "Purchase item not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = PurchaseItemSerializer(
            item,
            data=request.data,
            context={"request": request}
        )

        if serializer.is_valid():

            item = PurchaseItemService.update_purchase_item(
                item,
                serializer.validated_data
            )

            return Response(
                PurchaseItemSerializer(item, context={"request": request}).data
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    @extend_schema(
        request=PurchaseItemSerializer,
        responses=PurchaseItemSerializer,
    )
    def patch(self, request, pk):

        item = PurchaseItemService.get_purchase_item(pk, request.user)

        if not item:
            return Response(
                {"message": "Purchase item not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = PurchaseItemSerializer(
            item,
            data=request.data,
            partial=True,
            context={"request": request}
        )

        if serializer.is_valid():

            item = PurchaseItemService.update_purchase_item(
                item,
                serializer.validated_data
            )

            return Response(
                PurchaseItemSerializer(item, context={"request": request}).data
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    def delete(self, request, pk):

        item = PurchaseItemService.get_purchase_item(pk, request.user)

        if not item:
            return Response(
                {"message": "Purchase item not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        try:

            PurchaseItemService.delete_purchase_item(item)

        except ValueError as e:

            return Response(
                {"message": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response(
            status=status.HTTP_204_NO_CONTENT
        )

