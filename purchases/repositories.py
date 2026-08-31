from .models import Purchase, PurchaseItem


class PurchaseRepository:

    @staticmethod
    def get_all(user=None, search=None):

        purchases = Purchase.objects.filter(is_active=True).order_by("-id")
        if user and getattr(user, "is_authenticated", True):
            purchases = purchases.filter(created_by=user)
        if search:
            purchases = purchases.filter(
                purchase_number__icontains=search
            )

        return purchases

    @staticmethod
    def get_by_id(pk, user=None):
        purchases = Purchase.objects.filter(
            pk=pk,
            is_active=True
        )
        if user and getattr(user, "is_authenticated", True):
            purchases = purchases.filter(created_by=user)
        return purchases.first()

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
        purchase.is_active = False
        purchase.save(update_fields=["is_active"])

class PurchaseItemRepository:

    @staticmethod
    def get_all(user=None, purchase_id=None):

        items = PurchaseItem.objects.filter(is_active=True).order_by("-id")
        if user and getattr(user, "is_authenticated", True):
            items = items.filter(created_by=user)

        if purchase_id:
            items = items.filter(
                purchase_id=purchase_id
            )

        return items

    @staticmethod
    def get_by_id(pk, user=None):
        items = PurchaseItem.objects.filter(
            pk=pk,
            is_active=True
        )
        if user and getattr(user, "is_authenticated", True):
            items = items.filter(created_by=user)
        return items.first()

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
        item.is_active = False
        item.save(update_fields=["is_active"])