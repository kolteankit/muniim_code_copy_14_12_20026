import uuid
import datetime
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
    prescription = models.ForeignKey(
        "pharmacy.Prescription",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoices",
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
            self.invoice_number = generate_sequential_code(
                Invoice, "invoice_number", f"INV-{year}"
            )
        super().save(*args, **kwargs)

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
        "pharmacy.ProductBatch",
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

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.invoice.invoice_number} - {self.product.name} (x{self.quantity})"