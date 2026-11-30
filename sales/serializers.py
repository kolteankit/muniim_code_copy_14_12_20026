from decimal import Decimal
from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from tenants.serializers import validate_logo_image
from .models import Invoice, InvoiceItem, InvoiceSettings


class InvoiceSettingsSerializer(serializers.ModelSerializer):
    business_name = serializers.CharField(source="business.name", read_only=True)

    class Meta:
        model = InvoiceSettings
        fields = [
            "id",
            "business",
            "business_name",
            "show_logo",
            "logo_position",
            "logo_size",
            "show_business_name",
            "show_address",
            "show_phone",
            "show_email",
            "show_website",
            "show_gstin",
            "invoice_prefix",
            "footer_message",
            "terms_and_conditions",
            "updated_at",
        ]
        read_only_fields = ["id", "business", "business_name", "updated_at"]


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

    def validate_discount_amount(self, value):
        if value < 0:
            raise serializers.ValidationError("Discount amount cannot be negative.")
        return value

    def validate_tax_amount(self, value):
        if value < 0:
            raise serializers.ValidationError("Tax amount cannot be negative.")
        return value

    def validate(self, attrs):
        quantity = attrs.get("quantity", getattr(self.instance, "quantity", 0))
        unit_price = attrs.get("unit_price", getattr(self.instance, "unit_price", Decimal("0.00")))
        discount_amount = attrs.get("discount_amount", getattr(self.instance, "discount_amount", Decimal("0.00")))
        tax_amount = attrs.get("tax_amount", getattr(self.instance, "tax_amount", Decimal("0.00")))

        gross = (quantity * unit_price) + tax_amount
        if discount_amount > gross:
            raise serializers.ValidationError({
                "discount_amount": f"Discount amount ({discount_amount}) cannot exceed the gross line total ({gross})."
            })
        return attrs

    def get_extra_kwargs(self):
        extra_kwargs = super().get_extra_kwargs()
        if self.instance:
            extra_kwargs["invoice"] = {"read_only": True}
        return extra_kwargs


class InvoiceItemInputSerializer(serializers.Serializer):
    product = serializers.UUIDField(help_text="Product UUID")
    quantity = serializers.IntegerField(min_value=1, help_text="Quantity to purchase (must be > 0)")
    unit_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.00"), help_text="Selling price per unit")
    discount_amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, default=Decimal("0.00"), min_value=Decimal("0.00"))
    tax_amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, default=Decimal("0.00"), min_value=Decimal("0.00"))
    batch = serializers.UUIDField(required=False, allow_null=True, default=None, help_text="Optional batch UUID for batch-tracked items")

    def validate(self, attrs):
        quantity = attrs.get("quantity", 0)
        unit_price = attrs.get("unit_price", Decimal("0.00"))
        discount_amount = attrs.get("discount_amount", Decimal("0.00"))
        tax_amount = attrs.get("tax_amount", Decimal("0.00"))

        gross = (quantity * unit_price) + tax_amount
        if discount_amount > gross:
            raise serializers.ValidationError({
                "discount_amount": f"Discount amount ({discount_amount}) cannot exceed the gross line total ({gross})."
            })
        return attrs


class InvoiceSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)
    items = InvoiceItemInputSerializer(many=True, required=False)
    effective_logo_url = serializers.SerializerMethodField()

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

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        if hasattr(instance, "items"):
            active_items = [item for item in instance.items.all() if item.is_active]
            ret["items"] = InvoiceItemSerializer(active_items, many=True, context=self.context).data
        else:
            ret["items"] = []
        return ret

    @extend_schema_field(serializers.URLField(allow_null=True))
    def get_effective_logo_url(self, obj):
        if obj.logo_source == "NONE":
            return None
        if obj.logo_source == "CUSTOM" and obj.custom_logo:
            return obj.custom_logo.url
        if obj.business and obj.business.logo_url:
            return obj.business.logo_url
        if obj.business and obj.business.logo:
            return obj.business.logo.url
        return None

    def validate_custom_logo(self, value):
        if value:
            validate_logo_image(value)
        return value

    def validate_location(self, value):
        request = self.context.get("request")
        if request and hasattr(request, "business_id") and request.business_id:
            if str(value.business_id) != str(request.business_id):
                raise serializers.ValidationError("Location does not belong to this business.")
        if not value.is_active:
            raise serializers.ValidationError("Selected location is inactive.")
        return value

    def validate_customer(self, value):
        if value:
            request = self.context.get("request")
            if request and hasattr(request, "business_id") and request.business_id:
                if str(value.business_id) != str(request.business_id):
                    raise serializers.ValidationError("Customer does not belong to this business.")
            if not value.is_active:
                raise serializers.ValidationError("Selected customer is inactive.")
        return value