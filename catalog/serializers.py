from django.db import transaction
from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from .models import Category, Unit, Product, ProductTrackingType
from .services import ProductService
from tenants.models import Location


class InitialStockSerializer(serializers.Serializer):
    location = serializers.UUIDField(required=True)
    quantity = serializers.IntegerField(min_value=1, required=True)
    expiry_date = serializers.DateField(required=False, allow_null=True)
    batch_number = serializers.CharField(max_length=50, required=False, allow_blank=True)
    manufacture_date = serializers.DateField(required=False, allow_null=True)
    purchase_price = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    selling_price = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    mrp = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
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
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None
        qs = Category.objects.filter(name=value, is_active=True)
        if business_id:
            qs = qs.filter(business_id=business_id)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A category with this name already exists in this business.")
        return value


class UnitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Unit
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

    def validate_short_name(self, value):
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None
        qs = Unit.objects.filter(short_name=value, is_active=True)
        if business_id:
            qs = qs.filter(business_id=business_id)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A unit with this short name already exists in this business.")
        return value


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    unit_name = serializers.CharField(source="unit.name", read_only=True)
    unit_short_name = serializers.CharField(source="unit.short_name", read_only=True)
    current_stock = serializers.IntegerField(read_only=True, default=0)
    is_low_stock = serializers.BooleanField(read_only=True)
    stock_status = serializers.CharField(read_only=True)
    initial_stock = InitialStockSerializer(write_only=True, required=False, allow_null=True)
    initial_stock_created = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Product
        fields = "__all__"
        read_only_fields = [
            "id",
            "business",
            "is_active",
            "current_stock",
            "is_low_stock",
            "stock_status",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]

    @extend_schema_field(serializers.DictField(allow_null=True))
    def get_initial_stock_created(self, obj):
        return getattr(obj, "_initial_stock_created", None)

    def validate_category(self, value):
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None
        if business_id and str(value.business_id) != str(business_id):
            raise serializers.ValidationError("Selected category does not belong to your business.")
        return value

    def validate_unit(self, value):
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None
        if business_id and str(value.business_id) != str(business_id):
            raise serializers.ValidationError("Selected unit does not belong to your business.")
        return value

    def validate_sku(self, value):
        if not value:
            return value
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None
        qs = Product.objects.filter(sku=value, is_active=True)
        if business_id:
            qs = qs.filter(business_id=business_id)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A product with this SKU already exists in this business.")
        return value

    def validate_barcode(self, value):
        if not value:
            return None
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None
        qs = Product.objects.filter(barcode=value, is_active=True)
        if business_id:
            qs = qs.filter(business_id=business_id)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A product with this barcode already exists in this business.")
        return value

    def validate(self, attrs):
        initial_stock = attrs.get("initial_stock")
        if initial_stock:
            tracking_type = attrs.get(
                "tracking_type",
                self.instance.tracking_type if self.instance else ProductTrackingType.STANDARD,
            )

            if tracking_type == ProductTrackingType.SERIAL:
                raise serializers.ValidationError(
                    {"initial_stock": "Initial stock creation is not supported for SERIAL tracked products. Serial-tracked products must be stocked individually."}
                )

            if tracking_type == ProductTrackingType.STANDARD and initial_stock.get("expiry_date"):
                raise serializers.ValidationError(
                    {"initial_stock": {"expiry_date": "Expiry date cannot be specified for STANDARD tracking products."}}
                )

            if tracking_type == ProductTrackingType.BATCH_EXPIRY and not initial_stock.get("expiry_date"):
                raise serializers.ValidationError(
                    {"initial_stock": {"expiry_date": "Expiry date is required for BATCH_EXPIRY tracking products."}}
                )

            request = self.context.get("request")
            business_id = getattr(request, "business_id", None) if request else None
            if business_id:
                location_id = initial_stock.get("location")
                if not Location.objects.filter(id=location_id, business_id=business_id, is_active=True).exists():
                    raise serializers.ValidationError(
                        {"initial_stock": {"location": "Location does not belong to your business."}}
                    )

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        initial_stock_data = validated_data.pop("initial_stock", None)
        product = super().create(validated_data)

        if initial_stock_data:
            request = self.context.get("request")
            user = (
                validated_data.get("created_by")
                or (request.user if request and hasattr(request, "user") and request.user.is_authenticated else None)
            )
            snapshot = ProductService.seed_initial_stock(
                product=product,
                initial_stock_data=initial_stock_data,
                user=user,
            )
            product._initial_stock_created = snapshot

        return product