import uuid
import datetime
from decimal import Decimal
from django.db import models
from django.db.models import Q
from core.models import AuditModel, TenantModel
from core.utils import generate_sequential_code


class PaymentStatus(models.TextChoices):
    PAID = "PAID", "Paid"
    UNPAID = "UNPAID", "Unpaid"
    PARTIAL = "PARTIAL", "Partial"


class SaleStatus(models.TextChoices):
    COMPLETED = "COMPLETED", "Completed"
    DRAFT = "DRAFT", "Draft"
    CANCELLED = "CANCELLED", "Cancelled"


class DiscountType(models.TextChoices):
    PERCENTAGE = "PERCENTAGE", "Percentage"
    FLAT = "FLAT", "Flat"


class LogoPosition(models.TextChoices):
    LEFT = "LEFT", "Left"
    CENTER = "CENTER", "Center"
    RIGHT = "RIGHT", "Right"


class LogoSize(models.TextChoices):
    SMALL = "SMALL", "Small"
    MEDIUM = "MEDIUM", "Medium"
    LARGE = "LARGE", "Large"


class LogoSource(models.TextChoices):
    BUSINESS = "BUSINESS", "Use Business Logo"
    CUSTOM = "CUSTOM", "Upload Different Logo"
    NONE = "NONE", "No Logo"


def invoice_custom_logo_upload_path(instance, filename):
    ext = filename.split('.')[-1]
    return f"invoices/{instance.business_id}/{instance.id}/logo.{ext}"


class InvoiceSettings(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    business = models.OneToOneField(
        "tenants.Business",
        on_delete=models.CASCADE,
        related_name="invoice_settings",
    )
    show_logo = models.BooleanField(default=True)
    logo_position = models.CharField(
        max_length=10,
        choices=LogoPosition.choices,
        default=LogoPosition.LEFT,
    )
    logo_size = models.CharField(
        max_length=10,
        choices=LogoSize.choices,
        default=LogoSize.MEDIUM,
    )
    show_business_name = models.BooleanField(default=True)
    show_address = models.BooleanField(default=True)
    show_phone = models.BooleanField(default=True)
    show_email = models.BooleanField(default=True)
    show_website = models.BooleanField(default=True)
    show_gstin = models.BooleanField(default=True)
    invoice_prefix = models.CharField(max_length=20, default="INV")
    footer_message = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        default="Thank you for doing business with us.",
    )
    terms_and_conditions = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Invoice Settings ({self.business.name})"


class Tax(TenantModel):
    """Reusable tenant-scoped tax rate preset (e.g. CGST 2.5%, SGST 2.5%, IGST 5%)."""
    name = models.CharField(max_length=50)
    rate = models.DecimalField(max_digits=5, decimal_places=2)
    description = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        ordering = ["name", "rate"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "name", "rate"],
                condition=Q(is_active=True),
                name="unique_active_tax_per_business",
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.rate}%)"


class Invoice(TenantModel):
    location = models.ForeignKey(
        "tenants.Location",
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    customer = models.ForeignKey(
        "partners.Customer",
        on_delete=models.PROTECT,
        related_name="invoices",
        null=True,
        blank=True,
    )
    invoice_number = models.CharField(
        max_length=50,
        blank=True,
    )
    invoice_date = models.DateField()
    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
    )
    discount_type = models.CharField(
        max_length=20,
        choices=DiscountType.choices,
        default=DiscountType.FLAT,
    )
    discount_value = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    discount_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
    )
    tax_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
    )
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PAID,
    )
    sale_status = models.CharField(
        max_length=20,
        choices=SaleStatus.choices,
        default=SaleStatus.COMPLETED,
    )
    remarks = models.TextField(
        blank=True,
        null=True,
    )
    logo_source = models.CharField(
        max_length=10,
        choices=LogoSource.choices,
        default=LogoSource.BUSINESS,
    )
    custom_logo = models.ImageField(
        upload_to=invoice_custom_logo_upload_path,
        blank=True,
        null=True,
    )
    metadata = models.JSONField(
        default=dict,
        blank=True,
    )

    class Meta:
        ordering = ["-invoice_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "invoice_number"],
                condition=Q(is_active=True),
                name="unique_active_invoice_number_per_business",
            )
        ]

    def save(self, *args, **kwargs):
        if not self.invoice_number:
            year = datetime.date.today().year
            prefix = f"INV-{year}"
            if self.business_id:
                try:
                    from tenants.models import Business
                    biz = Business.objects.filter(id=self.business_id).first()
                    if biz and hasattr(biz, "invoice_settings") and biz.invoice_settings:
                        inv_prefix = biz.invoice_settings.invoice_prefix.strip()
                        if inv_prefix:
                            prefix = f"{inv_prefix}-{year}"
                except Exception:
                    pass
            self.invoice_number = generate_sequential_code(
                Invoice, "invoice_number", prefix
            )
        super().save(*args, **kwargs)

    @property
    def taxable_amount(self):
        """Subtotal minus total discount applied before bill-level taxes."""
        return max(Decimal("0.00"), Decimal(self.subtotal) - Decimal(self.discount_amount))

    def __str__(self):
        return f"{self.invoice_number} ({self.total_amount})"


class InvoiceItem(AuditModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="invoice_items",
    )
    batch = models.ForeignKey(
        "inventory.Batch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoice_items",
    )
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )
    discount_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
    )
    tax_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
    )
    line_total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )
    metadata = models.JSONField(
        default=dict,
        blank=True,
    )

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.invoice.invoice_number} - {self.product.name} (x{self.quantity})"


class InvoiceTax(AuditModel):
    """Snapshot of a tax rate applied to a specific invoice."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        related_name="taxes",
    )
    tax = models.ForeignKey(
        Tax,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoice_taxes",
    )
    name = models.CharField(max_length=50)
    rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.invoice.invoice_number} - {self.name} ({self.rate}%)"