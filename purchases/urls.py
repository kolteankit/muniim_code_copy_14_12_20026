from django.urls import path

from .views import (
    PurchaseListCreateAPIView,
    PurchaseDetailAPIView,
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
        "purchases/<int:pk>/",
        PurchaseDetailAPIView.as_view(),
        name="purchase-detail",
    ),

    # Purchase Item APIs
    path(
        "purchase-items/",
        PurchaseItemListCreateAPIView.as_view(),
        name="purchase-item-list-create",
    ),

    path(
        "purchase-items/<int:pk>/",
        PurchaseItemDetailAPIView.as_view(),
        name="purchase-item-detail",
    ),
]