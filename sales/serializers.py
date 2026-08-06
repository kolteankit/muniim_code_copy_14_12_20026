from rest_framework import serializers

from .models import Invoice, InvoiceItem


class InvoiceSerializer(serializers.ModelSerializer):

    class Meta:
        model = Invoice
        fields = "__all__"
        read_only_fields = ["total_amount"]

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
        read_only_fields = ["subtotal"]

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