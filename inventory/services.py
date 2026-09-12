from django.db import transaction
from django.core.exceptions import ValidationError
from catalog.models import Product
from tenants.models import Location
from .models import StockBalance, StockMovement, StockMovementType


@transaction.atomic
def record_stock_movement(
    business_id,
    location_id,
    product_id,
    quantity,
    movement_type,
    source_type="ADJUSTMENT",
    source_id=None,
    user=None,
    batch_id=None,
    reason="",
):
    """
    Single source of truth for all stock movements.
    Locks the StockBalance record and creates an append-only StockMovement ledger entry.
    """
    if quantity <= 0:
        raise ValidationError("Quantity must be greater than zero.")

    # Validate Location
    location = Location.objects.filter(id=location_id, business_id=business_id, is_active=True).first()
    if not location:
        raise ValidationError("Invalid location or location does not belong to this business.")

    # Validate Product
    product = Product.objects.filter(id=product_id, business_id=business_id, is_active=True).first()
    if not product:
        raise ValidationError("Invalid product or product does not belong to this business.")

    # Validate Batch if provided
    batch = None
    if batch_id:
        from pharmacy.models import ProductBatch
        batch = ProductBatch.objects.select_for_update().filter(
            id=batch_id,
            business_id=business_id,
            location_id=location_id,
            product_id=product_id,
            is_active=True,
        ).first()
        if not batch:
            raise ValidationError("Specified product batch does not exist at this location.")

    # Lock or create StockBalance
    balance, created = StockBalance.objects.select_for_update().get_or_create(
        business_id=business_id,
        location_id=location_id,
        product_id=product_id,
        defaults={"quantity": 0, "reserved_quantity": 0, "created_by": user},
    )

    before_quantity = balance.quantity

    if "_IN" in movement_type or movement_type == StockMovementType.PURCHASE_IN:
        after_quantity = before_quantity + quantity
        if batch:
            batch.current_quantity += quantity
            batch.save(update_fields=["current_quantity", "updated_at"])
    elif "_OUT" in movement_type or movement_type == StockMovementType.SALE_OUT:
        if quantity > before_quantity:
            raise ValidationError(
                f"Insufficient stock for {product.name} at location {location.name}. "
                f"Available: {before_quantity}, Requested: {quantity}"
            )
        if batch:
            if quantity > batch.current_quantity:
                raise ValidationError(
                    f"Insufficient stock in batch {batch.batch_number}. "
                    f"Available in batch: {batch.current_quantity}, Requested: {quantity}"
                )
            batch.current_quantity -= quantity
            batch.save(update_fields=["current_quantity", "updated_at"])
        after_quantity = before_quantity - quantity
    else:
        raise ValidationError(f"Invalid movement_type: {movement_type}")

    balance.quantity = after_quantity
    if user:
        balance.updated_by = user
    balance.save(update_fields=["quantity", "updated_at"] + (["updated_by"] if user else []))

    # Append ledger movement entry
    movement = StockMovement.objects.create(
        business_id=business_id,
        location_id=location_id,
        product_id=product_id,
        batch=batch,
        movement_type=movement_type,
        quantity=quantity,
        before_quantity=before_quantity,
        after_quantity=after_quantity,
        source_type=source_type,
        source_id=source_id,
        reason=reason,
        created_by=user,
    )

    return balance, movement