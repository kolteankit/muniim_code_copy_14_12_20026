from django.db import models
from core.models import AuditModel
from partners.models import Customer
from catalog.models import Product
import datetime
from core.utils import generate_sequential_code

# Create your models here.

class Invoice(AuditModel):
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="invoices"
    )

    invoice_number = models.CharField(
        max_length=30,
        unique=True,
        blank=True,
    )

    invoice_date = models.DateField()

    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    remarks = models.TextField(
        blank=True,
        null=True
    )
    def save(self, *args, **kwargs):
        if not self.invoice_number:
            year = datetime.date.today().year
            self.invoice_number = generate_sequential_code(
                Invoice, "invoice_number", f"INV-{year}"
            )
        super().save(*args, **kwargs)

    def __str__(self):
        return self.invoice_number


class InvoiceItem(AuditModel):
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        related_name="items"
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="invoice_items"
    )

    quantity = models.PositiveIntegerField()

    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    def __str__(self):
        return f"{self.invoice.invoice_number} - {self.product.name}"