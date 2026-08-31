from django.db import transaction
from inventory.services import record_stock_movement

from django.db.models import Sum
from catalog.models import Product
from django.db import transaction
from .repositories import (
    PurchaseRepository,
    PurchaseItemRepository
)

from io import BytesIO
from reportlab.pdfgen import canvas

class PurchaseService:

    @staticmethod
    def generate_purchase_pdf(purchase):
        buffer = BytesIO()

        pdf = canvas.Canvas(buffer)
        pdf.setTitle(f"Purchase-{purchase.purchase_number}")

        y = 800

        pdf.setFont("Helvetica-Bold", 16)
        pdf.drawString(200, y, "MINI ERP")

        y -= 40

        pdf.setFont("Helvetica", 12)

        pdf.drawString(
            50,
            y,
            f"Purchase Number : {purchase.purchase_number}"
        )

        y -= 20

        pdf.drawString(
            50,
            y,
            f"Purchase Date : {purchase.purchase_date}"
        )

        y -= 20

        pdf.drawString(
            50,
            y,
            f"Supplier : {purchase.supplier.name}"
        )

        y -= 40

        pdf.setFont("Helvetica-Bold", 12)

        pdf.drawString(50, y, "Product")
        pdf.drawString(250, y, "Qty")
        pdf.drawString(320, y, "Price")
        pdf.drawString(420, y, "Subtotal")

        y -= 20

        pdf.setFont("Helvetica", 12)

        for item in purchase.items.filter(is_active=True):

            pdf.drawString(
                50,
                y,
                item.product.name
            )

            pdf.drawString(
                250,
                y,
                str(item.quantity)
            )

            pdf.drawString(
                320,
                y,
                str(item.unit_price)
            )

            pdf.drawString(
                420,
                y,
                str(item.subtotal)
            )

            y -= 20

        y -= 20

        pdf.setFont("Helvetica-Bold", 12)

        pdf.drawString(
            320,
            y,
            f"Grand Total : {purchase.total_amount}"
        )

        y -= 30

        if purchase.remarks:
            pdf.setFont("Helvetica", 12)
            pdf.drawString(
                50,
                y,
                f"Remarks : {purchase.remarks}"
            )

        pdf.showPage()
        pdf.save()

        buffer.seek(0)

        return buffer

    @staticmethod
    def get_all_purchases(user=None, search=None):
        return PurchaseRepository.get_all(user, search)

    @staticmethod
    def get_purchase(pk, user=None):
        return PurchaseRepository.get_by_id(pk, user)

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

        with transaction.atomic():

            items = purchase.items.filter(is_active=True)

            # Lock all affected products
            product_ids = items.values_list(
                "product_id",
                flat=True
            ).distinct()

            products = (
                Product.objects
                .select_for_update()
                .filter(pk__in=product_ids)
            )

            products_by_id = {
                product.id: product
                for product in products
            }

            # Reverse stock added by this purchase
            for item in items:

                product = products_by_id[item.product_id]

                product.current_stock -= item.quantity

                product.save(
                    update_fields=["current_stock"]
                )

            # Soft delete all purchase items
            for item in items:
                PurchaseItemRepository.delete(item)

            # Soft delete purchase
            PurchaseRepository.delete(purchase)

    @staticmethod
    def recalculate_total(purchase):
        total = sum(item.subtotal for item in purchase.items.all())
        purchase.total_amount = total
        purchase.save(update_fields=['total_amount'])
        return purchase


class PurchaseItemService:

    @staticmethod
    def get_all_purchase_items(user=None, purchase_id=None):
        return PurchaseItemRepository.get_all(user, purchase_id)

    @staticmethod
    def get_purchase_item(pk, user=None):
        return PurchaseItemRepository.get_by_id(pk, user)

    @staticmethod
    def create_purchase_item(data, user=None):

        with transaction.atomic():
            if user:
                data["created_by"] = user
            else:
                user = data.get("created_by") or (data.get("purchase").created_by if data.get("purchase") else None)

            product = (
                Product.objects
                .select_for_update()
                .get(pk=data["product"].pk)
            )

            quantity = data["quantity"]

            data["product"] = product

            data["subtotal"] = (
                quantity * data["unit_price"]
            )

            purchase_item = PurchaseItemRepository.create(data)

            record_stock_movement(
             product_id=product.id,
             quantity=quantity,
             transaction_type="IN",
             reference_type="purchase",
             reference_id=purchase_item.purchase_id,
             user=user
           )

            PurchaseItemService.update_purchase_total(
                purchase_item.purchase
            )

            return purchase_item

    @staticmethod
    def update_purchase_total(purchase):

        total = (
            purchase.items
            .filter(is_active=True)
            .aggregate(total=Sum("subtotal"))
        )["total"] or 0

        purchase.total_amount = total
        purchase.save(update_fields=["total_amount"])

    @staticmethod
    def update_purchase_item(item, data):

        with transaction.atomic():

            old_product_id = item.product_id
            old_quantity = item.quantity

            quantity = data.get(
                "quantity",
                item.quantity
            )

            unit_price = data.get(
                "unit_price",
                item.unit_price
            )

            new_product_id = data.get(
                "product",
                item.product
            ).pk

            # Product changed
            if old_product_id != new_product_id:

                product_ids = sorted([
                    old_product_id,
                    new_product_id
                ])

                locked_products = (
                    Product.objects
                    .select_for_update()
                    .filter(pk__in=product_ids)
                )

                products_by_id = {
                    product.id: product
                    for product in locked_products
                }

                old_product = products_by_id[old_product_id]
                new_product = products_by_id[new_product_id]

                # Do not allow stock to become negative
                if old_product.current_stock < old_quantity:
                    raise ValueError(
                        "Cannot change product because current stock "
                        "is lower than the purchased quantity being reversed."
                    )

                old_product.current_stock -= old_quantity
                old_product.save(
                    update_fields=["current_stock"]
                )

                new_product.current_stock += quantity
                new_product.save(
                    update_fields=["current_stock"]
                )

                data["product"] = new_product

            else:

                product = (
                    Product.objects
                    .select_for_update()
                    .get(pk=old_product_id)
                )

                difference = quantity - old_quantity

                # Increasing purchase quantity
                if difference > 0:

                    product.current_stock += difference

                # Decreasing purchase quantity
                elif difference < 0:

                    decrease = abs(difference)

                    if product.current_stock < decrease:
                        raise ValueError(
                            "Cannot reduce purchase quantity because "
                            "available stock is insufficient."
                        )

                    product.current_stock -= decrease

                product.save(
                    update_fields=["current_stock"]
                )

                data["product"] = product

            data["subtotal"] = quantity * unit_price

            item = PurchaseItemRepository.update(
                item,
                data
            )

            PurchaseItemService.update_purchase_total(
                item.purchase
            )

            return item

    @staticmethod
    def delete_purchase_item(item):

        with transaction.atomic():

            product = (
                Product.objects
                .select_for_update()
                .get(pk=item.product_id)
            )

            if product.current_stock < item.quantity:
                raise ValueError(
                    "Cannot delete this purchase item because "
                    "available stock is lower than the purchased quantity."
                )

            product.current_stock -= item.quantity

            product.save(
                update_fields=["current_stock"]
            )

            purchase = item.purchase

            PurchaseItemRepository.delete(item)

            PurchaseItemService.update_purchase_total(
                purchase
            )