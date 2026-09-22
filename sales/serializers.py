from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from .models import Invoice, InvoiceItem


class InvoiceItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)

    class Meta:
        model = InvoiceItem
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

    def validate_invoice(self, value):
        request = self.context.get("request")
        if request and hasattr(request, "business_id") and request.business_id:
            if str(value.business_id) != str(request.business_id):
                raise serializers.ValidationError("Invoice does not belong to this business.")
        return value

    def validate_product(self, value):
        request = self.context.get("request")
        if request and hasattr(request, "business_id") and request.business_id:
            if str(value.business_id) != str(request.business_id):
                raise serializers.ValidationError("Product does not belong to this business.")
        return value

    def validate_batch(self, value):
        if value:
            request = self.context.get("request")
            if request and hasattr(request, "business_id") and request.business_id:
                if str(value.business_id) != str(request.business_id):
                    raise serializers.ValidationError("Batch does not belong to this business.")
        return value

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError("Quantity must be greater than zero.")
        return value

    def validate_unit_price(self, value):
        if value < 0:
            raise serializers.ValidationError("Unit price cannot be negative.")
        return value

    def get_extra_kwargs(self):
        extra_kwargs = super().get_extra_kwargs()
        if self.instance:
            extra_kwargs["invoice"] = {"read_only": True}
        return extra_kwargs


class InvoiceSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)
    items = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = "__all__"
        read_only_fields = [
            "id",
            "invoice_number",
            "subtotal",
            "discount_amount",
            "tax_amount",
            "total_amount",
            "business",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
            "is_active",
        ]

    @extend_schema_field(InvoiceItemSerializer(many=True))
    def get_items(self, obj):
        if hasattr(obj, "items"):
            items = [item for item in obj.items.all() if item.is_active]
            return InvoiceItemSerializer(items, many=True, context=self.context).data
        return []

    def validate_location(self, value):
        request = self.context.get("request")
        if request and hasattr(request, "business_id") and request.business_id:
            if str(value.business_id) != str(request.business_id):
                raise serializers.ValidationError("Location does not belong to this business.")
        return value

    def validate_customer(self, value):
        if value:
            request = self.context.get("request")
            if request and hasattr(request, "business_id") and request.business_id:
                if str(value.business_id) != str(request.business_id):
                    raise serializers.ValidationError("Customer does not belong to this business.")
        return value