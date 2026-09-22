from django.db import models, transaction
from django.db.models import Q
from core.models import TenantModel
from core.utils import generate_sequential_code


class ProductTrackingType(models.TextChoices):
    STANDARD = "STANDARD", "Standard"
    BATCH_EXPIRY = "BATCH_EXPIRY", "Batch & Expiry"
    SERIAL = "SERIAL", "Serial"


class Category(TenantModel):
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Categories"
        constraints = [
            models.UniqueConstraint(
                fields=["business", "name"],
                condition=Q(is_active=True),
                name="unique_active_category_per_business",
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.business.name})"


class Unit(TenantModel):
    name = models.CharField(max_length=50)
    short_name = models.CharField(max_length=20)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "short_name"],
                condition=Q(is_active=True),
                name="unique_active_unit_per_business",
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.short_name})"


class Product(TenantModel):
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
    )
    unit = models.ForeignKey(
        Unit,
        on_delete=models.PROTECT,
        related_name="products",
    )
    name = models.CharField(max_length=150)
    sku = models.CharField(max_length=50)
    barcode = models.CharField(max_length=50, blank=True, null=True)
    purchase_price = models.DecimalField(max_digits=12, decimal_places=2)
    selling_price = models.DecimalField(max_digits=12, decimal_places=2)
    mrp = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    reorder_level = models.PositiveIntegerField(default=10)
    tracking_type = models.CharField(
        max_length=20,
        choices=ProductTrackingType.choices,
        default=ProductTrackingType.STANDARD,
    )
    description = models.TextField(blank=True, null=True)
    attributes = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "sku"],
                condition=Q(is_active=True),
                name="unique_active_product_sku_per_business",
            ),
            models.UniqueConstraint(
                fields=["business", "barcode"],
                condition=Q(is_active=True, barcode__isnull=False),
                name="unique_active_product_barcode_per_business",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.sku:
            self.sku = generate_sequential_code(Product, "sku", "PRD")
        super().save(*args, **kwargs)
        if not self.is_active:
            self.stock_balances.filter(is_active=True).update(is_active=False, quantity=0)
            self.batches.filter(is_active=True).update(is_active=False, current_quantity=0)

    def soft_delete(self, user=None):
        with transaction.atomic():
            self.is_active = False
            update_fields = ["is_active"]
            if user:
                self.updated_by = user
                update_fields.append("updated_by")
            self.save(update_fields=update_fields)
            self.stock_balances.filter(is_active=True).update(is_active=False, quantity=0)
            self.batches.filter(is_active=True).update(is_active=False, current_quantity=0)

    @property
    def current_stock(self):
        if not self.is_active:
            return 0
        if hasattr(self, "_current_stock"):
            return self._current_stock
        total = self.stock_balances.filter(is_active=True).aggregate(
            total=models.Sum("quantity")
        )["total"]
        return total or 0

    @current_stock.setter
    def current_stock(self, value):
        self._current_stock = value

    @property
    def is_low_stock(self) -> bool:
        if not self.is_active:
            return False
        return self.current_stock <= self.reorder_level

    @property
    def stock_status(self) -> str:
        if not self.is_active or self.current_stock <= 0:
            return "OUT_OF_STOCK"
        elif self.current_stock <= self.reorder_level:
            return "LOW_STOCK"
        return "IN_STOCK"

    def __str__(self):
        return f"{self.name} ({self.sku})"