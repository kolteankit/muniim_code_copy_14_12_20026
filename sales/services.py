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
        import os
        buffer = BytesIO()
        pdf = canvas.Canvas(buffer)
        pdf.setTitle(f"Invoice-{invoice.invoice_number}")

        business = invoice.business
        settings_obj = getattr(business, "invoice_settings", None) if business else None

        show_logo = settings_obj.show_logo if settings_obj else True
        logo_position = settings_obj.logo_position if settings_obj else "LEFT"
        logo_size = settings_obj.logo_size if settings_obj else "MEDIUM"
        show_biz_name = settings_obj.show_business_name if settings_obj else True
        show_address = settings_obj.show_address if settings_obj else True
        show_phone = settings_obj.show_phone if settings_obj else True
        show_email = settings_obj.show_email if settings_obj else True
        show_website = settings_obj.show_website if settings_obj else True
        show_gstin = settings_obj.show_gstin if settings_obj else True
        footer_msg = settings_obj.footer_message if settings_obj and settings_obj.footer_message else "Thank you for your business."
        terms = settings_obj.terms_and_conditions if settings_obj and settings_obj.terms_and_conditions else None

        # Resolve active logo path
        logo_path = None
        if invoice.logo_source == "CUSTOM" and invoice.custom_logo:
            if hasattr(invoice.custom_logo, "path") and os.path.isfile(invoice.custom_logo.path):
                logo_path = invoice.custom_logo.path
        elif invoice.logo_source != "NONE" and show_logo and business and business.logo:
            if hasattr(business.logo, "path") and os.path.isfile(business.logo.path):
                logo_path = business.logo.path

        # Logo Dimensions
        logo_dims = {"SMALL": (60, 40), "MEDIUM": (90, 55), "LARGE": (130, 75)}
        img_w, img_h = logo_dims.get(logo_size, (90, 55))

        y = 800

        # Draw Header & Logo
        if logo_path:
            try:
                if logo_position == "LEFT":
                    pdf.drawImage(logo_path, 50, y - img_h + 10, width=img_w, height=img_h, preserveAspectRatio=True, mask="auto")
                    text_x = 50 + img_w + 15
                    curr_y = y
                    if show_biz_name and business:
                        pdf.setFont("Helvetica-Bold", 14)
                        pdf.drawString(text_x, curr_y, business.name)
                        curr_y -= 15
                    pdf.setFont("Helvetica", 9)
                    if show_address and business and (business.address_line1 or business.city):
                        addr = f"{business.address_line1 or ''}, {business.city or ''} {business.pincode or ''}".strip(", ")
                        pdf.drawString(text_x, curr_y, addr)
                        curr_y -= 12
                    contact_parts = []
                    if show_phone and business and business.phone:
                        contact_parts.append(f"Phone: {business.phone}")
                    if show_email and business and business.email:
                        contact_parts.append(f"Email: {business.email}")
                    if contact_parts:
                        pdf.drawString(text_x, curr_y, " | ".join(contact_parts))
                        curr_y -= 12
                    if show_website and business and business.website:
                        pdf.drawString(text_x, curr_y, f"Web: {business.website}")
                        curr_y -= 12
                    if show_gstin and business and business.gstin:
                        pdf.setFont("Helvetica-Bold", 9)
                        pdf.drawString(text_x, curr_y, f"GSTIN: {business.gstin}")
                        curr_y -= 12
                    y = min(y - img_h - 10, curr_y - 10)

                elif logo_position == "RIGHT":
                    pdf.drawImage(logo_path, 545 - img_w, y - img_h + 10, width=img_w, height=img_h, preserveAspectRatio=True, mask="auto")
                    curr_y = y
                    if show_biz_name and business:
                        pdf.setFont("Helvetica-Bold", 14)
                        pdf.drawString(50, curr_y, business.name)
                        curr_y -= 15
                    pdf.setFont("Helvetica", 9)
                    if show_address and business and (business.address_line1 or business.city):
                        addr = f"{business.address_line1 or ''}, {business.city or ''} {business.pincode or ''}".strip(", ")
                        pdf.drawString(50, curr_y, addr)
                        curr_y -= 12
                    contact_parts = []
                    if show_phone and business and business.phone:
                        contact_parts.append(f"Phone: {business.phone}")
                    if show_email and business and business.email:
                        contact_parts.append(f"Email: {business.email}")
                    if contact_parts:
                        pdf.drawString(50, curr_y, " | ".join(contact_parts))
                        curr_y -= 12
                    if show_website and business and business.website:
                        pdf.drawString(50, curr_y, f"Web: {business.website}")
                        curr_y -= 12
                    if show_gstin and business and business.gstin:
                        pdf.setFont("Helvetica-Bold", 9)
                        pdf.drawString(50, curr_y, f"GSTIN: {business.gstin}")
                        curr_y -= 12
                    y = min(y - img_h - 10, curr_y - 10)

                else:  # CENTER
                    center_x = (595 - img_w) / 2
                    pdf.drawImage(logo_path, center_x, y - img_h + 10, width=img_w, height=img_h, preserveAspectRatio=True, mask="auto")
                    y -= (img_h + 10)
                    if show_biz_name and business:
                        pdf.setFont("Helvetica-Bold", 14)
                        pdf.drawCentredString(297, y, business.name)
                        y -= 15
                    pdf.setFont("Helvetica", 9)
                    if show_address and business and (business.address_line1 or business.city):
                        addr = f"{business.address_line1 or ''}, {business.city or ''} {business.pincode or ''}".strip(", ")
                        pdf.drawCentredString(297, y, addr)
                        y -= 12
                    contact_parts = []
                    if show_phone and business and business.phone:
                        contact_parts.append(f"Phone: {business.phone}")
                    if show_email and business and business.email:
                        contact_parts.append(f"Email: {business.email}")
                    if contact_parts:
                        pdf.drawCentredString(297, y, " | ".join(contact_parts))
                        y -= 12
                    if show_gstin and business and business.gstin:
                        pdf.setFont("Helvetica-Bold", 9)
                        pdf.drawCentredString(297, y, f"GSTIN: {business.gstin}")
                        y -= 12
                    y -= 10
            except Exception:
                # If image rendering encounters an issue, fallback gracefully
                pass
        else:
            # Text Only Header
            if show_biz_name and business:
                pdf.setFont("Helvetica-Bold", 16)
                pdf.drawString(50, y, business.name)
                y -= 18
            pdf.setFont("Helvetica", 9)
            if show_address and business and (business.address_line1 or business.city):
                addr = f"{business.address_line1 or ''}, {business.city or ''} {business.pincode or ''}".strip(", ")
                pdf.drawString(50, y, addr)
                y -= 13
            contact_parts = []
            if show_phone and business and business.phone:
                contact_parts.append(f"Phone: {business.phone}")
            if show_email and business and business.email:
                contact_parts.append(f"Email: {business.email}")
            if contact_parts:
                pdf.drawString(50, y, " | ".join(contact_parts))
                y -= 13
            if show_website and business and business.website:
                pdf.drawString(50, y, f"Web: {business.website}")
                y -= 13
            if show_gstin and business and business.gstin:
                pdf.setFont("Helvetica-Bold", 9)
                pdf.drawString(50, y, f"GSTIN: {business.gstin}")
                y -= 13
            y -= 10

        # Horizontal separator line
        pdf.setLineWidth(0.5)
        pdf.setStrokeColorRGB(0.7, 0.7, 0.7)
        pdf.line(50, y, 545, y)
        y -= 25

        # TAX INVOICE Title & Invoice Metadata
        pdf.setFont("Helvetica-Bold", 13)
        pdf.drawString(50, y, "TAX INVOICE")
        pdf.setFont("Helvetica", 10)
        pdf.drawRightString(545, y, f"Invoice #: {invoice.invoice_number}")
        y -= 16
        pdf.drawString(50, y, f"Date: {invoice.invoice_date}")
        customer_name = invoice.customer.name if invoice.customer else "Walk-in Customer"
        pdf.drawRightString(545, y, f"Customer: {customer_name}")
        y -= 16
        location_name = invoice.location.name if invoice.location else "Store"
        pdf.drawString(50, y, f"Location: {location_name}")
        if invoice.customer and invoice.customer.phone:
            pdf.drawRightString(545, y, f"Phone: {invoice.customer.phone}")
        y -= 25

        # Table Header
        pdf.setFillColorRGB(0.92, 0.94, 0.96)
        pdf.rect(50, y - 5, 495, 18, fill=True, stroke=False)
        pdf.setFillColorRGB(0, 0, 0)
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(55, y, "Product / Description")
        pdf.drawString(250, y, "Qty")
        pdf.drawString(300, y, "Price")
        pdf.drawString(370, y, "Discount")
        pdf.drawString(440, y, "Tax")
        pdf.drawString(495, y, "Total")
        y -= 18

        # Line Items
        pdf.setFont("Helvetica", 9)
        for item in invoice.items.filter(is_active=True):
            prod_name = item.product.name if item.product else "Item"
            pdf.drawString(55, y, prod_name[:32])
            pdf.drawString(250, y, str(item.quantity))
            pdf.drawString(300, y, str(item.unit_price))
            pdf.drawString(370, y, str(item.discount_amount))
            pdf.drawString(440, y, str(item.tax_amount))
            pdf.drawString(495, y, str(item.line_total))
            y -= 16
            if y < 130:
                pdf.showPage()
                y = 800

        # Totals Section
        y -= 10
        pdf.setLineWidth(0.5)
        pdf.setStrokeColorRGB(0.8, 0.8, 0.8)
        pdf.line(300, y, 545, y)
        y -= 16

        pdf.setFont("Helvetica", 9)
        pdf.drawString(370, y, "Subtotal:")
        pdf.drawRightString(545, y, f"{invoice.subtotal:.2f}")
        y -= 14
        if invoice.discount_amount > 0:
            pdf.drawString(370, y, "Discount:")
            pdf.drawRightString(545, y, f"-{invoice.discount_amount:.2f}")
            y -= 14
        if invoice.tax_amount > 0:
            pdf.drawString(370, y, "Tax:")
            pdf.drawRightString(545, y, f"+{invoice.tax_amount:.2f}")
            y -= 14

        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(370, y, "Grand Total:")
        pdf.drawRightString(545, y, f"{invoice.total_amount:.2f}")
        y -= 25

        # Footer Message & Terms
        if footer_msg:
            pdf.setFont("Helvetica-Oblique", 9)
            pdf.drawCentredString(297, 70, footer_msg)

        if terms:
            pdf.setFont("Helvetica", 7)
            terms_text = f"Terms & Conditions: {terms}"[:120]
            pdf.drawCentredString(297, 55, terms_text)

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