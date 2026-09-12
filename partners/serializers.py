from rest_framework import serializers
from .models import Customer, Supplier


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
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
        extra_kwargs = {
            "customer_code": {"required": False},
        }

    def validate_phone(self, value):
        if value:
            digits = "".join(filter(str.isdigit, value))
            if len(digits) < 7:
                raise serializers.ValidationError("Phone number must have at least 7 digits.")
        return value


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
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
        extra_kwargs = {
            "supplier_code": {"required": False},
        }

    def validate_phone(self, value):
        if value:
            digits = "".join(filter(str.isdigit, value))
            if len(digits) < 7:
                raise serializers.ValidationError("Phone number must have at least 7 digits.")
        return value