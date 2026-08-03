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
    def create_invoice_item(data, user):
        product = data["product"]
        InvoiceItemService.validate_product(product)

        quantity = data["quantity"]
        unit_price = data["unit_price"]
        data["subtotal"] = quantity * unit_price

        try:
            with transaction.atomic():
                item = InvoiceItemRepository.create(data)

                # ← Yehi fix hai: ab record_stock_movement se stock update hoga,
                #    audit trail (StockTransaction) bhi automatically ban jaayega
                record_stock_movement(
                    product_id=product.id,
                    quantity=quantity,
                    transaction_type='OUT',
                    reference_type='sale',
                    reference_id=item.invoice_id,
                    user=user,
                    remarks=f"Invoice #{item.invoice.invoice_number}"
                )

                InvoiceService.update_invoice_total(item.invoice)
        except ValidationError as e:
            # views.py sirf ValueError catch karta hai, isliye convert kar rahe hain
            raise ValueError(str(e))

        return item

    @staticmethod
    def update_invoice_item(item, data):
       
        product = data["product"]
        InvoiceItemService.validate_product(product)

        unit_price = data["unit_price"]
        quantity = data["quantity"]
        data["subtotal"] = quantity * unit_price

        item = InvoiceItemRepository.update(item, data)
        InvoiceService.update_invoice_total(item.invoice)
        return item

    @staticmethod
    def delete_invoice_item(item):
        invoice = item.invoice
        InvoiceItemRepository.delete(item)
        InvoiceService.update_invoice_total(invoice)