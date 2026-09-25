from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from .models import Purchase, PurchaseItem, PurchaseStatus


class PurchaseItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)

    class Meta:
        model = PurchaseItem
        fields = "__all__"
        read_only_fields = [
            "id",
            "line_total",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
            "is_active",
        ]

    def validate_purchase(self, value):
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None
        if business_id and str(value.business_id) != str(business_id):
            raise serializers.ValidationError("Purchase does not belong to your business.")
        if not value.is_active or value.status == PurchaseStatus.CANCELLED:
            raise serializers.ValidationError("Cannot add items to an inactive or cancelled purchase.")
        return value

    def validate_product(self, value):
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None
        if business_id and str(value.business_id) != str(business_id):
            raise serializers.ValidationError("Product does not belong to your business.")
        return value

    def validate_batch(self, value):
        if value:
            request = self.context.get("request")
            business_id = getattr(request, "business_id", None) if request else None
            if business_id and str(value.business_id) != str(business_id):
                raise serializers.ValidationError("Batch does not belong to your business.")
        return value

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError("Quantity must be greater than zero.")
        return value

    def validate_unit_price(self, value):
        if value < 0:
            raise serializers.ValidationError("Unit price cannot be negative.")
        return value


class PurchaseSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)
    items = serializers.SerializerMethodField()

    class Meta:
        model = Purchase
        fields = "__all__"
        read_only_fields = [
            "id",
            "purchase_number",
            "business",
            "subtotal",
            "discount_amount",
            "tax_amount",
            "total_amount",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
            "is_active",
        ]

    @extend_schema_field(PurchaseItemSerializer(many=True))
    def get_items(self, obj):
        if hasattr(obj, "items"):
            items = [item for item in obj.items.all() if item.is_active]
            return PurchaseItemSerializer(items, many=True, context=self.context).data
        return []

    def validate_location(self, value):
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None
        if business_id and str(value.business_id) != str(business_id):
            raise serializers.ValidationError("Location does not belong to your business.")
        return value

    def validate_supplier(self, value):
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None
        if business_id and str(value.business_id) != str(business_id):
            raise serializers.ValidationError("Supplier does not belong to your business.")
        return value