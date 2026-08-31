from rest_framework import serializers
from .models import Category, Unit, Product


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = '__all__'
        read_only_fields = ['is_active', 'created_by', 'updated_by']

    def validate_name(self, value):
        qs = Category.objects.filter(name=value, is_active=True)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)   
        if qs.exists():
            raise serializers.ValidationError("A category with this name already exists.")
        return value


class UnitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Unit
        fields = '__all__'
        read_only_fields = ['is_active', 'created_by', 'updated_by']


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    unit_symbol = serializers.CharField(source='unit.symbol', read_only=True)
    is_low_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Product
        fields = '__all__'
        read_only_fields = ['current_stock','is_active', 'created_by', 'updated_by']

    def validate_category(self, value):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            if value.created_by != request.user:
                raise serializers.ValidationError("You cannot use another user's category.")
        return value

    def validate_unit(self, value):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            if value.created_by != request.user:
                raise serializers.ValidationError("You cannot use another user's unit.")
        return value