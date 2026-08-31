from django.db import transaction
from django.core.exceptions import ValidationError
from catalog.models import Product
from .models import StockTransaction


@transaction.atomic
def record_stock_movement(product_id, quantity, transaction_type, reference_type, reference_id, user, remarks=''):
    """
    Single source of truth for every stock change.
    Locks the product row so two simultaneous sales/purchases can't corrupt current_stock.
    """
    if quantity <= 0:
        raise ValidationError("Quantity must be greater than zero.")

    user_filter = {'created_by': user} if (user and getattr(user, 'is_authenticated', True)) else {}
    try:
        product = Product.objects.select_for_update().get(id=product_id, is_active=True, **user_filter)
    except Product.DoesNotExist:
        raise ValidationError("Product does not exist, is inactive, or access is denied.")
    opening_stock = product.current_stock

    if transaction_type == 'IN':
        closing_stock = opening_stock + quantity
    elif transaction_type == 'OUT':
        if quantity > opening_stock:
            raise ValidationError(
                f"Insufficient stock for {product.name}. Available: {opening_stock}, requested: {quantity}"
            )
        closing_stock = opening_stock - quantity
    else:
        raise ValidationError("transaction_type must be 'IN' or 'OUT'")

    product.current_stock = closing_stock
    product.save(update_fields=['current_stock', 'updated_at'])

    txn = StockTransaction.objects.create(
        product=product,
        transaction_type=transaction_type,
        quantity=quantity,
        reference_type=reference_type,
        reference_id=reference_id,
        opening_stock=opening_stock,
        closing_stock=closing_stock,
        remarks=remarks,
        created_by=user,
    )
    return txn