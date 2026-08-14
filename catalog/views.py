from rest_framework import viewsets, filters
from core.pagination import StandardResultsPagination
from .models import Category, Unit, Product
from .serializers import CategorySerializer, UnitSerializer, ProductSerializer
from drf_spectacular.utils import extend_schema, extend_schema_view

@extend_schema_view(
    list=extend_schema(tags=['Categories']),
    create=extend_schema(tags=['Categories']),
    retrieve=extend_schema(tags=['Categories']),
    update=extend_schema(tags=['Categories']),
    partial_update=extend_schema(tags=['Categories']),
    destroy=extend_schema(tags=['Categories']),
)

class BaseAuditViewSet(viewsets.ModelViewSet):
    """Shared create/update/soft-delete behavior for all catalog models."""

    pagination_class = StandardResultsPagination

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user,is_active=True)

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)
        
    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save()

class CategoryViewSet(BaseAuditViewSet):
    # queryset = Category.objects.filter(is_active=True)
    serializer_class = CategorySerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ['name']

    def get_queryset(self):
        return Category.objects.filter(
            is_active=True,
            created_by=self.request.user
        )
        
    

@extend_schema_view(
    list=extend_schema(tags=['Units']),
    create=extend_schema(tags=['Units']),
    retrieve=extend_schema(tags=['Units']),
    update=extend_schema(tags=['Units']),
    partial_update=extend_schema(tags=['Units']),
    destroy=extend_schema(tags=['Units']),
)

class UnitViewSet(BaseAuditViewSet):
    # queryset = Unit.objects.filter(is_active=True)
    serializer_class = UnitSerializer

    def get_queryset(self):
        return Unit.objects.filter(
            is_active=True,
            created_by=self.request.user
        )

@extend_schema_view(
    list=extend_schema(tags=['Products']),
    create=extend_schema(tags=['Products']),
    retrieve=extend_schema(tags=['Products']),
    update=extend_schema(tags=['Products']),
    partial_update=extend_schema(tags=['Products']),
    destroy=extend_schema(tags=['Products']),
)

class ProductViewSet(BaseAuditViewSet):
    # queryset = Product.objects.filter(is_active=True).select_related('category', 'unit')
    serializer_class = ProductSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'sku', 'barcode']
    ordering_fields = ['name', 'selling_price', 'current_stock', 'created_at']
    ordering = ['-created_at']

    def get_queryset(self):
        return Product.objects.filter(
            is_active=True,
            created_by=self.request.user
        ).select_related('category', 'unit')
    