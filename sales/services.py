from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
import logging
import os
from urllib.parse import urlsplit

import requests
from django.conf import settings
from django.db import transaction
from django.core.exceptions import ValidationError as DjangoValidationError
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from catalog.models import Product
from inventory.models import Batch, StockMovementType
from inventory.services import record_stock_movement
from .models import DiscountType, InvoiceTax, Tax
from .repositories import InvoiceRepository, InvoiceItemRepository, TaxRepository

logger = logging.getLogger(__name__)
MAX_BUSINESS_LOGO_BYTES = 5 * 1024 * 1024


def _load_remote_image(image_url, business_id, image_type="logo"):
    if not image_url:
        return None

    cloud_name = getattr(settings, "CLD_CLOUD_NAME", "")
    try:
        parsed_url = urlsplit(image_url)
        expected_path = f"/{cloud_name}/image/upload/"
        if (
            not cloud_name
            or parsed_url.scheme != "https"
            or parsed_url.hostname != "res.cloudinary.com"
            or parsed_url.port not in (None, 443)
            or parsed_url.username
            or parsed_url.password
            or not parsed_url.path.startswith(expected_path)
        ):
            raise ValueError(f"Business {image_type} URL is not from the configured Cloudinary account")

        response = requests.get(image_url, timeout=10, allow_redirects=False, stream=True)
        try:
            response.raise_for_status()
            if not 200 <= response.status_code < 300:
                raise ValueError("Cloudinary returned a non-success response")

            image_data = bytearray()
            for chunk in response.iter_content(chunk_size=64 * 1024):
                if len(image_data) + len(chunk) > MAX_BUSINESS_LOGO_BYTES:
                    raise ValueError(f"Business {image_type} exceeds the maximum download size")
                image_data.extend(chunk)

            img = ImageReader(BytesIO(image_data))
            img.getSize()
            return img
        finally:
            response.close()
    except Exception:
        logger.exception("Failed to load business %s for business %s", image_type, business_id)
        return None


def _load_business_logo(logo_url, business_id):
    return _load_remote_image(logo_url, business_id, image_type="logo")


def _load_business_qr(qr_url, business_id):
    return _load_remote_image(qr_url, business_id, image_type="QR code")


def _fit_logo_dimensions(image, max_width, max_height):
    image_width, image_height = image.getSize()
    scale = min(max_width / image_width, max_height / image_height)
    return image_width * scale, image_height * scale


def _format_rate(rate):
    normalized = Decimal(rate).normalize()
    if normalized == normalized.to_integral():
        return str(int(normalized))
    return format(normalized, "f")


class TaxService:
    @staticmethod
    def get_all_taxes(business_id, search=None):
        return TaxRepository.get_all(business_id, search)

    @staticmethod
    def get_tax(pk, business_id):
        return TaxRepository.get_by_id(pk, business_id)

    @staticmethod
    def create_tax(data, business_id, user=None):
        return TaxRepository.create(data, business_id, user)

    @staticmethod
    def update_tax(tax, data, user=None):
        return TaxRepository.update(tax, data, user)

    @staticmethod
    def delete_tax(tax, user=None):
        return TaxRepository.delete(tax, user)


class InvoiceService:
    @staticmethod
    def get_all_invoices(business_id, search=None, location_id=None):
        return InvoiceRepository.get_all(business_id, search, location_id)

    @staticmethod
    def get_invoice(pk, business_id):
        return InvoiceRepository.get_by_id(pk, business_id)

    @staticmethod
    def _validate_discount_fields(discount_type, discount_value):
        if discount_value is None:
            return
        value = Decimal(discount_value)
        if value < Decimal("0.00"):
            raise DjangoValidationError("Discount value cannot be negative.")
        if discount_type == DiscountType.PERCENTAGE and value > Decimal("100.00"):
            raise DjangoValidationError("Discount percentage cannot exceed 100%.")

    @staticmethod
    def _resolve_taxes(taxes_data, business_id):
        resolved = []
        seen_names = set()
        for entry in taxes_data:
            tax_ref = entry.get("tax")
            raw_name = (entry.get("name") or "").strip()
            rate = entry.get("rate")

            tax_obj = None
            if tax_ref is not None:
                if isinstance(tax_ref, Tax):
                    tax_obj = tax_ref if tax_ref.is_active and str(tax_ref.business_id) == str(business_id) else None
                else:
                    tax_obj = TaxRepository.get_by_id(tax_ref, business_id)
                if not tax_obj:
                    raise DjangoValidationError(
                        f"Tax '{tax_ref}' does not exist or does not belong to this business."
                    )
                resolved_name = raw_name or tax_obj.name
                resolved_rate = Decimal(rate) if rate is not None else tax_obj.rate
            else:
                if not raw_name:
                    raise DjangoValidationError("Tax name is required when no saved tax is selected.")
                if rate is None:
                    raise DjangoValidationError("Tax percentage rate is required when no saved tax is selected.")
                resolved_name = raw_name
                resolved_rate = Decimal(rate)

            if resolved_rate < Decimal("0.00") or resolved_rate > Decimal("100.00"):
                raise DjangoValidationError("Tax percentage must be between 0 and 100.")

            name_key = resolved_name.lower()
            if name_key in seen_names:
                raise DjangoValidationError(
                    f"Duplicate tax '{resolved_name}' on the same invoice is not allowed."
                )
            seen_names.add(name_key)
            resolved.append((tax_obj, resolved_name, resolved_rate))
        return resolved

    @staticmethod
    def _sync_invoice_taxes(invoice, taxes_data, business_id, user=None):
        resolved_taxes = InvoiceService._resolve_taxes(taxes_data, business_id)
        deactivate_kwargs = {"is_active": False}
        if user:
            deactivate_kwargs["updated_by"] = user
        invoice.taxes.filter(is_active=True).update(**deactivate_kwargs)

        for tax_obj, name, rate in resolved_taxes:
            InvoiceTax.objects.create(
                invoice=invoice,
                tax=tax_obj,
                name=name,
                rate=rate,
                created_by=user,
            )

    @staticmethod
    def create_invoice(data, business_id, user=None):
        from subscriptions.guards import SubscriptionGuard
        SubscriptionGuard.check_monthly_invoice_limit(business_id)
        payload = dict(data)
        items_data = payload.pop("items", None)
        taxes_data = payload.pop("taxes", None)

        discount_type = payload.get("discount_type") or DiscountType.FLAT
        discount_value = payload.get("discount_value")
        if discount_value is None:
            discount_value = Decimal("0.00")
        payload["discount_type"] = discount_type
        payload["discount_value"] = discount_value
        InvoiceService._validate_discount_fields(discount_type, discount_value)

        with transaction.atomic():
            invoice = InvoiceRepository.create(payload, business_id, user)
            if taxes_data:
                InvoiceService._sync_invoice_taxes(invoice, taxes_data, business_id, user=user)
            if items_data:
                for item_dict in items_data:
                    product_id = item_dict.get("product")
                    product = Product.objects.filter(id=product_id, business_id=business_id, is_active=True).first()
                    if not product:
                        raise DjangoValidationError(f"Product '{product_id}' does not exist or does not belong to this business.")

                    batch_id = item_dict.get("batch")
                    batch = None
                    if batch_id:
                        batch = Batch.objects.filter(id=batch_id, business_id=business_id, is_active=True).first()
                        if not batch:
                            raise DjangoValidationError(f"Batch '{batch_id}' does not exist or does not belong to this business.")

                    item_payload = {
                        "invoice": invoice,
                        "product": product,
                        "batch": batch,
                        "quantity": item_dict["quantity"],
                        "unit_price": item_dict["unit_price"],
                        "discount_amount": item_dict.get("discount_amount", Decimal("0.00")),
                        "tax_amount": item_dict.get("tax_amount", Decimal("0.00")),
                    }
                    InvoiceItemService.create_invoice_item(item_payload, business_id=business_id, user=user)

            InvoiceService.recalculate_totals(invoice)
            return invoice

    @staticmethod
    def update_invoice(invoice, data, user=None):
        payload = dict(data)
        items_data = payload.pop("items", None)
        if items_data:
            raise DjangoValidationError(
                "Line items cannot be modified via invoice update; use /api/invoice-items/ instead."
            )

        has_taxes = "taxes" in payload
        taxes_data = payload.pop("taxes", None)

        effective_discount_type = payload.get("discount_type", invoice.discount_type) or DiscountType.FLAT
        effective_discount_value = payload.get("discount_value", invoice.discount_value)
        if effective_discount_value is None:
            effective_discount_value = Decimal("0.00")
        if "discount_type" in payload:
            payload["discount_type"] = effective_discount_type
        if "discount_value" in payload:
            payload["discount_value"] = effective_discount_value
        InvoiceService._validate_discount_fields(effective_discount_type, effective_discount_value)

        with transaction.atomic():
            invoice = InvoiceRepository.update(invoice, payload, user)
            if has_taxes:
                InvoiceService._sync_invoice_taxes(
                    invoice, taxes_data or [], invoice.business_id, user=user
                )
            InvoiceService.recalculate_totals(invoice)
            return invoice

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

            deactivate_kwargs = {"is_active": False}
            if user:
                deactivate_kwargs["updated_by"] = user
            invoice.taxes.filter(is_active=True).update(**deactivate_kwargs)

            InvoiceRepository.delete(invoice)

    @staticmethod
    def recalculate_totals(invoice):
        items = invoice.items.filter(is_active=True)
        items_subtotal = Decimal("0.00")
        items_discount = Decimal("0.00")
        items_tax = Decimal("0.00")

        for item in items:
            items_subtotal += (Decimal(item.quantity) * Decimal(item.unit_price))
            items_discount += Decimal(item.discount_amount)
            items_tax += Decimal(item.tax_amount)

        net_after_item_discount = max(Decimal("0.00"), items_subtotal - items_discount)

        discount_value = Decimal(invoice.discount_value or 0)
        if invoice.discount_type == DiscountType.PERCENTAGE:
            bill_discount = (net_after_item_discount * discount_value / Decimal("100")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        else:
            bill_discount = min(discount_value, net_after_item_discount)

        taxable_amount = max(Decimal("0.00"), net_after_item_discount - bill_discount)

        bill_tax_total = Decimal("0.00")
        for inv_tax in invoice.taxes.filter(is_active=True):
            computed_tax = (taxable_amount * Decimal(inv_tax.rate) / Decimal("100")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            if inv_tax.amount != computed_tax:
                inv_tax.amount = computed_tax
                inv_tax.save(update_fields=["amount", "updated_at"])
            bill_tax_total += computed_tax

        invoice.subtotal = items_subtotal
        invoice.discount_amount = items_discount + bill_discount
        invoice.tax_amount = items_tax + bill_tax_total
        invoice.total_amount = taxable_amount + items_tax + bill_tax_total
        invoice.save(update_fields=["subtotal", "discount_amount", "tax_amount", "total_amount", "updated_at"])

        if hasattr(invoice, "_prefetched_objects_cache"):
            invoice._prefetched_objects_cache.pop("taxes", None)
            invoice._prefetched_objects_cache.pop("items", None)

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

        # Resolve the selected logo from the invoice's business.
        logo_path = None
        logo_image = None
        if invoice.logo_source == "CUSTOM" and invoice.custom_logo:
            if hasattr(invoice.custom_logo, "path") and os.path.isfile(invoice.custom_logo.path):
                logo_path = invoice.custom_logo.path
        elif invoice.logo_source != "NONE" and show_logo and business:
            if business.logo:
                try:
                    if hasattr(business.logo, "path") and os.path.isfile(business.logo.path):
                        logo_path = business.logo.path
                except (NotImplementedError, OSError, ValueError):
                    pass
            if not logo_path and business.logo_url:
                logo_image = _load_business_logo(business.logo_url, business.id)

        if logo_path:
            try:
                logo_image = ImageReader(logo_path)
                logo_image.getSize()
            except Exception:
                logger.exception("Failed to read invoice logo for business %s", business.id if business else None)
                logo_image = None

        # Resolve business QR code if available
        qr_path = None
        qr_image = None
        if business:
            if business.qr_code:
                try:
                    if hasattr(business.qr_code, "path") and os.path.isfile(business.qr_code.path):
                        qr_path = business.qr_code.path
                except (NotImplementedError, OSError, ValueError):
                    pass
            if not qr_path and business.qr_code_url:
                qr_image = _load_business_qr(business.qr_code_url, business.id)

        if qr_path:
            try:
                qr_image = ImageReader(qr_path)
                qr_image.getSize()
            except Exception:
                logger.exception("Failed to read invoice QR code for business %s", business.id if business else None)
                qr_image = None

        logo_dims = {"SMALL": (60, 40), "MEDIUM": (90, 55), "LARGE": (130, 75)}
        img_w, img_h = logo_dims.get(logo_size, (90, 55))
        if logo_image:
            try:
                logo_draw_w, logo_draw_h = _fit_logo_dimensions(logo_image, img_w, img_h)
            except Exception:
                logger.exception("Failed to size invoice logo for business %s", business.id if business else None)
                logo_image = None

        y = 800

        # Draw Header & Logo
        if logo_image:
            try:
                if logo_position == "LEFT":
                    pdf.drawImage(logo_image, 50, y + 10 - logo_draw_h, width=logo_draw_w, height=logo_draw_h, mask="auto")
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
                    pdf.drawImage(logo_image, 545 - img_w, y + 10 - logo_draw_h, width=logo_draw_w, height=logo_draw_h, mask="auto")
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
                    logo_x = center_x + (img_w - logo_draw_w) / 2
                    pdf.drawImage(logo_image, logo_x, y + 10 - logo_draw_h, width=logo_draw_w, height=logo_draw_h, mask="auto")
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
        pdf.drawRightString(360, y, "Qty")
        pdf.drawRightString(445, y, "Price")
        pdf.drawRightString(540, y, "Total")
        y -= 18

        # Line Items
        pdf.setFont("Helvetica", 9)
        active_items = list(invoice.items.filter(is_active=True).select_related("product", "batch"))
        items_discount = Decimal("0.00")
        items_tax = Decimal("0.00")
        for item in active_items:
            items_discount += Decimal(item.discount_amount)
            items_tax += Decimal(item.tax_amount)
            prod_name = item.product.name if item.product else "Item"
            if item.batch:
                prod_name = f"{prod_name} (B:{item.batch.batch_number} Exp:{item.batch.expiry_date})"
            pdf.drawString(55, y, prod_name[:46])
            pdf.drawRightString(360, y, str(item.quantity))
            pdf.drawRightString(445, y, f"{item.unit_price:.2f}")
            pdf.drawRightString(540, y, f"{item.line_total:.2f}")
            y -= 16
            if y < 130:
                pdf.showPage()
                y = 800

        active_taxes = list(invoice.taxes.filter(is_active=True))
        # Ensure there is enough vertical room for Totals + Selected Taxes + QR + Footer on this page
        required_bottom = 190 + (len(active_taxes) * 14)
        if y < required_bottom:
            pdf.showPage()
            y = 800

        # Totals & QR Section
        y -= 10
        totals_start_y = y
        pdf.setLineWidth(0.5)
        pdf.setStrokeColorRGB(0.8, 0.8, 0.8)
        pdf.line(300, y, 545, y)
        y -= 16

        # Draw QR code on left side if present
        qr_bottom_y = totals_start_y
        if qr_image:
            try:
                qr_size = 70
                qr_x = 55
                qr_y = totals_start_y - qr_size - 12
                qr_bottom_y = qr_y

                # Background frame for clean display
                pdf.setLineWidth(0.5)
                pdf.setStrokeColorRGB(0.85, 0.85, 0.85)
                pdf.setFillColorRGB(0.98, 0.98, 0.98)
                pdf.roundRect(qr_x - 5, qr_y - 5, qr_size + 10, qr_size + 24, 4, fill=True, stroke=True)

                # Header caption
                pdf.setFillColorRGB(0.2, 0.2, 0.2)
                pdf.setFont("Helvetica-Bold", 8)
                pdf.drawString(qr_x, qr_y + qr_size + 6, "Scan to Pay / Verify")

                # QR image
                pdf.drawImage(qr_image, qr_x, qr_y, width=qr_size, height=qr_size, mask="auto")
            except Exception:
                logger.exception("Failed to draw QR image on invoice %s", invoice.id)

        # Draw Totals on right side
        pdf.setFillColorRGB(0, 0, 0)
        pdf.setFont("Helvetica", 9)
        pdf.drawString(320, y, "Subtotal:")
        pdf.drawRightString(545, y, f"{invoice.subtotal:.2f}")
        y -= 14
        if invoice.discount_amount > 0:
            if (
                invoice.discount_type == DiscountType.PERCENTAGE
                and invoice.discount_value > 0
                and items_discount == Decimal("0.00")
            ):
                discount_label = f"Discount ({_format_rate(invoice.discount_value)}%):"
            else:
                discount_label = "Discount:"
            pdf.drawString(320, y, discount_label)
            pdf.drawRightString(545, y, f"-{invoice.discount_amount:.2f}")
            y -= 14

        if active_taxes:
            for inv_tax in active_taxes:
                tax_label = f"{inv_tax.name} ({_format_rate(inv_tax.rate)}%):"
                pdf.drawString(320, y, tax_label[:32])
                pdf.drawRightString(545, y, f"+{inv_tax.amount:.2f}")
                y -= 14
            if items_tax > Decimal("0.00"):
                pdf.drawString(320, y, "Item Tax:")
                pdf.drawRightString(545, y, f"+{items_tax:.2f}")
                y -= 14
        elif invoice.tax_amount > 0:
            pdf.drawString(320, y, "Tax:")
            pdf.drawRightString(545, y, f"+{invoice.tax_amount:.2f}")
            y -= 14

        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(320, y, "Grand Total:")
        pdf.drawRightString(545, y, f"{invoice.total_amount:.2f}")
        y -= 25

        # Footer Message & Terms
        if terms:
            pdf.setFont("Helvetica", 7)
            pdf.setFillColorRGB(0.35, 0.35, 0.35)
            terms_text = f"Terms & Conditions: {terms}"[:120]
            pdf.drawCentredString(297, 82, terms_text)

        if footer_msg:
            pdf.setFont("Helvetica-Oblique", 8)
            pdf.setFillColorRGB(0.3, 0.3, 0.3)
            pdf.drawCentredString(297, 70, footer_msg)

        # Muniim Footer & Branding
        pdf.setLineWidth(0.4)
        pdf.setStrokeColorRGB(0.85, 0.85, 0.85)
        pdf.line(160, 56, 435, 56)

        pdf.setFont("Helvetica-Bold", 10)
        pdf.setFillColorRGB(0.12, 0.12, 0.12)
        pdf.drawCentredString(297, 43, "THANK YOU")

        pdf.setFont("Helvetica", 8)
        pdf.setFillColorRGB(0.35, 0.35, 0.35)
        pdf.drawCentredString(297, 31, "for visiting the muniim website www.muniim.com")

        pdf.setFont("Helvetica", 7.5)
        pdf.setFillColorRGB(0.45, 0.45, 0.45)
        pdf.drawCentredString(297, 20, "This invoice is generated by Muniim - www.muniim.com")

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

            if product.tracking_type == "BATCH_EXPIRY" and not batch:
                raise DjangoValidationError(f"Batch selection is required for batch-tracked product '{product.name}'.")

            if batch and batch.is_expired:
                raise DjangoValidationError(
                    f"Batch {batch.batch_number} has expired on {batch.expiry_date} and cannot be sold."
                )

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