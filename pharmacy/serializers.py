import datetime
from decimal import Decimal
from django.db import transaction
from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field

from catalog.models import Product, ProductTrackingType, Category, Unit
from tenants.models import Location
from inventory.models import Batch, StockMovementType
from inventory.services import record_stock_movement
from inventory.serializers import BatchSerializer
from core.utils import generate_sequential_code
from .models import MedicineProfile, ProductBatch, Prescription, PrescriptionItem, ScheduleType


class MedicineBatchInputSerializer(serializers.Serializer):
    batch_number = serializers.CharField(max_length=50, required=False, allow_blank=True)
    manufacture_date = serializers.DateField(required=False, allow_null=True)
    expiry_date = serializers.DateField(required=False, allow_null=True)
    quantity = serializers.IntegerField(min_value=1, required=False, default=0)
    initial_quantity = serializers.IntegerField(min_value=1, required=False, default=0)
    location = serializers.UUIDField(required=False, allow_null=True)
    purchase_price = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    selling_price = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    mrp = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)


class MedicineProfileSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_tracking_type = serializers.CharField(source="product.tracking_type", read_only=True)
    current_stock = serializers.IntegerField(source="product.current_stock", read_only=True)

    # Allow linking to existing product OR creating product inline
    product = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all(),
        required=False,
        allow_null=True,
    )

    # Inline Product Creation Fields
    name = serializers.CharField(max_length=150, required=False, write_only=True)
    sku = serializers.CharField(max_length=50, required=False, allow_blank=True, write_only=True)
    barcode = serializers.CharField(max_length=50, required=False, allow_blank=True, allow_null=True, write_only=True)
    category = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(),
        required=False,
        allow_null=True,
        write_only=True,
    )
    unit = serializers.PrimaryKeyRelatedField(
        queryset=Unit.objects.all(),
        required=False,
        allow_null=True,
        write_only=True,
    )
    purchase_price = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, write_only=True)
    selling_price = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, write_only=True)
    mrp = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, default=Decimal("0.00"), write_only=True)
    reorder_level = serializers.IntegerField(required=False, default=10, write_only=True)

    # Inline Batch Fields (nested or top-level)
    batch = MedicineBatchInputSerializer(required=False, allow_null=True, write_only=True)
    batch_number = serializers.CharField(max_length=50, required=False, allow_blank=True, write_only=True)
    manufacture_date = serializers.DateField(required=False, allow_null=True, write_only=True)
    expiry_date = serializers.DateField(required=False, allow_null=True, write_only=True)
    quantity = serializers.IntegerField(required=False, write_only=True, min_value=1)
    location = serializers.UUIDField(required=False, allow_null=True, write_only=True)

    initial_batch_created = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = MedicineProfile
        fields = [
            "id",
            "business",
            "product",
            "product_name",
            "product_sku",
            "product_tracking_type",
            "current_stock",
            "dosage_form",
            "strength",
            "composition",
            "schedule_type",
            "requires_prescription",
            "storage_temperature",
            "name",
            "sku",
            "barcode",
            "category",
            "unit",
            "purchase_price",
            "selling_price",
            "mrp",
            "reorder_level",
            "batch",
            "batch_number",
            "manufacture_date",
            "expiry_date",
            "quantity",
            "location",
            "initial_batch_created",
            "is_active",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "business",
            "product_name",
            "product_sku",
            "product_tracking_type",
            "current_stock",
            "initial_batch_created",
            "is_active",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]

    @extend_schema_field(serializers.DictField(allow_null=True))
    def get_initial_batch_created(self, obj):
        return getattr(obj, "_initial_batch_created", None)

    def validate(self, attrs):
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None

        product = attrs.get("product")
        name = attrs.get("name")

        # 1. Product Resolution
        if not product and not self.instance:
            if not name:
                raise serializers.ValidationError({"product": "Either an existing product or a product 'name' must be provided."})
            if not attrs.get("category"):
                raise serializers.ValidationError({"category": "Category is required when creating a new medicine."})
            if not attrs.get("unit"):
                raise serializers.ValidationError({"unit": "Unit is required when creating a new medicine."})
            if attrs.get("purchase_price") is None:
                raise serializers.ValidationError({"purchase_price": "Purchase price is required when creating a new medicine."})
            if attrs.get("selling_price") is None:
                raise serializers.ValidationError({"selling_price": "Selling price is required when creating a new medicine."})

            if business_id:
                if str(attrs["category"].business_id) != str(business_id):
                    raise serializers.ValidationError({"category": "Selected category does not belong to your business."})
                if str(attrs["unit"].business_id) != str(business_id):
                    raise serializers.ValidationError({"unit": "Selected unit does not belong to your business."})
        elif product:
            if business_id and str(product.business_id) != str(business_id):
                raise serializers.ValidationError({"product": "Product does not belong to your business."})

        # 2. Extract and Validate Batch Details (if supplied)
        batch_dict = attrs.get("batch") or {}
        batch_number = attrs.get("batch_number") or batch_dict.get("batch_number")
        mfg_date = attrs.get("manufacture_date") or batch_dict.get("manufacture_date")
        exp_date = attrs.get("expiry_date") or batch_dict.get("expiry_date")
        qty = attrs.get("quantity") or batch_dict.get("quantity") or batch_dict.get("initial_quantity", 0)

        today = datetime.date.today()
        has_batch_data = bool(batch_number or exp_date or mfg_date or qty)

        if has_batch_data:
            if not exp_date:
                raise serializers.ValidationError({"expiry_date": "Expiry date is required when adding batch stock."})
            if exp_date <= today:
                raise serializers.ValidationError({"expiry_date": "Expiry date must be in the future."})
            if mfg_date:
                if mfg_date > today:
                    raise serializers.ValidationError({"manufacture_date": "Manufacturing date cannot be in the future."})
                if mfg_date >= exp_date:
                    raise serializers.ValidationError({"manufacture_date": "Manufacturing date must be before expiry date."})

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None
        user = getattr(request, "user", None) if request and hasattr(request, "user") and request.user.is_authenticated else None

        # Extract product creation fields
        product = validated_data.pop("product", None)
        name = validated_data.pop("name", None)
        sku = validated_data.pop("sku", None)
        barcode = validated_data.pop("barcode", None)
        category = validated_data.pop("category", None)
        unit = validated_data.pop("unit", None)
        purchase_price = validated_data.pop("purchase_price", None)
        selling_price = validated_data.pop("selling_price", None)
        mrp = validated_data.pop("mrp", Decimal("0.00"))
        reorder_level = validated_data.pop("reorder_level", 10)

        # Extract batch fields
        batch_dict = validated_data.pop("batch", None) or {}
        batch_number = validated_data.pop("batch_number", None) or batch_dict.get("batch_number")
        mfg_date = validated_data.pop("manufacture_date", None) or batch_dict.get("manufacture_date")
        exp_date = validated_data.pop("expiry_date", None) or batch_dict.get("expiry_date")
        qty = validated_data.pop("quantity", None) or batch_dict.get("quantity") or batch_dict.get("initial_quantity", 0)
        loc_id = validated_data.pop("location", None) or batch_dict.get("location")
        batch_purchase_price = batch_dict.get("purchase_price")
        batch_selling_price = batch_dict.get("selling_price")
        batch_mrp = batch_dict.get("mrp")

        # 1. Create Product if not provided
        if not product:
            product = Product.objects.create(
                business_id=business_id,
                name=name,
                sku=sku or "",
                barcode=barcode or None,
                category=category,
                unit=unit,
                purchase_price=purchase_price,
                selling_price=selling_price,
                mrp=mrp,
                reorder_level=reorder_level,
                tracking_type=ProductTrackingType.BATCH_EXPIRY,
                created_by=user,
                is_active=True,
            )

        validated_data["product"] = product
        medicine_profile = super().create(validated_data)

        # 2. Create Initial Batch if batch details are provided
        if exp_date:
            location = None
            if loc_id:
                location = Location.objects.filter(id=loc_id, business_id=business_id, is_active=True).first()
            if not location and business_id:
                location = Location.objects.filter(
                    business_id=business_id, is_default=True, is_active=True
                ).first() or Location.objects.filter(
                    business_id=business_id, is_active=True
                ).first()

            if not location:
                raise serializers.ValidationError({"location": "No active location found to assign batch stock."})

            if not batch_number:
                batch_number = generate_sequential_code(Batch, "batch_number", "BAT")

            cost_price = batch_purchase_price if batch_purchase_price is not None else product.purchase_price
            sell_price = batch_selling_price if batch_selling_price is not None else product.selling_price
            max_retail = batch_mrp if batch_mrp is not None else product.mrp

            batch = Batch.objects.create(
                business_id=business_id,
                location=location,
                product=product,
                batch_number=batch_number,
                manufacture_date=mfg_date,
                expiry_date=exp_date,
                purchase_price=cost_price,
                selling_price=sell_price,
                mrp=max_retail,
                initial_quantity=qty,
                current_quantity=0,
                created_by=user,
                is_active=True,
            )

            if qty > 0:
                record_stock_movement(
                    business_id=business_id,
                    location_id=location.id,
                    product_id=product.id,
                    quantity=qty,
                    movement_type=StockMovementType.ADJUSTMENT_IN,
                    source_type="BATCH_CREATION",
                    source_id=batch.id,
                    user=user,
                    batch_id=batch.id,
                    reason=f"Opening stock for batch {batch.batch_number}",
                )
                batch.refresh_from_db()

            medicine_profile._initial_batch_created = {
                "id": str(batch.id),
                "batch_number": batch.batch_number,
                "manufacture_date": str(batch.manufacture_date) if batch.manufacture_date else None,
                "expiry_date": str(batch.expiry_date),
                "quantity": batch.current_quantity,
                "location_id": str(location.id),
                "location_name": location.name,
            }

        return medicine_profile


class ProductBatchSerializer(BatchSerializer):
    quantity = serializers.IntegerField(required=False, write_only=True, min_value=1)
    days_remaining = serializers.SerializerMethodField(read_only=True)

    class Meta(BatchSerializer.Meta):
        model = ProductBatch
        extra_kwargs = {
            "batch_number": {"required": False, "allow_blank": True},
            "location": {"required": False},
            "purchase_price": {"required": False},
            "selling_price": {"required": False},
            "mrp": {"required": False},
            "initial_quantity": {"required": False},
            "current_quantity": {"required": False},
            "manufacture_date": {"required": False, "allow_null": True},
        }

    def validate(self, attrs):
        request = self.context.get("request")
        business_id = getattr(request, "business_id", None) if request else None

        product = attrs.get("product")
        if not product and self.instance:
            product = self.instance.product

        # Location fallback to default active location
        location = attrs.get("location")
        if not location and not self.instance:
            if business_id:
                location = Location.objects.filter(
                    business_id=business_id, is_default=True, is_active=True
                ).first() or Location.objects.filter(
                    business_id=business_id, is_active=True
                ).first()
                if location:
                    attrs["location"] = location
                else:
                    raise serializers.ValidationError({"location": "No active location found for this business."})
            else:
                raise serializers.ValidationError({"location": "Location is required."})

        # Price fallback from product
        if product:
            if attrs.get("purchase_price") is None and (not self.instance or not self.instance.purchase_price):
                attrs["purchase_price"] = product.purchase_price
            if attrs.get("selling_price") is None and (not self.instance or not self.instance.selling_price):
                attrs["selling_price"] = product.selling_price
            if attrs.get("mrp") is None and (not self.instance or self.instance.mrp is None):
                attrs["mrp"] = product.mrp

        # Quantity alias
        qty = attrs.pop("quantity", None)
        if qty is not None:
            if "initial_quantity" not in attrs:
                attrs["initial_quantity"] = qty
            if "current_quantity" not in attrs:
                attrs["current_quantity"] = qty

        if not self.instance:
            if attrs.get("initial_quantity") is None:
                attrs["initial_quantity"] = 0
            if attrs.get("current_quantity") is None:
                attrs["current_quantity"] = attrs.get("initial_quantity", 0)

        # Batch number auto-generation
        if not attrs.get("batch_number") and not self.instance:
            attrs["batch_number"] = generate_sequential_code(Batch, "batch_number", "BAT")

        # Date validations
        expiry_date = attrs.get("expiry_date", self.instance.expiry_date if self.instance else None)
        mfg_date = attrs.get("manufacture_date", self.instance.manufacture_date if self.instance else None)
        today = datetime.date.today()

        if expiry_date and expiry_date <= today:
            raise serializers.ValidationError({"expiry_date": "Expiry date must be in the future."})

        if mfg_date:
            if mfg_date > today:
                raise serializers.ValidationError({"manufacture_date": "Manufacturing date cannot be in the future."})
            if expiry_date and mfg_date >= expiry_date:
                raise serializers.ValidationError({"manufacture_date": "Manufacturing date must be before expiry date."})

        return super().validate(attrs)

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_days_remaining(self, obj):
        if not obj.expiry_date:
            return None
        return (obj.expiry_date - datetime.date.today()).days


class PrescriptionItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = PrescriptionItem
        fields = "__all__"
        read_only_fields = [
            "id",
            "prescription",
            "is_active",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]


class PrescriptionSerializer(serializers.ModelSerializer):
    items = PrescriptionItemSerializer(many=True, read_only=True)

    class Meta:
        model = Prescription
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

    def validate_invoice(self, value):
        if value:
            request = self.context.get("request")
            business_id = getattr(request, "business_id", None) if request else None
            if business_id and str(value.business_id) != str(business_id):
                raise serializers.ValidationError("Invoice does not belong to your business.")
        return value


class BatchWriteOffSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(
        required=False,
        min_value=1,
        help_text="Quantity to write off. If omitted, disposes all remaining batch stock."
    )
    reason = serializers.CharField(
        required=False,
        default="Expired stock write-off / disposal",
        help_text="Audit remark or reason for disposal."
    )
