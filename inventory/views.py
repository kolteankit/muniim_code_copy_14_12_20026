from django.db import models
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.core.exceptions import ValidationError
from catalog.models import Product
from .services import record_stock_movement
from .serializers import (
    StockMovementSerializer,
    ProductStockSerializer,
    StockAdjustmentSerializer
)
from rest_framework import generics
from core.pagination import StandardResultsPagination
from .serializers import StockHistorySerializer
from drf_spectacular.utils import extend_schema
from .models import StockTransaction

@extend_schema(tags=['Inventory'])
class StockInView(APIView):
    def post(self, request):
        serializer = StockMovementSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        try:
            txn = record_stock_movement(
                product_id=serializer.validated_data['product_id'],
                quantity=serializer.validated_data['quantity'],
                transaction_type='IN',
                reference_type='adjustment',
                reference_id=0,
                user=request.user,
                remarks=serializer.validated_data.get('remarks', ''),
            )
        except ValidationError as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"success": True, "message": "Stock added", "closing_stock": txn.closing_stock})


@extend_schema(tags=['Inventory'])
class StockOutView(APIView):
    def post(self, request):
        serializer = StockMovementSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        try:
            txn = record_stock_movement(
                product_id=serializer.validated_data['product_id'],
                quantity=serializer.validated_data['quantity'],
                transaction_type='OUT',
                reference_type='adjustment',
                reference_id=0,
                user=request.user,
                remarks=serializer.validated_data.get('remarks', ''),
            )
        except ValidationError as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"success": True, "message": "Stock removed", "closing_stock": txn.closing_stock})

@extend_schema(tags=['Inventory'])
class CurrentStockView(APIView):
    def get(self, request):
        products = Product.objects.filter(is_active=True, created_by=request.user)
        data = ProductStockSerializer(products, many=True).data
        return Response({"success": True, "data": data})


@extend_schema(
    tags=["Inventory"],
    request=StockAdjustmentSerializer,
    responses={200: None}
)
class StockAdjustmentView(APIView):
    """Manual correction — e.g. after physical stock count."""
    def post(self, request):
        serializer = StockAdjustmentSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)

        product_id = serializer.validated_data["product_id"]
        new_stock = serializer.validated_data["new_stock"]
        remarks = serializer.validated_data["remarks"]

        if product_id is None or new_stock is None:
            return Response(
                {"success": False, "message": "product_id and new_stock are required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        if new_stock < 0:
            return Response(
                {"success": False, "message": "new_stock cannot be negative"},
                status=status.HTTP_400_BAD_REQUEST
            )

        product = Product.objects.filter(id=product_id, is_active=True, created_by=request.user).first()
        if not product:
            return Response(
                {"success": False, "message": "Product does not exist or is inactive"},
                status=status.HTTP_404_NOT_FOUND
            )

        diff = new_stock - product.current_stock
        if diff == 0:
            return Response({"success": True, "message": "No change needed"})

        txn_type = 'IN' if diff > 0 else 'OUT'
        try:
            txn = record_stock_movement(
                product_id=product_id,
                quantity=abs(diff),
                transaction_type=txn_type,
                reference_type='adjustment',
                reference_id=0,
                user=request.user,
                remarks=remarks,
            )
        except ValidationError as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"success": True, "message": "Stock adjusted", "closing_stock": txn.closing_stock})


@extend_schema(tags=['Inventory'])
class StockHistoryView(generics.ListAPIView):
    """
    GET /api/inventory/history/                → all transactions
    GET /api/inventory/history/?product_id=1    → filter by product
    GET /api/inventory/history/?type=IN         → filter by IN/OUT
    """
    serializer_class = StockHistorySerializer
    pagination_class = StandardResultsPagination

    def get_queryset(self):
        qs = StockTransaction.objects.filter(is_active=True, created_by=self.request.user).select_related('product').order_by('-transaction_date')
        product_id = self.request.query_params.get('product_id')
        txn_type = self.request.query_params.get('type')
        if product_id:
            qs = qs.filter(product_id=product_id, product__created_by=self.request.user)
        if txn_type:
            qs = qs.filter(transaction_type=txn_type)
        return qs

@extend_schema(tags=['Inventory'])
class LowStockView(generics.ListAPIView):
    """Products at or below their reorder_level — for dashboard/alerts."""
    serializer_class = ProductStockSerializer

    def get_queryset(self):
        return Product.objects.filter(
            is_active=True,
            created_by=self.request.user,
            current_stock__lte=models.F('reorder_level')
        )