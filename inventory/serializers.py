from rest_framework import serializers
from .models import StockTransaction
from catalog.models import Product


class StockMovementSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    remarks = serializers.CharField(required=False, allow_blank=True, default='')

    def validate_product_id(self, value):
        if not Product.objects.filter(id=value, is_active=True).exists():
            raise serializers.ValidationError("Product does not exist or is inactive.")
        return value

class StockTransactionSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)

    class Meta:
        model = StockTransaction
        fields = '__all__'


class ProductStockSerializer(serializers.ModelSerializer):
    is_low_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Product
        fields = ['id', 'name', 'sku', 'current_stock', 'reorder_level', 'is_low_stock']


class StockHistorySerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    product_sku = serializers.CharField(source='product.sku', read_only=True)

    class Meta:
        model = StockTransaction
        fields = [
            'id', 'product', 'product_name', 'product_sku',
            'transaction_type', 'quantity', 'reference_type', 'reference_id',
            'opening_stock', 'closing_stock', 'remarks', 'transaction_date'
        ]


class StockAdjustmentSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    new_stock = serializers.IntegerField(min_value=0)
    remarks = serializers.CharField(
        required=False,
        allow_blank=True,
        default="Manual adjustment"
    )