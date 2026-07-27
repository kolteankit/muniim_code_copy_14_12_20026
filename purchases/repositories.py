from .models import Purchase, PurchaseItem


class PurchaseRepository:

    @staticmethod
    def get_all(search=None):

        purchases = Purchase.objects.all()

        if search:
            purchases = purchases.filter(
                purchase_number__icontains=search
            )

        return purchases

    @staticmethod
    def get_by_id(pk):
        return Purchase.objects.filter(pk=pk).first()

    @staticmethod
    def create(data):
        return Purchase.objects.create(**data)

    @staticmethod
    def update(purchase, data):

        for key, value in data.items():
            setattr(purchase, key, value)

        purchase.save()

        return purchase

    @staticmethod
    def delete(purchase):
        purchase.delete()


class PurchaseItemRepository:

    @staticmethod
    def get_all(purchase_id=None):

        items = PurchaseItem.objects.all()

        if purchase_id:
            items = items.filter(
                purchase_id=purchase_id
            )

        return items

    @staticmethod
    def get_by_id(pk):
        return PurchaseItem.objects.filter(pk=pk).first()

    @staticmethod
    def create(data):
        return PurchaseItem.objects.create(**data)

    @staticmethod
    def update(item, data):

        for key, value in data.items():
            setattr(item, key, value)

        item.save()

        return item

    @staticmethod
    def delete(item):
        item.delete()