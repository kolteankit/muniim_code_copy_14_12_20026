from rest_framework import serializers
from .models import Batch, StockBalance, StockMovement
from catalog.models import Product
from tenants.models import Location


class BatchSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)
    is_expired = serializers.BooleanField(read_only=True)

    class Meta:
        model = Batch
        fields = "__all__"
        read_only_fields = [
            "id",
            "business",
            "is_active",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]

    def validate_product(self, value):
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None
        if business_id and str(value.business_id) != str(business_id):
            raise serializers.ValidationError("Product does not belong to your business.")
        return value

    def validate_location(self, value):
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None
        if business_id and str(value.business_id) != str(business_id):
            raise serializers.ValidationError("Location does not belong to your business.")
        return value


class StockBalanceSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)
    available_quantity = serializers.IntegerField(read_only=True)

    class Meta:
        model = StockBalance
        fields = [
            "id",
            "business",
            "location",
            "location_name",
            "product",
            "product_name",
            "product_sku",
            "quantity",
            "reserved_quantity",
            "available_quantity",
            "updated_at",
        ]
        read_only_fields = fields


class StockMovementSerializer(serializers.Serializer):
    location_id = serializers.UUIDField()
    product_id = serializers.UUIDField()
    batch_id = serializers.UUIDField(required=False, allow_null=True)
    quantity = serializers.IntegerField(min_value=1)
    remarks = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None
        if not business_id:
            raise serializers.ValidationError("Business context is required.")

        if not Location.objects.filter(id=attrs["location_id"], business_id=business_id, is_active=True).exists():
            raise serializers.ValidationError({"location_id": "Location does not belong to your business."})

        if not Product.objects.filter(id=attrs["product_id"], business_id=business_id, is_active=True).exists():
            raise serializers.ValidationError({"product_id": "Product does not belong to your business."})

        batch_id = attrs.get("batch_id")
        if batch_id and not Batch.objects.filter(id=batch_id, business_id=business_id, location_id=attrs["location_id"], product_id=attrs["product_id"], is_active=True).exists():
            raise serializers.ValidationError({"batch_id": "Batch does not exist at this location for the specified product."})

        return attrs


class StockAdjustmentSerializer(serializers.Serializer):
    location_id = serializers.UUIDField()
    product_id = serializers.UUIDField()
    new_stock = serializers.IntegerField(min_value=0)
    remarks = serializers.CharField(
        required=False,
        allow_blank=True,
        default="Manual adjustment"
    )

    def validate(self, attrs):
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None
        if not business_id:
            raise serializers.ValidationError("Business context is required.")

        if not Location.objects.filter(id=attrs["location_id"], business_id=business_id, is_active=True).exists():
            raise serializers.ValidationError({"location_id": "Location does not belong to your business."})

        if not Product.objects.filter(id=attrs["product_id"], business_id=business_id, is_active=True).exists():
            raise serializers.ValidationError({"product_id": "Product does not belong to your business."})

        return attrs


class StockHistorySerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)

    class Meta:
        model = StockMovement
        fields = [
            "id",
            "business",
            "location",
            "location_name",
            "product",
            "product_name",
            "product_sku",
            "batch",
            "batch_number",
            "movement_type",
            "quantity",
            "before_quantity",
            "after_quantity",
            "source_type",
            "source_id",
            "reason",
            "created_at",
        ]
        read_only_fields = fields