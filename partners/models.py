from django.db import models
# Create your models here.
class BasePartner(models.Model):
    """
    Common fields shared by Customer and Supplier.
    """

    name = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=15, unique=True)
    gst_number = models.CharField(max_length=20, unique=True)

    address = models.TextField()

    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    country = models.CharField(max_length=100, default="India")

    pincode = models.CharField(max_length=10)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Customer(BasePartner):

    customer_code = models.CharField(
        max_length=20,
        unique=True
    )

    class Meta:
        ordering = ["-created_at"]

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


