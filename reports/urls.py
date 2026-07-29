from django.urls import path

from .views import (
    TodaySalesReportAPIView,
    MonthlySalesReportAPIView,
    TopSellingProductsReportAPIView,
    StockReportAPIView,
    DashboardSummaryAPIView,
    RecentInvoicesReportAPIView,
)
urlpatterns = [

    path(
        "today-sales/",
        TodaySalesReportAPIView.as_view(),
        name="today-sales-report",
    ),

    path(
        "monthly-sales/",
        MonthlySalesReportAPIView.as_view(),
        name="monthly-sales-report",
    ),

    path(
    "top-selling-products/",
    TopSellingProductsReportAPIView.as_view(),
    name="top-selling-products-report",
    ),

    path(
    "stock-report/",
    StockReportAPIView.as_view(),
    name="stock-report",
    ),

    path(
    "dashboard-summary/",
    DashboardSummaryAPIView.as_view(),
    name="dashboard-summary",
    ),

    path(
    "recent-invoices/",
    RecentInvoicesReportAPIView.as_view(),
    name="recent-invoices-report",
    ),

]