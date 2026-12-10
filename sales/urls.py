from django.urls import path
from .views import (
    InvoiceDetailAPIView,
    InvoiceItemDetailAPIView,
    InvoiceItemListCreateAPIView,
    InvoiceListCreateAPIView,
    InvoicePDFAPIView,
    InvoiceSettingsAPIView,
    TaxDetailAPIView,
    TaxListCreateAPIView,
)

urlpatterns = [
    # Invoice Settings
    path(
        "invoice-settings/",
        InvoiceSettingsAPIView.as_view(),
        name="invoice-settings",
    ),

    # Taxes
    path(
        "taxes/",
        TaxListCreateAPIView.as_view(),
        name="tax-list-create",
    ),
    path(
        "taxes/<uuid:pk>/",
        TaxDetailAPIView.as_view(),
        name="tax-detail",
    ),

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