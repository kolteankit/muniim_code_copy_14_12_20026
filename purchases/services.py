from django.db import transaction
from inventory.services import record_stock_movement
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
    def create_purchase_item(data, user):
        with transaction.atomic():
            item = PurchaseItemRepository.create(data)

            # Stock IN trigger — pehle ye missing tha
            record_stock_movement(
                product_id=item.product_id,
                quantity=item.quantity,
                transaction_type='IN',
                reference_type='purchase',
                reference_id=item.purchase_id,
                user=user,
                remarks=f"Purchase #{item.purchase.purchase_number}"
            )

            # Purchase ka total_amount update
            PurchaseService.recalculate_total(item.purchase)

        return item

    @staticmethod
    def update_purchase_item(item, data):
        return PurchaseItemRepository.update(item, data)

    @staticmethod
    def delete_purchase_item(item):
        PurchaseItemRepository.delete(item)