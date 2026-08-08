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
            .filter(invoice=invoice)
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
        for item in invoice.items.all():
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
    def get_all_invoices(search=None):
        return InvoiceRepository.get_all(search)

    @staticmethod
    def get_invoice(pk):
        return InvoiceRepository.get_by_id(pk)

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
        InvoiceRepository.delete(invoice)


class InvoiceItemService:

    @staticmethod
    def get_all_invoice_items(invoice_id=None):
        return InvoiceItemRepository.get_all(invoice_id)

    @staticmethod
    def get_invoice_item(pk):
        return InvoiceItemRepository.get_by_id(pk)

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
    def reduce_stock(product, quantity):

        product.current_stock -= quantity
        product.save()

        return product

    
    @staticmethod
    def create_invoice_item(data):

        product = data["product"]

        InvoiceItemService.validate_stock(
            product,
            data["quantity"]
        )

        data["subtotal"] = (
            data["quantity"] * data["unit_price"]
        )

        invoice_item = InvoiceItemRepository.create(data)

        InvoiceItemService.reduce_stock(
            product,
            invoice_item.quantity
        )

        InvoiceItemService.update_invoice_total(
            invoice_item.invoice
        )

        return invoice_item
    
    @staticmethod
    def update_invoice_total(invoice):

        total = invoice.items.aggregate(
            total=Sum("subtotal")
        )["total"] or 0

        invoice.total_amount = total
        invoice.save()

    @staticmethod
    def update_invoice_item(item, data):

        old_product = item.product
        new_product = data["product"]

        old_quantity = item.quantity
        new_quantity = data["quantity"]

        # Product changed
        if old_product.id != new_product.id:

            # Restore old stock
            old_product.current_stock += old_quantity
            old_product.save()

            # Validate stock of new product
            InvoiceItemService.validate_stock(
                new_product,
                new_quantity
            )

            # Reduce stock of new product
            InvoiceItemService.reduce_stock(
                new_product,
                new_quantity
            )

        else:

            # Restore previous stock
            old_product.current_stock += old_quantity

            # Validate available stock
            InvoiceItemService.validate_stock(
                old_product,
                new_quantity
            )

            # Save restored stock first
            old_product.save()

            # Reduce new quantity
            InvoiceItemService.reduce_stock(
                old_product,
                new_quantity
            )

        # Calculate subtotal
        data["subtotal"] = (
            new_quantity * data["unit_price"]
        )

        # Update invoice item
        item = InvoiceItemRepository.update(item, data)

        # Update invoice total
        InvoiceItemService.update_invoice_total(
            item.invoice
        )

        return item
    



    @staticmethod
    def delete_invoice_item(item):

        product = item.product

        # Restore stock
        product.current_stock += item.quantity
        product.save()

        invoice = item.invoice
        InvoiceItemRepository.delete(item)

        InvoiceItemService.update_invoice_total(invoice)