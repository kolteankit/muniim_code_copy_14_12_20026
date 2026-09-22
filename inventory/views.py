from django.db import models
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, generics, viewsets, filters
from rest_framework.permissions import IsAuthenticated
from django.core.exceptions import ValidationError
from drf_spectacular.utils import extend_schema, extend_schema_view

from core.permissions import IsBusinessMember
from core.pagination import StandardResultsPagination
from catalog.models import Product
from .models import Batch, StockBalance, StockMovement, StockMovementType
from .services import record_stock_movement
from .serializers import (
    BatchSerializer,
    StockBalanceSerializer,
    StockMovementSerializer,
    StockAdjustmentSerializer,
    StockHistorySerializer,
)


@extend_schema(
    tags=["Inventory"],
    request=StockMovementSerializer,
    responses={200: None, 400: None},
)
class StockInView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def post(self, request):
        serializer = StockMovementSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        try:
            balance, txn = record_stock_movement(
                business_id=request.business_id,
                location_id=serializer.validated_data["location_id"],
                product_id=serializer.validated_data["product_id"],
                quantity=serializer.validated_data["quantity"],
                movement_type=StockMovementType.ADJUSTMENT_IN,
                source_type="ADJUSTMENT",
                source_id=None,
                user=request.user,
                batch_id=serializer.validated_data.get("batch_id"),
                reason=serializer.validated_data.get("remarks", "Manual Stock In"),
            )
        except ValidationError as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response({
            "success": True,
            "message": "Stock added successfully",
            "quantity": balance.quantity,
            "movement_id": str(txn.id),
        })


@extend_schema(
    tags=["Inventory"],
    request=StockMovementSerializer,
    responses={200: None, 400: None},
)
class StockOutView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def post(self, request):
        serializer = StockMovementSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        try:
            balance, txn = record_stock_movement(
                business_id=request.business_id,
                location_id=serializer.validated_data["location_id"],
                product_id=serializer.validated_data["product_id"],
                quantity=serializer.validated_data["quantity"],
                movement_type=StockMovementType.ADJUSTMENT_OUT,
                source_type="ADJUSTMENT",
                source_id=None,
                user=request.user,
                batch_id=serializer.validated_data.get("batch_id"),
                reason=serializer.validated_data.get("remarks", "Manual Stock Out"),
            )
        except ValidationError as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response({
            "success": True,
            "message": "Stock removed successfully",
            "quantity": balance.quantity,
            "movement_id": str(txn.id),
        })


@extend_schema(
    tags=["Inventory"],
    responses={200: StockBalanceSerializer(many=True)},
)
class CurrentStockView(generics.ListAPIView):
    serializer_class = StockBalanceSerializer
    pagination_class = StandardResultsPagination
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def get_queryset(self):
        business_id = getattr(self.request, "business_id", None)
        if not business_id or not self.request.user.is_authenticated:
            return StockBalance.objects.none()

        qs = StockBalance.objects.filter(
            business_id=business_id,
            is_active=True,
            product__is_active=True,
            location__is_active=True,
        ).select_related("product", "location")

        location_id = self.request.query_params.get("location_id")
        product_id = self.request.query_params.get("product_id")
        if location_id:
            qs = qs.filter(location_id=location_id)
        if product_id:
            qs = qs.filter(product_id=product_id)

        return qs


@extend_schema(
    tags=["Inventory"],
    request=StockAdjustmentSerializer,
    responses={200: None, 400: None},
)
class StockAdjustmentView(APIView):
    """Manual stock count reconciliation."""
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def post(self, request):
        serializer = StockAdjustmentSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        location_id = serializer.validated_data["location_id"]
        product_id = serializer.validated_data["product_id"]
        new_stock = serializer.validated_data["new_stock"]
        remarks = serializer.validated_data.get("remarks", "Stock count adjustment")

        balance, _ = StockBalance.objects.get_or_create(
            business_id=request.business_id,
            location_id=location_id,
            product_id=product_id,
            defaults={"quantity": 0, "created_by": request.user},
        )

        diff = new_stock - balance.quantity
        if diff == 0:
            return Response({"success": True, "message": "No adjustment needed", "quantity": balance.quantity})

        txn_type = StockMovementType.ADJUSTMENT_IN if diff > 0 else StockMovementType.ADJUSTMENT_OUT
        try:
            balance, txn = record_stock_movement(
                business_id=request.business_id,
                location_id=location_id,
                product_id=product_id,
                quantity=abs(diff),
                movement_type=txn_type,
                source_type="ADJUSTMENT",
                source_id=None,
                user=request.user,
                reason=remarks,
            )
        except ValidationError as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response({
            "success": True,
            "message": "Stock adjusted successfully",
            "quantity": balance.quantity,
            "movement_id": str(txn.id),
        })


@extend_schema(tags=["Inventory"])
class StockHistoryView(generics.ListAPIView):
    serializer_class = StockHistorySerializer
    pagination_class = StandardResultsPagination
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def get_queryset(self):
        business_id = getattr(self.request, "business_id", None)
        if not business_id or not self.request.user.is_authenticated:
            return StockMovement.objects.none()

        qs = StockMovement.objects.filter(
            business_id=business_id,
        ).select_related("product", "location", "batch").order_by("-created_at")

        location_id = self.request.query_params.get("location_id")
        product_id = self.request.query_params.get("product_id")
        movement_type = self.request.query_params.get("type")

        if location_id:
            qs = qs.filter(location_id=location_id)
        if product_id:
            qs = qs.filter(product_id=product_id)
        if movement_type:
            qs = qs.filter(movement_type=movement_type)

        return qs


@extend_schema(tags=["Inventory"])
class LowStockView(generics.ListAPIView):
    """List stock balances where current quantity is below product's reorder level."""
    serializer_class = StockBalanceSerializer
    pagination_class = StandardResultsPagination
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def get_queryset(self):
        business_id = getattr(self.request, "business_id", None)
        if not business_id or not self.request.user.is_authenticated:
            return StockBalance.objects.none()

        return StockBalance.objects.filter(
            business_id=business_id,
            is_active=True,
            product__is_active=True,
            location__is_active=True,
            quantity__lte=models.F("product__reorder_level"),
        ).select_related("product", "location")


@extend_schema_view(
    list=extend_schema(tags=["Inventory / Batches"]),
    create=extend_schema(tags=["Inventory / Batches"]),
    retrieve=extend_schema(tags=["Inventory / Batches"]),
    update=extend_schema(tags=["Inventory / Batches"]),
    partial_update=extend_schema(tags=["Inventory / Batches"]),
    destroy=extend_schema(tags=["Inventory / Batches"]),
)
class BatchViewSet(viewsets.ModelViewSet):
    serializer_class = BatchSerializer
    pagination_class = StandardResultsPagination
    permission_classes = [IsAuthenticated, IsBusinessMember]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["batch_number", "product__name"]
    ordering_fields = ["expiry_date", "current_quantity", "created_at"]
    ordering = ["expiry_date"]

    def get_queryset(self):
        business_id = getattr(self.request, "business_id", None)
        if not business_id or not self.request.user.is_authenticated:
            return Batch.objects.none()

        qs = Batch.objects.filter(
            business_id=business_id,
            is_active=True,
            product__is_active=True,
            location__is_active=True,
        ).select_related("product", "location")

        product_id = self.request.query_params.get("product_id")
        location_id = self.request.query_params.get("location_id")
        if product_id:
            qs = qs.filter(product_id=product_id)
        if location_id:
            qs = qs.filter(location_id=location_id)
        return qs

    def perform_create(self, serializer):
        serializer.save(
            business_id=self.request.business_id,
            created_by=self.request.user,
            is_active=True,
        )

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])