from rest_framework import serializers
from .models import MedicineProfile, ProductBatch, Prescription, PrescriptionItem


class MedicineProfileSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = MedicineProfile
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


class ProductBatchSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)
    is_expired = serializers.BooleanField(read_only=True)

    class Meta:
        model = ProductBatch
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


class PrescriptionItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = PrescriptionItem
        fields = "__all__"
        read_only_fields = [
            "id",
            "prescription",
            "is_active",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]


class PrescriptionSerializer(serializers.ModelSerializer):
    items = PrescriptionItemSerializer(many=True, read_only=True)

    class Meta:
        model = Prescription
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

    def validate_invoice(self, value):
        if value:
            request = self.context.get("request")
            business_id = getattr(request, "business_id", None) if request else None
            if business_id and str(value.business_id) != str(business_id):
                raise serializers.ValidationError("Invoice does not belong to your business.")
        return value
