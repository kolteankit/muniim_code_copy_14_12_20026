from .models import Purchase, PurchaseItem, PurchaseStatus


class PurchaseRepository:
    @staticmethod
    def get_all(business_id, search=None, location_id=None):
        purchases = Purchase.objects.filter(
            business_id=business_id,
            is_active=True,
        ).select_related("supplier", "location").prefetch_related("items__product", "items__batch").order_by("-purchase_date", "-created_at")

        if location_id:
            purchases = purchases.filter(location_id=location_id)
        if search:
            purchases = purchases.filter(purchase_number__icontains=search)

        return purchases

    @staticmethod
    def get_by_id(pk, business_id):
        return Purchase.objects.filter(
            pk=pk,
            business_id=business_id,
            is_active=True,
        ).select_related("supplier", "location").prefetch_related("items__product", "items__batch").first()

    @staticmethod
    def create(data, business_id, user=None):
        data["business_id"] = business_id
        if user:
            data["created_by"] = user
        return Purchase.objects.create(**data)

    @staticmethod
    def update(purchase, data, user=None):
        for key, value in data.items():
            setattr(purchase, key, value)
        if user:
            purchase.updated_by = user
        purchase.save()
        return purchase

    @staticmethod
    def delete(purchase):
        purchase.is_active = False
        purchase.status = PurchaseStatus.CANCELLED
        purchase.save(update_fields=["is_active", "status", "updated_at"])


class PurchaseItemRepository:
    @staticmethod
    def get_all(business_id, purchase_id=None):
        items = PurchaseItem.objects.filter(
            purchase__business_id=business_id,
            is_active=True,
        ).select_related("product", "purchase", "batch").order_by("created_at")

        if purchase_id:
            items = items.filter(purchase_id=purchase_id)

        return items

    @staticmethod
    def get_by_id(pk, business_id):
        return PurchaseItem.objects.filter(
            pk=pk,
            purchase__business_id=business_id,
            is_active=True,
        ).select_related("product", "purchase", "batch").first()

    @staticmethod
    def create(data, user=None):
        if user:
            data["created_by"] = user
        return PurchaseItem.objects.create(**data)

    @staticmethod
    def update(item, data, user=None):
        for key, value in data.items():
            setattr(item, key, value)
        if user:
            item.updated_by = user
        item.save()
        return item

    @staticmethod
    def delete(item):
        item.is_active = False
        item.save(update_fields=["is_active", "updated_at"])