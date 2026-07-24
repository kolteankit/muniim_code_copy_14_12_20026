from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.core.exceptions import ValidationError
from catalog.models import Product
from .services import record_stock_movement
from .serializers import StockMovementSerializer, ProductStockSerializer


class StockInView(APIView):
    def post(self, request):
        serializer = StockMovementSerializer(data=request.data)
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


class StockOutView(APIView):
    def post(self, request):
        serializer = StockMovementSerializer(data=request.data)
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


class CurrentStockView(APIView):
    def get(self, request):
        products = Product.objects.filter(is_active=True)
        data = ProductStockSerializer(products, many=True).data
        return Response({"success": True, "data": data})


class StockAdjustmentView(APIView):
    """Manual correction — e.g. after physical stock count."""
    def post(self, request):
        product_id = request.data.get('product_id')
        new_stock = request.data.get('new_stock')
        remarks = request.data.get('remarks', 'Manual adjustment')

        product = Product.objects.get(id=product_id)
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