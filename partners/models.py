from django.db import models
from django.db.models import Q
from core.models import TenantModel
from core.utils import generate_sequential_code


class BasePartner(TenantModel):
    """
    Common fields shared by Customer and Supplier scoped to TenantModel (business).
    """
    name = models.CharField(max_length=150)
    email = models.EmailField(blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    gst_number = models.CharField(max_length=20, blank=True, null=True)

    address = models.TextField(blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    country = models.CharField(max_length=100, default="India")
    pincode = models.CharField(max_length=10, blank=True, null=True)

    class Meta:
        abstract = True


class Customer(BasePartner):
    customer_code = models.CharField(
        max_length=30,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "customer_code"],
                condition=Q(is_active=True),
                name="unique_active_customer_code_per_business",
            )
        ]

    def save(self, *args, **kwargs):
        if not self.customer_code:
            self.customer_code = generate_sequential_code(Customer, "customer_code", "CUST")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.customer_code} - {self.name}"


class Supplier(BasePartner):
    supplier_code = models.CharField(
        max_length=30,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "supplier_code"],
                condition=Q(is_active=True),
                name="unique_active_supplier_code_per_business",
            )
        ]

    def save(self, *args, **kwargs):
        if not self.supplier_code:
            self.supplier_code = generate_sequential_code(Supplier, "supplier_code", "SUP")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.supplier_code} - {self.name}"
