from django.urls import path

from .views import (
    PurchaseListCreateAPIView,
    PurchaseDetailAPIView,
    PurchasePDFAPIView,
    PurchaseItemListCreateAPIView,
    PurchaseItemDetailAPIView,
)

urlpatterns = [
    # Purchase APIs
    path(
        "purchases/",
        PurchaseListCreateAPIView.as_view(),
        name="purchase-list-create",
    ),
    path(
        "purchases/<uuid:pk>/",
        PurchaseDetailAPIView.as_view(),
        name="purchase-detail",
    ),

    # Purchase PDF APIs
    path(
        "purchases/<uuid:pk>/pdf/",
        PurchasePDFAPIView.as_view(),
        name="purchase-pdf",
    ),

    # Purchase Item APIs
    path(
        "purchase-items/",
        PurchaseItemListCreateAPIView.as_view(),
        name="purchase-item-list-create",
    ),
    path(
        "purchase-items/<uuid:pk>/",
        PurchaseItemDetailAPIView.as_view(),
        name="purchase-item-detail",
    ),
]