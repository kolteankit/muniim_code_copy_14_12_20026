from django.db.models import Sum, Value, IntegerField, Q, F
from django.db.models.functions import Coalesce
from rest_framework import viewsets, filters
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema, extend_schema_view, OpenApiParameter

from core.pagination import StandardResultsPagination
from core.permissions import IsBusinessMember
from .models import Category, Unit, Product
from .serializers import CategorySerializer, UnitSerializer, ProductSerializer


class BaseTenantViewSet(viewsets.ModelViewSet):
    """Shared tenant-scoped create/update/soft-delete behavior for catalog models."""
    pagination_class = StandardResultsPagination
    permission_classes = [IsAuthenticated, IsBusinessMember]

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
    list=extend_schema(tags=["Catalog / Categories"]),
    create=extend_schema(tags=["Catalog / Categories"]),
    retrieve=extend_schema(tags=["Catalog / Categories"]),
    update=extend_schema(tags=["Catalog / Categories"]),
    partial_update=extend_schema(tags=["Catalog / Categories"]),
    destroy=extend_schema(tags=["Catalog / Categories"]),
)
class CategoryViewSet(BaseTenantViewSet):
    serializer_class = CategorySerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name"]
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]

    def get_queryset(self):
        business_id = getattr(self.request, "business_id", None)
        if not business_id or not self.request.user.is_authenticated:
            return Category.objects.none()
        return Category.objects.filter(
            business_id=business_id,
            is_active=True,
        )


@extend_schema_view(
    list=extend_schema(tags=["Catalog / Units"]),
    create=extend_schema(tags=["Catalog / Units"]),
    retrieve=extend_schema(tags=["Catalog / Units"]),
    update=extend_schema(tags=["Catalog / Units"]),
    partial_update=extend_schema(tags=["Catalog / Units"]),
    destroy=extend_schema(tags=["Catalog / Units"]),
)
class UnitViewSet(BaseTenantViewSet):
    serializer_class = UnitSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "short_name"]
    ordering_fields = ["name", "short_name", "created_at"]
    ordering = ["name"]

    def get_queryset(self):
        business_id = getattr(self.request, "business_id", None)
        if not business_id or not self.request.user.is_authenticated:
            return Unit.objects.none()
        return Unit.objects.filter(
            business_id=business_id,
            is_active=True,
        )


@extend_schema_view(
    list=extend_schema(
        tags=["Catalog / Products"],
        parameters=[
            OpenApiParameter(
                name="location_id",
                type=str,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Filter annotated current_stock to a specific location UUID. If omitted, returns aggregate stock across all locations.",
            ),
            OpenApiParameter(
                name="is_low_stock",
                type=bool,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Filter products where current stock is at or below reorder level (true/false).",
            ),
        ],
    ),
    create=extend_schema(tags=["Catalog / Products"]),
    retrieve=extend_schema(tags=["Catalog / Products"]),
    update=extend_schema(tags=["Catalog / Products"]),
    partial_update=extend_schema(tags=["Catalog / Products"]),
    destroy=extend_schema(tags=["Catalog / Products"]),
)
class ProductViewSet(BaseTenantViewSet):
    serializer_class = ProductSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "sku", "barcode"]
    ordering_fields = ["name", "selling_price", "created_at"]
    ordering = ["-created_at"]

    def get_queryset(self):
        business_id = getattr(self.request, "business_id", None)
        if not business_id or not self.request.user.is_authenticated:
            return Product.objects.none()

        location_id = self.request.query_params.get("location_id")
        stock_filter = Q(stock_balances__is_active=True)
        if location_id:
            stock_filter &= Q(stock_balances__location_id=location_id)

        qs = (
            Product.objects.filter(
                business_id=business_id,
                is_active=True,
            )
            .annotate(
                current_stock=Coalesce(
                    Sum("stock_balances__quantity", filter=stock_filter),
                    Value(0),
                    output_field=IntegerField(),
                )
            )
            .select_related("category", "unit")
        )

        is_low_stock = self.request.query_params.get("is_low_stock")
        if is_low_stock is not None:
            if is_low_stock.lower() in ("true", "1", "yes"):
                qs = qs.filter(current_stock__lte=F("reorder_level"))
            elif is_low_stock.lower() in ("false", "0", "no"):
                qs = qs.filter(current_stock__gt=F("reorder_level"))

        return qs

    def perform_create(self, serializer):
        from subscriptions.guards import SubscriptionGuard
        SubscriptionGuard.check_product_limit(self.request.business_id)
        super().perform_create(serializer)

    def perform_destroy(self, instance):
        instance.soft_delete(user=self.request.user)


