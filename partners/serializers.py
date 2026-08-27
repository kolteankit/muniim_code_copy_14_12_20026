from rest_framework import serializers
from .models import Customer, Supplier


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = "__all__"
        read_only_fields = [
            "id",
            "created_by",
            "is_active",
            "created_at",
            "updated_at",
        ]

    def validate_phone(self, value):
        if not value.isdigit():
            raise serializers.ValidationError(
                "Phone number should contain only digits."
            )

        if len(value) != 10:
            raise serializers.ValidationError(
                "Phone number must be exactly 10 digits."
            )

        return value

    def validate_gst_number(self, value):
        if len(value) != 15:
            raise serializers.ValidationError(
                "GST Number must be 15 characters."
            )

        return value


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = "__all__"
        read_only_fields = [
            "id",
            "created_by",
            "is_active",
            "created_at",
            "updated_at",
        ]

    def validate_phone(self, value):
        if not value.isdigit():
            raise serializers.ValidationError(
                "Phone number should contain only digits."
            )

        if len(value) != 10:
            raise serializers.ValidationError(
                "Phone number must be exactly 10 digits."
            )

        return value

    def validate_gst_number(self, value):
        if len(value) != 15:
            raise serializers.ValidationError(
                "GST Number must be 15 characters."
            )

        return value