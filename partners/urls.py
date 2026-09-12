from django.urls import path

from .views import (
    CustomerListCreateAPIView,
    CustomerDetailAPIView,
    SupplierListCreateAPIView,
    SupplierDetailAPIView,
)

urlpatterns = [
    # Customer APIs
    path("customers/", CustomerListCreateAPIView.as_view(), name="customer-list"),
    path("customers/<uuid:pk>/", CustomerDetailAPIView.as_view(), name="customer-detail"),

    # Supplier APIs
    path("suppliers/", SupplierListCreateAPIView.as_view(), name="supplier-list"),
    path("suppliers/<uuid:pk>/", SupplierDetailAPIView.as_view(), name="supplier-detail"),
]