from django.db import transaction
from rest_framework import serializers
from .models import Batch, StockBalance, StockMovement, StockMovementType
from .services import record_stock_movement
from catalog.models import Product
from tenants.models import Location


class BatchSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)
    is_expired = serializers.BooleanField(read_only=True)
    current_quantity = serializers.IntegerField(required=False)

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

    @transaction.atomic
    def create(self, validated_data):
        initial_quantity = validated_data.get("initial_quantity", 0)
        current_quantity = validated_data.get("current_quantity", initial_quantity)
        validated_data["initial_quantity"] = initial_quantity

        if current_quantity > 0:
            # Save batch with current_quantity = 0 so record_stock_movement cleanly increments both Batch and StockBalance
            validated_data["current_quantity"] = 0
            batch = super().create(validated_data)

            request = self.context.get("request")
            user = (
                validated_data.get("created_by")
                or (request.user if request and hasattr(request, "user") and request.user.is_authenticated else None)
            )

            record_stock_movement(
                business_id=batch.business_id,
                location_id=batch.location_id,
                product_id=batch.product_id,
                quantity=current_quantity,
                movement_type=StockMovementType.ADJUSTMENT_IN,
                source_type="BATCH_CREATION",
                source_id=batch.id,
                user=user,
                batch_id=batch.id,
                reason=f"Opening stock for batch {batch.batch_number}",
            )
            batch.refresh_from_db()
            return batch
        else:
            validated_data["current_quantity"] = 0
            return super().create(validated_data)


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