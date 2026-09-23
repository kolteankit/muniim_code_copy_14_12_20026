from decimal import Decimal
from io import BytesIO
from django.db import transaction
from reportlab.pdfgen import canvas
from inventory.services import record_stock_movement
from inventory.models import StockMovementType
from .repositories import InvoiceRepository, InvoiceItemRepository


class InvoiceService:
    @staticmethod
    def get_all_invoices(business_id, search=None, location_id=None):
        return InvoiceRepository.get_all(business_id, search, location_id)

    @staticmethod
    def get_invoice(pk, business_id):
        return InvoiceRepository.get_by_id(pk, business_id)

    @staticmethod
    def create_invoice(data, business_id, user=None):
        return InvoiceRepository.create(data, business_id, user)

    @staticmethod
    def update_invoice(invoice, data, user=None):
        return InvoiceRepository.update(invoice, data, user)

    @staticmethod
    def delete_invoice(invoice, user=None):
        with transaction.atomic():
            items = invoice.items.filter(is_active=True).select_related("product", "batch")
            for item in items:
                # Reverse stock deducted by this sale item if product and location are active
                batch_id = item.batch_id
                if batch_id and (not item.batch or not item.batch.is_active):
                    batch_id = None

                if (
                    item.product
                    and item.product.is_active
                    and invoice.location
                    and invoice.location.is_active
                ):
                    record_stock_movement(
                        business_id=invoice.business_id,
                        location_id=invoice.location_id,
                        product_id=item.product_id,
                        quantity=item.quantity,
                        movement_type=StockMovementType.ADJUSTMENT_IN,
                        source_type="SALE_CANCEL",
                        source_id=invoice.id,
                        user=user,
                        batch_id=batch_id,
                        reason=f"Reversal due to Invoice {invoice.invoice_number} cancellation",
                    )
                InvoiceItemRepository.delete(item)

            # Unlink any prescriptions linked to this cancelled invoice
            if hasattr(invoice, "prescriptions"):
                invoice.prescriptions.update(invoice=None)

            InvoiceRepository.delete(invoice)

    @staticmethod
    def recalculate_totals(invoice):
        items = invoice.items.filter(is_active=True)
        subtotal = Decimal("0.00")
        discount = Decimal("0.00")
        tax = Decimal("0.00")
        total = Decimal("0.00")

        for item in items:
            subtotal += (item.quantity * item.unit_price)
            discount += item.discount_amount
            tax += item.tax_amount
            total += item.line_total

        invoice.subtotal = subtotal
        invoice.discount_amount = discount
        invoice.tax_amount = tax
        invoice.total_amount = total
        invoice.save(update_fields=["subtotal", "discount_amount", "tax_amount", "total_amount", "updated_at"])
        return invoice

    @staticmethod
    def generate_invoice_pdf(invoice):
        buffer = BytesIO()
        pdf = canvas.Canvas(buffer)
        pdf.setTitle(f"Invoice-{invoice.invoice_number}")
        y = 800

        pdf.setFont("Helvetica-Bold", 16)
        pdf.drawString(200, y, "MINI ERP - TAX INVOICE")
        y -= 40

        pdf.setFont("Helvetica", 12)
        pdf.drawString(50, y, f"Invoice Number : {invoice.invoice_number}")
        y -= 20
        pdf.drawString(50, y, f"Invoice Date   : {invoice.invoice_date}")
        y -= 20
        customer_name = invoice.customer.name if invoice.customer else "Walk-in Customer"
        pdf.drawString(50, y, f"Customer       : {customer_name}")
        y -= 20
        pdf.drawString(50, y, f"Location       : {invoice.location.name}")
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
        for item in invoice.items.filter(is_active=True):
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

        y -= 20
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(380, y, f"Grand Total : {invoice.total_amount}")
        pdf.showPage()
        pdf.save()
        buffer.seek(0)
        return buffer


class InvoiceItemService:
    @staticmethod
    def get_all_invoice_items(business_id, invoice_id=None):
        return InvoiceItemRepository.get_all(business_id, invoice_id)

    @staticmethod
    def get_invoice_item(pk, business_id):
        return InvoiceItemRepository.get_by_id(pk, business_id)

    @staticmethod
    def create_invoice_item(data, business_id, user=None):
        with transaction.atomic():
            invoice = data["invoice"]
            product = data["product"]
            quantity = data["quantity"]
            unit_price = data["unit_price"]
            discount_amount = data.get("discount_amount", Decimal("0.00"))
            tax_amount = data.get("tax_amount", Decimal("0.00"))
            batch = data.get("batch")

            line_total = (quantity * unit_price) - discount_amount + tax_amount
            data["line_total"] = line_total

            # Deduct stock via single source of truth
            record_stock_movement(
                business_id=invoice.business_id,
                location_id=invoice.location_id,
                product_id=product.id,
                quantity=quantity,
                movement_type=StockMovementType.SALE_OUT,
                source_type="SALE",
                source_id=invoice.id,
                user=user,
                batch_id=batch.id if batch else None,
                reason=f"Consumed for Invoice {invoice.invoice_number}",
            )

            item = InvoiceItemRepository.create(data, user)
            InvoiceService.recalculate_totals(invoice)
            return item

    @staticmethod
    def delete_invoice_item(item, user=None):
        with transaction.atomic():
            invoice = item.invoice
            batch_id = item.batch_id
            if batch_id and (not item.batch or not item.batch.is_active):
                batch_id = None

            if (
                item.product
                and item.product.is_active
                and invoice.location
                and invoice.location.is_active
            ):
                record_stock_movement(
                    business_id=invoice.business_id,
                    location_id=invoice.location_id,
                    product_id=item.product_id,
                    quantity=item.quantity,
                    movement_type=StockMovementType.ADJUSTMENT_IN,
                    source_type="SALE_ITEM_DELETE",
                    source_id=invoice.id,
                    user=user,
                    batch_id=batch_id,
                    reason=f"Reversal due to item deletion on Invoice {invoice.invoice_number}",
                )
            InvoiceItemRepository.delete(item)
            InvoiceService.recalculate_totals(invoice)