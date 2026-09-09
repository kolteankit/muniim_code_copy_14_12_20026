from django.db import models
from django.conf import settings
from core.utils import generate_sequential_code

# Create your models here.
class BasePartner(models.Model):
    """
    Common fields shared by Customer and Supplier.
    """

    name = models.CharField(max_length=150)
    email = models.EmailField(unique=True,blank=True, null=True)
    phone = models.CharField(max_length=15, unique=True)
    gst_number = models.CharField(max_length=20, unique=True,blank=True, null=True)

    address = models.TextField(blank=True, null=True)

    city = models.CharField(max_length=100,blank=True, null=True)
    state = models.CharField(max_length=100)
    country = models.CharField(max_length=100, default="India")

    pincode = models.CharField(max_length=10,blank=True, null=True)

    is_active = models.BooleanField(default=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="%(class)s_created"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Customer(BasePartner):

    customer_code = models.CharField(
        max_length=20,
        unique=True,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.customer_code:
            self.customer_code = generate_sequential_code(Customer, "customer_code", "CUST")
        super().save(*args, **kwargs)


    def __str__(self):
        return f"{self.customer_code} - {self.name}"


class Supplier(BasePartner):

    supplier_code = models.CharField(
        max_length=20,
        unique=True
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.supplier_code} - {self.name}"


