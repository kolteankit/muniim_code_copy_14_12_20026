from rest_framework import viewsets, filters
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema, extend_schema_view

from core.pagination import StandardResultsPagination
from core.permissions import IsBusinessMember
from .models import MedicineProfile, ProductBatch, Prescription, PrescriptionItem
from .permissions import IsPharmacyBusiness
from .serializers import (
    MedicineProfileSerializer,
    ProductBatchSerializer,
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
        return qs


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
