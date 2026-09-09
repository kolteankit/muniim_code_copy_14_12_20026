from django.db import models
from core.models import AuditModel
from django.db.models import Q
from core.utils import generate_sequential_code


class Category(AuditModel):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(
                fields=['name'],
                condition=Q(is_active=True),
                name='unique_active_category_name'
            )
        ]

    def __str__(self):
        return self.name


class Unit(AuditModel):
    name = models.CharField(max_length=50)
    symbol = models.CharField(max_length=10,blank=True, null=True)

    class Meta:
        ordering = ['name']


    def __str__(self):
        return f"{self.name} ({self.symbol})"


class Product(AuditModel):
    name = models.CharField(max_length=150)
    sku = models.CharField(max_length=50, unique=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products')
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT, related_name='products')
    purchase_price = models.DecimalField(max_digits=10, decimal_places=2)
    selling_price = models.DecimalField(max_digits=10, decimal_places=2)
    current_stock = models.PositiveIntegerField(default=0)
    reorder_level = models.PositiveIntegerField(default=10)
    barcode = models.CharField(max_length=50, unique=True, blank=True, null=True)
    description = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.sku:
            self.sku = generate_sequential_code(Product, "sku", "PRD")
        super().save(*args, **kwargs)


    @property
    def is_low_stock(self):
        return self.current_stock <= self.reorder_level

    def __str__(self):
        return f"{self.name} ({self.sku})"