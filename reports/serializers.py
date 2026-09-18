from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from sales.models import Invoice


class TodaySalesInvoiceSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(
        source="customer.name",
        default="Walk-in Customer",
        read_only=True,
    )
    location_name = serializers.CharField(
        source="location.name",
        read_only=True,
    )

    class Meta:
        model = Invoice
        fields = [
            "id",
            "invoice_number",
            "invoice_date",
            "customer_name",
            "location_name",
            "total_amount",
            "payment_status",
            "sale_status",
        ]


class TopSellingProductSerializer(serializers.Serializer):
    product__id = serializers.UUIDField()
    product__name = serializers.CharField()
    total_quantity = serializers.IntegerField()


class StockReportItemSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    sku = serializers.CharField(allow_null=True, required=False)
    barcode = serializers.CharField(allow_null=True, required=False)
    total_stock = serializers.IntegerField()
    reorder_level = serializers.IntegerField()
    is_low_stock = serializers.SerializerMethodField()

    @extend_schema_field(bool)
    def get_is_low_stock(self, obj) -> bool:
        total_stock = getattr(obj, "total_stock", 0) or 0
        reorder = getattr(obj, "reorder_level", 0) or 0
        return total_stock <= reorder


class TodaySalesReportSerializer(serializers.Serializer):
    total_sales = serializers.DecimalField(max_digits=12, decimal_places=2)
    total_invoices = serializers.IntegerField()
    invoices = TodaySalesInvoiceSerializer(many=True)


class MonthlySalesReportSerializer(serializers.Serializer):
    month = serializers.CharField()
    year = serializers.IntegerField()
    total_sales = serializers.DecimalField(max_digits=12, decimal_places=2)
    total_invoices = serializers.IntegerField()
    invoices = TodaySalesInvoiceSerializer(many=True)


class TopSellingProductsReportSerializer(serializers.Serializer):
    total_products = serializers.IntegerField()
    products = TopSellingProductSerializer(many=True)


class StockReportResponseSerializer(serializers.Serializer):
    total_products = serializers.IntegerField()
    products = StockReportItemSerializer(many=True)


class DashboardSummarySerializer(serializers.Serializer):
    total_sales = serializers.DecimalField(max_digits=12, decimal_places=2)
    total_invoices = serializers.IntegerField()
    total_products = serializers.IntegerField()
    low_stock_products = serializers.IntegerField()


class RecentInvoicesReportSerializer(serializers.Serializer):
    total_invoices = serializers.IntegerField()
    invoices = TodaySalesInvoiceSerializer(many=True)