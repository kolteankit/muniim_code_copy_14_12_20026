import datetime
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema, extend_schema_view, OpenApiParameter, OpenApiTypes

from core.pagination import StandardResultsPagination
from core.permissions import IsBusinessMember
from inventory.models import StockMovementType
from inventory.services import record_stock_movement
from .models import MedicineProfile, ProductBatch, Prescription, PrescriptionItem
from .permissions import IsPharmacyBusiness
from .serializers import (
    MedicineProfileSerializer,
    ProductBatchSerializer,
    BatchWriteOffSerializer,
    PrescriptionSerializer,
    PrescriptionItemSerializer,
)


class BasePharmacyViewSet(viewsets.ModelViewSet):
    """Shared pharmacy tenant-scoped behavior."""
    pagination_class = StandardResultsPagination
    permission_classes = [IsAuthenticated, IsBusinessMember, IsPharmacyBusiness]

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


@extend_schema_view(
    list=extend_schema(tags=["Pharmacy / Medicine Profiles"]),
    create=extend_schema(tags=["Pharmacy / Medicine Profiles"]),
    retrieve=extend_schema(tags=["Pharmacy / Medicine Profiles"]),
    update=extend_schema(tags=["Pharmacy / Medicine Profiles"]),
    partial_update=extend_schema(tags=["Pharmacy / Medicine Profiles"]),
    destroy=extend_schema(tags=["Pharmacy / Medicine Profiles"]),
)
class MedicineProfileViewSet(BasePharmacyViewSet):
    serializer_class = MedicineProfileSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["product__name", "dosage_form", "composition", "schedule_type"]
    ordering_fields = ["created_at"]
    ordering = ["-created_at"]

    def get_queryset(self):
        business_id = getattr(self.request, "business_id", None)
        if not business_id or not self.request.user.is_authenticated:
            return MedicineProfile.objects.none()
        return MedicineProfile.objects.filter(
            business_id=business_id,
            is_active=True,
            product__is_active=True,
        ).select_related("product")


@extend_schema_view(
    list=extend_schema(tags=["Pharmacy / Batches"]),
    create=extend_schema(tags=["Pharmacy / Batches"]),
    retrieve=extend_schema(tags=["Pharmacy / Batches"]),
    update=extend_schema(tags=["Pharmacy / Batches"]),
    partial_update=extend_schema(tags=["Pharmacy / Batches"]),
    destroy=extend_schema(tags=["Pharmacy / Batches"]),
)
class ProductBatchViewSet(BasePharmacyViewSet):
    serializer_class = ProductBatchSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["batch_number", "product__name"]
    ordering_fields = ["expiry_date", "current_quantity", "created_at"]
    ordering = ["expiry_date"]

    def get_queryset(self):
        business_id = getattr(self.request, "business_id", None)
        if not business_id or not self.request.user.is_authenticated:
            return ProductBatch.objects.none()

        qs = ProductBatch.objects.filter(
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

        # Status filter: expired / active
        today = datetime.date.today()
        status_filter = self.request.query_params.get("status")
        if status_filter:
            if status_filter.lower() == "expired":
                qs = qs.filter(expiry_date__lt=today)
            elif status_filter.lower() == "active":
                qs = qs.filter(expiry_date__gte=today, current_quantity__gt=0)

        # Expiring within X days
        expiring_days = self.request.query_params.get("expiring_days")
        if expiring_days:
            try:
                days = int(expiring_days)
                qs = qs.filter(
                    expiry_date__gte=today,
                    expiry_date__lte=today + datetime.timedelta(days=days),
                )
            except ValueError:
                pass

        # In-stock filter
        in_stock = self.request.query_params.get("in_stock")
        if in_stock is not None:
            if in_stock.lower() in ("true", "1"):
                qs = qs.filter(current_quantity__gt=0)
            elif in_stock.lower() in ("false", "0"):
                qs = qs.filter(current_quantity=0)

        return qs

    @extend_schema(tags=["Pharmacy / Batches"])
    @action(detail=False, methods=["get"], url_path="expiry-summary")
    def expiry_summary(self, request):
        business_id = getattr(request, "business_id", None)
        if not business_id:
            return Response({"error": "Business context required"}, status=status.HTTP_400_BAD_REQUEST)

        today = datetime.date.today()
        base_qs = ProductBatch.objects.filter(
            business_id=business_id,
            is_active=True,
            product__is_active=True,
            location__is_active=True,
        )

        expired_batches = base_qs.filter(expiry_date__lt=today, current_quantity__gt=0)
        expired_count = expired_batches.count()
        expired_value = sum(b.current_quantity * b.purchase_price for b in expired_batches)

        expiring_30 = base_qs.filter(
            expiry_date__gte=today,
            expiry_date__lte=today + datetime.timedelta(days=30),
            current_quantity__gt=0,
        ).count()

        expiring_60 = base_qs.filter(
            expiry_date__gte=today,
            expiry_date__lte=today + datetime.timedelta(days=60),
            current_quantity__gt=0,
        ).count()

        expiring_90 = base_qs.filter(
            expiry_date__gte=today,
            expiry_date__lte=today + datetime.timedelta(days=90),
            current_quantity__gt=0,
        ).count()

        total_active = base_qs.filter(expiry_date__gte=today, current_quantity__gt=0).count()

        return Response({
            "expired_count": expired_count,
            "expired_value": expired_value,
            "expiring_30_days": expiring_30,
            "expiring_60_days": expiring_60,
            "expiring_90_days": expiring_90,
            "total_active_batches": total_active,
        })

    @extend_schema(
        tags=["Pharmacy / Batches"],
        summary="FEFO POS batch dispensing suggestions",
        description="Returns active in-stock batches expiring within the specified window (default 15 days across all products, or all unexpired batches when queried for a specific product), sorted by earliest expiry first (FEFO).",
        parameters=[
            OpenApiParameter(
                name="days",
                type=OpenApiTypes.INT,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Number of days within which batches are expiring. Defaults to 15 when scanning all products.",
            ),
            OpenApiParameter(
                name="product_id",
                type=OpenApiTypes.UUID,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Optional product UUID to filter suggestions for a single product.",
            ),
            OpenApiParameter(
                name="location_id",
                type=OpenApiTypes.UUID,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Optional location UUID to filter suggestions for a specific location.",
            ),
        ],
    )
    @action(detail=False, methods=["get"], url_path="fefo-suggestions")
    def fefo_suggestions(self, request):
        business_id = getattr(request, "business_id", None)
        today = datetime.date.today()

        qs = ProductBatch.objects.filter(
            business_id=business_id,
            is_active=True,
            product__is_active=True,
            location__is_active=True,
            expiry_date__gte=today,
            current_quantity__gt=0,
        ).select_related("product", "location")

        days_param = request.query_params.get("days")
        product_id = request.query_params.get("product_id")

        if days_param is not None:
            try:
                days = int(days_param)
            except (ValueError, TypeError):
                days = 15
            qs = qs.filter(expiry_date__lte=today + datetime.timedelta(days=days))
        elif not product_id:
            # Default to 15-day window when reviewing expiring batches across all products
            qs = qs.filter(expiry_date__lte=today + datetime.timedelta(days=15))

        if product_id:
            qs = qs.filter(product_id=product_id)

        location_id = request.query_params.get("location_id")
        if location_id:
            qs = qs.filter(location_id=location_id)

        batches = qs.order_by("expiry_date")
        serializer = self.get_serializer(batches, many=True)
        return Response(serializer.data)

    @extend_schema(
        tags=["Pharmacy / Batches"],
        summary="Write off / dispose expired stock from a batch",
        description="Dispose / write off expired stock from a batch with immutable audit trail.",
        request=BatchWriteOffSerializer,
    )
    @action(detail=True, methods=["post"], url_path="write-off")
    def write_off(self, request, pk=None):
        batch = self.get_object()
        quantity = request.data.get("quantity")
        reason = request.data.get("reason", "Expired stock write-off / disposal")

        if batch.current_quantity <= 0:
            return Response(
                {"error": "This batch has zero stock remaining to write off."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if quantity is None:
            write_off_qty = batch.current_quantity
        else:
            try:
                write_off_qty = int(quantity)
            except (ValueError, TypeError):
                return Response({"quantity": "Must be a valid integer."}, status=status.HTTP_400_BAD_REQUEST)

        if write_off_qty <= 0 or write_off_qty > batch.current_quantity:
            return Response(
                {"quantity": f"Must be between 1 and available batch quantity ({batch.current_quantity})."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            balance, movement = record_stock_movement(
                business_id=request.business_id,
                location_id=batch.location_id,
                product_id=batch.product_id,
                quantity=write_off_qty,
                movement_type=StockMovementType.ADJUSTMENT_OUT,
                source_type="EXPIRED_WRITE_OFF",
                source_id=batch.id,
                user=request.user,
                batch_id=batch.id,
                reason=reason,
            )
        except DjangoValidationError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        batch.refresh_from_db()

        return Response({
            "success": True,
            "message": f"Successfully written off {write_off_qty} units from batch {batch.batch_number}.",
            "batch_id": str(batch.id),
            "batch_number": batch.batch_number,
            "written_off_quantity": write_off_qty,
            "remaining_batch_quantity": batch.current_quantity,
            "product_stock_balance": balance.quantity,
            "movement_id": str(movement.id),
        }, status=status.HTTP_200_OK)


@extend_schema_view(
    list=extend_schema(tags=["Pharmacy / Prescriptions"]),
    create=extend_schema(tags=["Pharmacy / Prescriptions"]),
    retrieve=extend_schema(tags=["Pharmacy / Prescriptions"]),
    update=extend_schema(tags=["Pharmacy / Prescriptions"]),
    partial_update=extend_schema(tags=["Pharmacy / Prescriptions"]),
    destroy=extend_schema(tags=["Pharmacy / Prescriptions"]),
)
class PrescriptionViewSet(BasePharmacyViewSet):
    serializer_class = PrescriptionSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["doctor_name", "patient_name", "patient_phone"]
    ordering_fields = ["prescription_date", "created_at"]
    ordering = ["-prescription_date"]

    def get_queryset(self):
        business_id = getattr(self.request, "business_id", None)
        if not business_id or not self.request.user.is_authenticated:
            return Prescription.objects.none()
        return Prescription.objects.filter(
            business_id=business_id,
            is_active=True,
        ).prefetch_related("items")
