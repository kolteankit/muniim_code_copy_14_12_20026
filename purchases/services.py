from decimal import Decimal
from io import BytesIO
from django.db import transaction
from django.db.models import Sum
from reportlab.pdfgen import canvas
from inventory.services import record_stock_movement
from inventory.models import StockMovementType
from .repositories import PurchaseRepository, PurchaseItemRepository


class PurchaseService:
    @staticmethod
    def get_all_purchases(business_id, search=None, location_id=None):
        return PurchaseRepository.get_all(business_id, search, location_id)

    @staticmethod
    def get_purchase(pk, business_id):
        return PurchaseRepository.get_by_id(pk, business_id)

    @staticmethod
    def create_purchase(data, business_id, user=None):
        return PurchaseRepository.create(data, business_id, user)

    @staticmethod
    def update_purchase(purchase, data, user=None):
        return PurchaseRepository.update(purchase, data, user)

    @staticmethod
    def delete_purchase(purchase, user=None):
        with transaction.atomic():
            items = purchase.items.filter(is_active=True).select_related("product", "batch")
            for item in items:
                # Reverse stock added by this purchase item if product and location are active
                batch_id = item.batch_id
                if batch_id and (not item.batch or not item.batch.is_active):
                    batch_id = None

                if (
                    item.product
                    and item.product.is_active
                    and purchase.location
                    and purchase.location.is_active
                ):
                    record_stock_movement(
                        business_id=purchase.business_id,
                        location_id=purchase.location_id,
                        product_id=item.product_id,
                        quantity=item.quantity,
                        movement_type=StockMovementType.ADJUSTMENT_OUT,
                        source_type="PURCHASE_CANCEL",
                        source_id=purchase.id,
                        user=user,
                        batch_id=batch_id,
                        reason=f"Reversal due to Purchase {purchase.purchase_number} cancellation",
                    )
                PurchaseItemRepository.delete(item)
            PurchaseRepository.delete(purchase)

    @staticmethod
    def recalculate_totals(purchase):
        items = purchase.items.filter(is_active=True)
        subtotal = Decimal("0.00")
        discount = Decimal("0.00")
        tax = Decimal("0.00")
        total = Decimal("0.00")

        for item in items:
            subtotal += (item.quantity * item.unit_price)
            discount += item.discount_amount
            tax += item.tax_amount
            total += item.line_total

        purchase.subtotal = subtotal
        purchase.discount_amount = discount
        purchase.tax_amount = tax
        purchase.total_amount = total
        purchase.save(update_fields=["subtotal", "discount_amount", "tax_amount", "total_amount", "updated_at"])
        return purchase

    @staticmethod
    def generate_purchase_pdf(purchase):
        buffer = BytesIO()
        pdf = canvas.Canvas(buffer)
        pdf.setTitle(f"Purchase-{purchase.purchase_number}")
        y = 800

        pdf.setFont("Helvetica-Bold", 16)
        pdf.drawString(200, y, "MINI ERP - PURCHASE ORDER")
        y -= 40

        pdf.setFont("Helvetica", 12)
        pdf.drawString(50, y, f"Purchase Number : {purchase.purchase_number}")
        y -= 20
        pdf.drawString(50, y, f"Purchase Date   : {purchase.purchase_date}")
        y -= 20
        pdf.drawString(50, y, f"Supplier        : {purchase.supplier.name}")
        y -= 20
        pdf.drawString(50, y, f"Location        : {purchase.location.name}")
        y -= 40

        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(50, y, "Product")
        pdf.drawString(240, y, "Qty")
        pdf.drawString(300, y, "Price")
        pdf.drawString(380, y, "Disc")
        pdf.drawString(440, y, "Tax")
        pdf.drawString(500, y, "Total")
        y -= 20

        pdf.setFont("Helvetica", 10)
        for item in purchase.items.filter(is_active=True):
            pdf.drawString(50, y, item.product.name[:25])
            pdf.drawString(240, y, str(item.quantity))
            pdf.drawString(300, y, str(item.unit_price))
            pdf.drawString(380, y, str(item.discount_amount))
            pdf.drawString(440, y, str(item.tax_amount))
            pdf.drawString(500, y, str(item.line_total))
            y -= 20
            if y < 100:
                pdf.showPage()
                y = 800
                pdf.setFont("Helvetica", 10)

        y -= 20
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(380, y, f"Grand Total : {purchase.total_amount}")
        pdf.showPage()
        pdf.save()
        buffer.seek(0)
        return buffer


class PurchaseItemService:
    @staticmethod
    def get_all_purchase_items(business_id, purchase_id=None):
        return PurchaseItemRepository.get_all(business_id, purchase_id)

    @staticmethod
    def get_purchase_item(pk, business_id):
        return PurchaseItemRepository.get_by_id(pk, business_id)

    @staticmethod
    def create_purchase_item(data, business_id, user=None):
        with transaction.atomic():
            purchase = data["purchase"]
            product = data["product"]
            quantity = data["quantity"]
            unit_price = data["unit_price"]
            discount_amount = data.get("discount_amount", Decimal("0.00"))
            tax_amount = data.get("tax_amount", Decimal("0.00"))
            batch = data.get("batch")

            line_total = (quantity * unit_price) - discount_amount + tax_amount
            data["line_total"] = line_total

            item = PurchaseItemRepository.create(data, user)

            # Update inventory via single source of truth
            record_stock_movement(
                business_id=purchase.business_id,
                location_id=purchase.location_id,
                product_id=product.id,
                quantity=quantity,
                movement_type=StockMovementType.PURCHASE_IN,
                source_type="PURCHASE",
                source_id=purchase.id,
                user=user,
                batch_id=batch.id if batch else None,
                reason=f"Received via Purchase {purchase.purchase_number}",
            )

            PurchaseService.recalculate_totals(purchase)
            return item

    @staticmethod
    def delete_purchase_item(item, user=None):
        with transaction.atomic():
            purchase = item.purchase
            batch_id = item.batch_id
            if batch_id and (not item.batch or not item.batch.is_active):
                batch_id = None

            if (
                item.product
                and item.product.is_active
                and purchase.location
                and purchase.location.is_active
            ):
                record_stock_movement(
                    business_id=purchase.business_id,
                    location_id=purchase.location_id,
                    product_id=item.product_id,
                    quantity=item.quantity,
                    movement_type=StockMovementType.ADJUSTMENT_OUT,
                    source_type="PURCHASE_ITEM_DELETE",
                    source_id=purchase.id,
                    user=user,
                    batch_id=batch_id,
                    reason=f"Reversal due to item deletion on Purchase {purchase.purchase_number}",
                )
            PurchaseItemRepository.delete(item)
            PurchaseService.recalculate_totals(purchase)