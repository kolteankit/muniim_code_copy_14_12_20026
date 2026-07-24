from rest_framework import viewsets, filters
from core.pagination import StandardResultsPagination
from .models import Category, Unit, Product
from .serializers import CategorySerializer, UnitSerializer, ProductSerializer


class BaseAuditViewSet(viewsets.ModelViewSet):
    """Shared create/update/soft-delete behavior for all catalog models."""
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save()


class CategoryViewSet(BaseAuditViewSet):
    queryset = Category.objects.filter(is_active=True)
    serializer_class = CategorySerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ['name']


class UnitViewSet(BaseAuditViewSet):
    queryset = Unit.objects.filter(is_active=True)
    serializer_class = UnitSerializer


class ProductViewSet(BaseAuditViewSet):
    queryset = Product.objects.filter(is_active=True)
    serializer_class = ProductSerializer
    pagination_class = StandardResultsPagination
    filter_backends = [filters.SearchFilter]
    search_fields = ['name', 'sku', 'barcode']