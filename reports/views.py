from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema

from core.permissions import IsBusinessMember
from .services import ReportService
from .serializers import (
    TodaySalesInvoiceSerializer,
    TopSellingProductSerializer,
    StockReportItemSerializer,
    TodaySalesReportSerializer,
    MonthlySalesReportSerializer,
    TopSellingProductsReportSerializer,
    StockReportResponseSerializer,
    DashboardSummarySerializer,
    RecentInvoicesReportSerializer,
)


@extend_schema(tags=["Reports"], responses={200: TodaySalesReportSerializer})
class TodaySalesReportAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def get(self, request):
        report = ReportService.get_todays_sales_report(business_id=request.business_id)
        serializer = TodaySalesInvoiceSerializer(report["invoices"], many=True)
        return Response({
            "total_sales": report["total_sales"],
            "total_invoices": report["total_invoices"],
            "invoices": serializer.data,
        })


@extend_schema(tags=["Reports"], responses={200: MonthlySalesReportSerializer})
class MonthlySalesReportAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def get(self, request):
        report = ReportService.get_monthly_sales_report(business_id=request.business_id)
        serializer = TodaySalesInvoiceSerializer(report["invoices"], many=True)
        return Response({
            "month": report["month"],
            "year": report["year"],
            "total_sales": report["total_sales"],
            "total_invoices": report["total_invoices"],
            "invoices": serializer.data,
        })


@extend_schema(tags=["Reports"], responses={200: TopSellingProductsReportSerializer})
class TopSellingProductsReportAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def get(self, request):
        from subscriptions.guards import SubscriptionGuard
        SubscriptionGuard.check_feature_entitlement(request.business_id, "top_selling_products")
        report = ReportService.get_top_selling_products_report(business_id=request.business_id)
        serializer = TopSellingProductSerializer(report["products"], many=True)
        return Response({
            "total_products": report["total_products"],
            "products": serializer.data,
        })


@extend_schema(tags=["Reports"], responses={200: StockReportResponseSerializer})
class StockReportAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def get(self, request):
        report = ReportService.get_stock_report(business_id=request.business_id)
        serializer = StockReportItemSerializer(report["products"], many=True)
        return Response({
            "total_products": report["total_products"],
            "products": serializer.data,
        })


@extend_schema(tags=["Reports"], responses={200: DashboardSummarySerializer})
class DashboardSummaryAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def get(self, request):
        summary = ReportService.get_dashboard_summary(business_id=request.business_id)
        return Response(summary)


@extend_schema(tags=["Reports"], responses={200: RecentInvoicesReportSerializer})
class RecentInvoicesReportAPIView(APIView):
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def get(self, request):
        report = ReportService.get_recent_invoices_report(business_id=request.business_id)
        serializer = TodaySalesInvoiceSerializer(report["invoices"], many=True)
        return Response({
            "total_invoices": report["total_invoices"],
            "invoices": serializer.data,
        })