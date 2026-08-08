from django.db import transaction
from inventory.services import record_stock_movement

from django.db.models import Sum
from catalog.models import Product
from .repositories import (
    PurchaseRepository,
    PurchaseItemRepository
)


class PurchaseService:

    @staticmethod
    def get_all_purchases(search=None):
        return PurchaseRepository.get_all(search)

    @staticmethod
    def get_purchase(pk):
        return PurchaseRepository.get_by_id(pk)

    @staticmethod
    def create_purchase(data, user=None):
        if user:
            data['created_by'] = user
        return PurchaseRepository.create(data)

    @staticmethod
    def update_purchase(purchase, data):
        return PurchaseRepository.update(purchase, data)

    @staticmethod
    def delete_purchase(purchase):
        PurchaseRepository.delete(purchase)

    @staticmethod
    def recalculate_total(purchase):
        total = sum(item.subtotal for item in purchase.items.all())
        purchase.total_amount = total
        purchase.save(update_fields=['total_amount'])
        return purchase


class PurchaseItemService:

    @staticmethod
    def get_all_purchase_items(purchase_id=None):
        return PurchaseItemRepository.get_all(purchase_id)

    @staticmethod
    def get_purchase_item(pk):
        return PurchaseItemRepository.get_by_id(pk)

    
    @staticmethod
    def create_purchase_item(data):

        data["subtotal"] = (
            data["quantity"] * data["unit_price"]
        )

        purchase_item = PurchaseItemRepository.create(data)

        # Increase Stock
        product = purchase_item.product
        product.current_stock += purchase_item.quantity
        product.save()

        # Update Purchase Total
        PurchaseItemService.update_purchase_total(
            purchase_item.purchase
        )

        return purchase_item

    ## helper function
    @staticmethod
    def update_purchase_total(purchase):
        total = purchase.items.aggregate(
            total=Sum("subtotal")
        )["total"] or 0

        purchase.total_amount = total
        purchase.save()

   
    
    @staticmethod
    def update_purchase_item(item, data):

        old_quantity = item.quantity

        quantity = data.get("quantity", item.quantity)
        unit_price = data.get("unit_price", item.unit_price)

        data["subtotal"] = quantity * unit_price

        item = PurchaseItemRepository.update(item, data)

        difference = item.quantity - old_quantity

        product = item.product
        product.current_stock += difference
        product.save()

        PurchaseItemService.update_purchase_total(item.purchase)

        return item

    @staticmethod
    def delete_purchase_item(item):

        product = item.product
        product.current_stock -= item.quantity
        product.save()

        purchase = item.purchase

        PurchaseItemRepository.delete(item)

        PurchaseItemService.update_purchase_total(
            purchase
        )