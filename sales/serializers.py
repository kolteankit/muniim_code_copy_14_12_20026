from rest_framework import serializers

from .models import Invoice, InvoiceItem


class InvoiceSerializer(serializers.ModelSerializer):

    class Meta:
        model = Invoice
        fields = "__all__"
        AUDIT_READ_ONLY_FIELDS = [
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
            "is_active",
        ]
        read_only_fields = ["total_amount", *AUDIT_READ_ONLY_FIELDS]

    def validate_total_amount(self, value):
        if value < 0:
            raise serializers.ValidationError(
                "Total amount cannot be negative."
            )
        return value


class InvoiceItemSerializer(serializers.ModelSerializer):

    class Meta:
        model = InvoiceItem
        fields = "__all__"
        AUDIT_READ_ONLY_FIELDS = [
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
            "is_active",
        ]
        read_only_fields = ["subtotal", *AUDIT_READ_ONLY_FIELDS]

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                "Quantity must be greater than zero."
            )
        return value

    def validate_unit_price(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                "Unit price must be greater than zero."
            )
        return value

    def validate_subtotal(self, value):
        if value < 0:
            raise serializers.ValidationError(
                "Subtotal cannot be negative."
            )
        return value


    def get_extra_kwargs(self):
        extra_kwargs = super().get_extra_kwargs()

        if self.instance:
            extra_kwargs["invoice"] = {
                "read_only": True
            }

        return extra_kwargs