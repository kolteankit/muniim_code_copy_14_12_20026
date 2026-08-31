from .repositories import (
    InvoiceRepository,
    InvoiceItemRepository
)
from django.db import transaction
from django.db.models import Sum
from django.core.exceptions import ValidationError
from io import BytesIO

from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from .models import InvoiceItem
from catalog.models import Product
from inventory.services import record_stock_movement


class InvoiceService:

    @staticmethod
    def update_invoice_total(invoice):
        total = (
            InvoiceItem.objects
            .filter(
                invoice=invoice,
                is_active=True
            )
            .aggregate(total=Sum("subtotal"))
        )["total"] or 0

        invoice.total_amount = total
        invoice.save()
        return invoice

    @staticmethod
    def generate_invoice_pdf(invoice):
        # ... (ye poora as-is rehne do, koi change nahi)
        buffer = BytesIO()
        pdf = canvas.Canvas(buffer)
        pdf.setTitle(f"Invoice-{invoice.invoice_number}")
        y = 800
        pdf.setFont("Helvetica-Bold", 16)
        pdf.drawString(200, y, "MINI ERP")
        y -= 40
        pdf.setFont("Helvetica", 12)
        pdf.drawString(50, y, f"Invoice Number : {invoice.invoice_number}")
        y -= 20
        pdf.drawString(50, y, f"Invoice Date : {invoice.invoice_date}")
        y -= 20
        pdf.drawString(50, y, f"Customer : {invoice.customer.name}")
        y -= 40
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(50, y, "Product")
        pdf.drawString(250, y, "Qty")
        pdf.drawString(320, y, "Price")
        pdf.drawString(420, y, "Subtotal")
        y -= 20
        pdf.setFont("Helvetica", 12)
        for item in invoice.items.filter(is_active=True):
            pdf.drawString(50, y, item.product.name)
            pdf.drawString(250, y, str(item.quantity))
            pdf.drawString(320, y, str(item.unit_price))
            pdf.drawString(420, y, str(item.subtotal))
            y -= 20
        y -= 20
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(320, y, f"Grand Total : {invoice.total_amount}")
        pdf.showPage()
        pdf.save()
        buffer.seek(0)
        return buffer

    @staticmethod
    def get_all_invoices(user=None, search=None):
        return InvoiceRepository.get_all(user, search)

    @staticmethod
    def get_invoice(pk, user=None):
        return InvoiceRepository.get_by_id(pk, user)

    @staticmethod
    def create_invoice(data, user=None):
        if user:
            data['created_by'] = user
        return InvoiceRepository.create(data)

    @staticmethod
    def update_invoice(invoice, data):
        return InvoiceRepository.update(invoice, data)

    @staticmethod
    def delete_invoice(invoice):

        with transaction.atomic():

            items = invoice.items.filter(is_active=True)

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

            # Restore stock consumed by this invoice
            for item in items:

                product = products_by_id[item.product_id]

                product.current_stock += item.quantity

                product.save(
                    update_fields=["current_stock"]
                )

            # Soft delete invoice items
            for item in items:
                InvoiceItemRepository.delete(item)

            # Soft delete invoice
            InvoiceRepository.delete(invoice)


class InvoiceItemService:

    @staticmethod
    def get_all_invoice_items(user=None, invoice_id=None):
        return InvoiceItemRepository.get_all(user, invoice_id)

    @staticmethod
    def get_invoice_item(pk, user=None):
        return InvoiceItemRepository.get_by_id(pk, user)

    @staticmethod
    def validate_product(product):
        if not product.is_active:
            raise ValueError("Selected product is inactive.")

        return product

    @staticmethod
    def validate_stock(product, quantity):

        if quantity > product.current_stock:
            raise ValueError(
                f"Only {product.current_stock} items available in stock."
            )

        return True


    
    @staticmethod
    def create_invoice_item(data, user=None):

        with transaction.atomic():
            if user:
                data["created_by"] = user
            else:
                user = data.get("created_by") or (data.get("invoice").created_by if data.get("invoice") else None)

            product = (
                Product.objects
                .select_for_update()
                .get(pk=data["product"].pk)
            )

            quantity = data["quantity"]

            InvoiceItemService.validate_product(product)

            InvoiceItemService.validate_stock(
                product,
                quantity
            )

            data["product"] = product

            data["subtotal"] = (
                quantity * data["unit_price"]
            )

            invoice_item = InvoiceItemRepository.create(data)

            record_stock_movement(
                product_id=product.id,
                quantity=quantity,
                transaction_type="OUT",
                reference_type="sale",
                reference_id=invoice_item.invoice.id,
                user=user,
                remarks=f"Stock consumed for invoice {invoice_item.invoice.invoice_number}",
            )

            InvoiceService.update_invoice_total(
                invoice_item.invoice
            )

            return invoice_item


    @staticmethod
    def update_invoice_item(item, data):

        with transaction.atomic():

            old_product_id = item.product_id
            old_quantity = item.quantity

            new_product_id = data["product"].pk
            new_quantity = data["quantity"]

            # Product changed
            if old_product_id != new_product_id:

                product_ids = sorted([old_product_id, new_product_id])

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

                # Restore stock from old product
                old_product.current_stock += old_quantity
                old_product.save(update_fields=["current_stock"])

                # Validate new product
                InvoiceItemService.validate_product(new_product)

                InvoiceItemService.validate_stock(
                    new_product,
                    new_quantity
                )

                # Reduce stock from new product
                new_product.current_stock -= new_quantity
                new_product.save(update_fields=["current_stock"])

                data["product"] = new_product

            else:
                # Same product
                product = (
                    Product.objects
                    .select_for_update()
                    .get(pk=old_product_id)
                )

                # Restore old quantity first
                product.current_stock += old_quantity

                InvoiceItemService.validate_stock(
                    product,
                    new_quantity
                )

                # Deduct new quantity
                product.current_stock -= new_quantity
                product.save(update_fields=["current_stock"])

                data["product"] = product

            # Calculate subtotal
            data["subtotal"] = (
                new_quantity * data["unit_price"]
            )

            item = InvoiceItemRepository.update(item, data)

            InvoiceService.update_invoice_total(
                item.invoice
            )

            return item

    @staticmethod
    def delete_invoice_item(item):

        with transaction.atomic():

            product = (
                Product.objects
                .select_for_update()
                .get(pk=item.product_id)
            )

            # Restore stock
            product.current_stock += item.quantity
            product.save(update_fields=["current_stock"])

            invoice = item.invoice

            # Soft delete invoice item
            InvoiceItemRepository.delete(item)

            # Recalculate invoice total
            InvoiceService.update_invoice_total(invoice)

            return True