from rest_framework import serializers

from .models import Purchase, PurchaseItem



class PurchaseSerializer(serializers.ModelSerializer):

    class Meta:
        model = Purchase
        fields = "__all__"
        read_only_fields = [
            "total_amount",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
            "is_active",
        ]

    def validate_purchase_number(self, value):

        if not value.strip():
            raise serializers.ValidationError(
                "Purchase number cannot be empty."
            )

        return value

    def validate_supplier(self, value):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            if value.created_by != request.user:
                raise serializers.ValidationError("You cannot use another user's supplier.")
        return value


class PurchaseItemSerializer(serializers.ModelSerializer):

    class Meta:
        model = PurchaseItem
        fields = "__all__"
        read_only_fields = [
            "subtotal",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
            "is_active",
        ]

    def validate_purchase(self, value):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            if value.created_by != request.user:
                raise serializers.ValidationError("You cannot use another user's purchase.")
        return value

    def validate_product(self, value):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            if value.created_by != request.user:
                raise serializers.ValidationError("You cannot use another user's product.")
        return value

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

        # Purchase is required while creating an item,
        # but cannot be changed while updating an existing item.
        if self.instance:
            extra_kwargs["purchase"] = {
                "read_only": True
            }

        return extra_kwargs