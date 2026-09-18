from rest_framework import serializers
from .models import Category, Unit, Product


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