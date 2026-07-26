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
    def create_purchase(data):
        return PurchaseRepository.create(data)

    @staticmethod
    def update_purchase(purchase, data):
        return PurchaseRepository.update(purchase, data)

    @staticmethod
    def delete_purchase(purchase):
        PurchaseRepository.delete(purchase)


class PurchaseItemService:

    @staticmethod
    def get_all_purchase_items(purchase_id=None):
        return PurchaseItemRepository.get_all(purchase_id)

    @staticmethod
    def get_purchase_item(pk):
        return PurchaseItemRepository.get_by_id(pk)

    @staticmethod
    def create_purchase_item(data):
        return PurchaseItemRepository.create(data)

    @staticmethod
    def update_purchase_item(item, data):
        return PurchaseItemRepository.update(item, data)

    @staticmethod
    def delete_purchase_item(item):
        PurchaseItemRepository.delete(item)