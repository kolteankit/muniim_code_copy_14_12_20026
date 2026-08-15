from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .services import ReportService
from .serializers import (
    TodaySalesInvoiceSerializer,
    TopSellingProductSerializer,
    StockReportSerializer,
)


class TodaySalesReportAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        report = ReportService.get_todays_sales_report(
            request.user
        )

        serializer = TodaySalesInvoiceSerializer(
            report["invoices"],
            many=True
        )

        return Response({
            "total_sales": report["total_sales"],
            "total_invoices": report["total_invoices"],
            "invoices": serializer.data
        })


class MonthlySalesReportAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        report = ReportService.get_monthly_sales_report(
            request.user
        )

        serializer = TodaySalesInvoiceSerializer(
            report["invoices"],
            many=True
        )

        return Response({
            "month": report["month"],
            "year": report["year"],
            "total_sales": report["total_sales"],
            "total_invoices": report["total_invoices"],
            "invoices": serializer.data
        })


class TopSellingProductsReportAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        report = ReportService.get_top_selling_products_report(
            request.user
        )

        serializer = TopSellingProductSerializer(
            report["products"],
            many=True
        )

        return Response({
            "total_products": report["total_products"],
            "products": serializer.data,
        })


class StockReportAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        report = ReportService.get_stock_report(
            request.user
        )

        serializer = StockReportSerializer(
            report["products"],
            many=True
        )

        return Response({
            "total_products": report["total_products"],
            "products": serializer.data,
        })


class DashboardSummaryAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        summary = ReportService.get_dashboard_summary(
            request.user
        )

        return Response(summary)


class RecentInvoicesReportAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        report = ReportService.get_recent_invoices_report(
            request.user
        )

        serializer = TodaySalesInvoiceSerializer(
            report["invoices"],
            many=True,
        )

        return Response({
            "total_invoices": report["total_invoices"],
            "invoices": serializer.data,
        })