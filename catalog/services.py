import datetime
from decimal import Decimal
from django.db import transaction
from rest_framework.exceptions import ValidationError
from core.utils import generate_sequential_code
from tenants.models import Location
from inventory.models import Batch, StockMovementType
from inventory.services import record_stock_movement
from .models import ProductTrackingType


class ProductService:
    @staticmethod
    @transaction.atomic
    def seed_initial_stock(product, initial_stock_data, user=None):
        """
        Seeds opening/initial stock for a newly created product.
        Must be executed within an atomic transaction.
        """
        if not initial_stock_data:
            return None

        tracking_type = product.tracking_type

        # 1. SERIAL tracking is not supported for opening stock via this endpoint
        if tracking_type == ProductTrackingType.SERIAL:
            raise ValidationError(
                {"initial_stock": "Initial stock creation is not supported for SERIAL tracked products. Serial-tracked products must be stocked individually."}
            )

        location_id = initial_stock_data.get("location")
        quantity = initial_stock_data.get("quantity")
        expiry_date = initial_stock_data.get("expiry_date")
        batch_number = initial_stock_data.get("batch_number")
        manufacture_date = initial_stock_data.get("manufacture_date")
        purchase_price = initial_stock_data.get("purchase_price")
        selling_price = initial_stock_data.get("selling_price")
        mrp = initial_stock_data.get("mrp")

        if not quantity or quantity <= 0:
            raise ValidationError({"initial_stock": {"quantity": "Quantity must be greater than zero."}})

        # 2. Validate Location belongs to product's business
        location = Location.objects.filter(
            id=location_id,
            business_id=product.business_id,
            is_active=True,
        ).first()
        if not location:
            raise ValidationError({"initial_stock": {"location": "Invalid location or location does not belong to your business."}})

        # 3. STANDARD tracking
        if tracking_type == ProductTrackingType.STANDARD:
            if expiry_date:
                raise ValidationError({"initial_stock": {"expiry_date": "Expiry date cannot be specified for STANDARD tracking products."}})

            balance, movement = record_stock_movement(
                business_id=product.business_id,
                location_id=location.id,
                product_id=product.id,
                quantity=quantity,
                movement_type=StockMovementType.ADJUSTMENT_IN,
                source_type="ADJUSTMENT",
                source_id=product.id,
                user=user,
                batch_id=None,
                reason="Initial stock on product creation",
            )

            return {
                "location_id": str(location.id),
                "location_name": location.name,
                "quantity": quantity,
                "balance_quantity": balance.quantity,
                "batch_id": None,
                "batch_number": None,
                "movement_id": str(movement.id),
            }

        # 4. BATCH_EXPIRY tracking
        elif tracking_type == ProductTrackingType.BATCH_EXPIRY:
            if not expiry_date:
                raise ValidationError({"initial_stock": {"expiry_date": "Expiry date is required for BATCH_EXPIRY tracking products."}})

            today = datetime.date.today()
            if expiry_date <= today:
                raise ValidationError({"initial_stock": {"expiry_date": "Expiry date must be in the future."}})
            if manufacture_date and manufacture_date > today:
                raise ValidationError({"initial_stock": {"manufacture_date": "Manufacturing date cannot be in the future."}})
            if manufacture_date and manufacture_date >= expiry_date:
                raise ValidationError({"initial_stock": {"manufacture_date": "Manufacturing date must be before expiry date."}})

            if not batch_number:
                batch_number = generate_sequential_code(Batch, "batch_number", "BAT")

            batch_purchase_price = purchase_price if purchase_price is not None else product.purchase_price
            batch_selling_price = selling_price if selling_price is not None else product.selling_price
            batch_mrp = mrp if mrp is not None else product.mrp

            batch = Batch.objects.create(
                business_id=product.business_id,
                location=location,
                product=product,
                batch_number=batch_number,
                manufacture_date=manufacture_date,
                expiry_date=expiry_date,
                purchase_price=batch_purchase_price,
                selling_price=batch_selling_price,
                mrp=batch_mrp,
                initial_quantity=quantity,
                current_quantity=0,
                created_by=user,
                is_active=True,
            )

            balance, movement = record_stock_movement(
                business_id=product.business_id,
                location_id=location.id,
                product_id=product.id,
                quantity=quantity,
                movement_type=StockMovementType.ADJUSTMENT_IN,
                source_type="BATCH_CREATION",
                source_id=batch.id,
                user=user,
                batch_id=batch.id,
                reason=f"Opening stock for batch {batch.batch_number}",
            )
            batch.refresh_from_db()

            return {
                "location_id": str(location.id),
                "location_name": location.name,
                "quantity": quantity,
                "balance_quantity": balance.quantity,
                "batch_id": str(batch.id),
                "batch_number": batch.batch_number,
                "expiry_date": str(batch.expiry_date),
                "movement_id": str(movement.id),
            }
