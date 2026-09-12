from django.urls import path

from .views import (
    InvoiceListCreateAPIView,
    InvoiceDetailAPIView,
    InvoicePDFAPIView,
    InvoiceItemListCreateAPIView,
    InvoiceItemDetailAPIView,
)

urlpatterns = [
    # Invoice APIs
    path(
        "invoices/",
        InvoiceListCreateAPIView.as_view(),
        name="invoice-list-create",
    ),
    path(
        "invoices/<uuid:pk>/",
        InvoiceDetailAPIView.as_view(),
        name="invoice-detail",
    ),

    # Invoice PDF APIs
    path(
        "invoices/<uuid:pk>/pdf/",
        InvoicePDFAPIView.as_view(),
        name="invoice-pdf",
    ),

    # Invoice Item APIs
    path(
        "invoice-items/",
        InvoiceItemListCreateAPIView.as_view(),
        name="invoice-item-list-create",
    ),
    path(
        "invoice-items/<uuid:pk>/",
        InvoiceItemDetailAPIView.as_view(),
        name="invoice-item-detail",
    ),
]