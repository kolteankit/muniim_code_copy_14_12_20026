from rest_framework import serializers

from sales.models import Invoice
from catalog.models import Product


class TodaySalesInvoiceSerializer(serializers.ModelSerializer):

    customer_name = serializers.CharField(
        source="customer.name",
        read_only=True
    )

    class Meta:
        model = Invoice
        fields = [
            "id",
            "invoice_number",
            "invoice_date",
            "customer_name",
            "total_amount",
        ]

class TopSellingProductSerializer(serializers.Serializer):

    product__id = serializers.IntegerField()

    product__name = serializers.CharField()

    total_quantity = serializers.IntegerField()


class StockReportSerializer(serializers.ModelSerializer):

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "current_stock",
            "reorder_level",
            "is_low_stock",
        ]