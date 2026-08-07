from rest_framework import serializers

from .models import Purchase, PurchaseItem



class PurchaseSerializer(serializers.ModelSerializer):

    class Meta:
        model = Purchase
        fields = "__all__"
        read_only_fields = ["total_amount"]

    def validate_purchase_number(self, value):

        if not value.strip():
            raise serializers.ValidationError(
                "Purchase number cannot be empty."
            )

        return value


class PurchaseItemSerializer(serializers.ModelSerializer):

    class Meta:
        model = PurchaseItem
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
