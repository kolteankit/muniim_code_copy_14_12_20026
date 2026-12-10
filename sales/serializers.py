from decimal import Decimal
from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from tenants.serializers import validate_logo_image
from .models import DiscountType, Invoice, InvoiceItem, InvoiceSettings, InvoiceTax, Tax


class TaxSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tax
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

    def validate_name(self, value):
        cleaned = (value or "").strip()
        if not cleaned:
            raise serializers.ValidationError("Tax name cannot be empty.")
        return cleaned

    def validate_rate(self, value):
        if value < Decimal("0.00") or value > Decimal("100.00"):
            raise serializers.ValidationError("Tax percentage must be between 0 and 100.")
        return value

    def validate(self, attrs):
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else getattr(self.instance, "business_id", None)
        name = attrs.get("name", getattr(self.instance, "name", None))
        rate = attrs.get("rate", getattr(self.instance, "rate", None))

        if business_id and name is not None and rate is not None:
            qs = Tax.objects.filter(
                business_id=business_id,
                name__iexact=name,
                rate=rate,
                is_active=True,
            )
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    "An active tax with this name and rate already exists in this business."
                )
        return attrs


class InvoiceTaxSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceTax
        fields = ["id", "tax", "name", "rate", "amount"]
        read_only_fields = fields


class InvoiceTaxInputSerializer(serializers.Serializer):
    tax = serializers.UUIDField(
        required=False,
        allow_null=True,
        default=None,
        help_text="Optional saved Tax preset UUID",
    )
    name = serializers.CharField(
        max_length=50,
        required=False,
        allow_blank=True,
        allow_null=True,
        help_text="Tax name (e.g. CGST, SGST, IGST)",
    )
    rate = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("0.00"),
        max_value=Decimal("100.00"),
        help_text="Tax percentage (e.g. 2.50, 3.00)",
    )

    def validate(self, attrs):
        tax_id = attrs.get("tax")
        raw_name = (attrs.get("name") or "").strip()
        rate = attrs.get("rate")

        if tax_id:
            request = self.context.get("request")
            qs = Tax.objects.filter(id=tax_id, is_active=True)
            if request and hasattr(request, "business_id") and request.business_id:
                qs = qs.filter(business_id=request.business_id)
            tax_obj = qs.first()
            if not tax_obj:
                raise serializers.ValidationError(
                    {"tax": "Tax does not exist or does not belong to this business."}
                )
            attrs["name"] = raw_name or tax_obj.name
            attrs["rate"] = rate if rate is not None else tax_obj.rate
        else:
            if not raw_name:
                raise serializers.ValidationError(
                    {"name": "Tax name is required when no saved tax is selected."}
                )
            if rate is None:
                raise serializers.ValidationError(
                    {"rate": "Tax percentage rate is required when no saved tax is selected."}
                )
            attrs["name"] = raw_name

        return attrs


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
    taxes = InvoiceTaxInputSerializer(many=True, required=False)
    discount_type = serializers.ChoiceField(
        choices=DiscountType.choices,
        required=False,
        allow_null=True,
    )
    discount_value = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("0.00"),
    )
    taxable_amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )
    effective_logo_url = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = "__all__"
        read_only_fields = [
            "id",
            "invoice_number",
            "subtotal",
            "discount_amount",
            "taxable_amount",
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

        if hasattr(instance, "taxes"):
            active_taxes = [tax for tax in instance.taxes.all() if tax.is_active]
            ret["taxes"] = InvoiceTaxSerializer(active_taxes, many=True, context=self.context).data
        else:
            ret["taxes"] = []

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

    def validate_discount_type(self, value):
        if not value:
            return DiscountType.FLAT
        return value

    def validate_discount_value(self, value):
        if value is None:
            return Decimal("0.00")
        if value < Decimal("0.00"):
            raise serializers.ValidationError("Discount value cannot be negative.")
        return value

    def validate_taxes(self, value):
        seen_names = set()
        for tax_entry in value:
            name = (tax_entry.get("name") or "").strip()
            key = name.lower()
            if key in seen_names:
                raise serializers.ValidationError(
                    f"Duplicate tax '{name}' on the same invoice is not allowed."
                )
            seen_names.add(key)
        return value

    def validate(self, attrs):
        discount_type = attrs.get(
            "discount_type",
            getattr(self.instance, "discount_type", DiscountType.FLAT),
        )
        discount_value = attrs.get(
            "discount_value",
            getattr(self.instance, "discount_value", Decimal("0.00")),
        )

        if discount_type == DiscountType.PERCENTAGE and discount_value > Decimal("100.00"):
            raise serializers.ValidationError({
                "discount_value": "Discount percentage cannot exceed 100%."
            })

        if discount_type == DiscountType.FLAT:
            if self.instance is None:
                items = attrs.get("items") or []
                if items:
                    net_items = sum(
                        max(
                            Decimal("0.00"),
                            (Decimal(item["quantity"]) * item["unit_price"])
                            - item.get("discount_amount", Decimal("0.00")),
                        )
                        for item in items
                    )
                    if discount_value > net_items:
                        raise serializers.ValidationError({
                            "discount_value": f"Flat discount ({discount_value}) cannot exceed invoice subtotal ({net_items})."
                        })
            else:
                active_items = list(self.instance.items.filter(is_active=True))
                if active_items:
                    net_items = sum(
                        max(
                            Decimal("0.00"),
                            (Decimal(item.quantity) * item.unit_price) - item.discount_amount,
                        )
                        for item in active_items
                    )
                    if discount_value > net_items:
                        raise serializers.ValidationError({
                            "discount_value": f"Flat discount ({discount_value}) cannot exceed invoice subtotal ({net_items})."
                        })

        return attrs