from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    StockInView, StockOutView, CurrentStockView,
    StockAdjustmentView, StockHistoryView, LowStockView,
    BatchViewSet
)

router = DefaultRouter()
router.register("batches", BatchViewSet, basename="batch")

urlpatterns = [
    path("stock-in/", StockInView.as_view(), name="stock-in"),
    path("stock-out/", StockOutView.as_view(), name="stock-out"),
    path("current-stock/", CurrentStockView.as_view(), name="current-stock"),
    path("stock-adjustment/", StockAdjustmentView.as_view(), name="stock-adjustment"),
    path("history/", StockHistoryView.as_view(), name="stock-history"),
    path("low-stock/", LowStockView.as_view(), name="low-stock"),
    path("", include(router.urls)),
]