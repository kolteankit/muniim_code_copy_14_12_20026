import uuid
import datetime
from django.db import models
from django.db.models import Q
from django.conf import settings
from core.models import AuditModel, TenantModel


class StockMovementType(models.TextChoices):
    PURCHASE_IN = "PURCHASE_IN", "Purchase In"
    SALE_OUT = "SALE_OUT", "Sale Out"
    ADJUSTMENT_IN = "ADJUSTMENT_IN", "Adjustment In"
    ADJUSTMENT_OUT = "ADJUSTMENT_OUT", "Adjustment Out"
    TRANSFER_IN = "TRANSFER_IN", "Transfer In"
    TRANSFER_OUT = "TRANSFER_OUT", "Transfer Out"
    RETURN_IN = "RETURN_IN", "Return In"


class Batch(TenantModel):
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="batches",
    )
    location = models.ForeignKey(
        "tenants.Location",
        on_delete=models.PROTECT,
        related_name="batches",
    )
    batch_number = models.CharField(max_length=50)
    manufacture_date = models.DateField(blank=True, null=True)
    expiry_date = models.DateField()
    purchase_price = models.DecimalField(max_digits=12, decimal_places=2)
    selling_price = models.DecimalField(max_digits=12, decimal_places=2)
    mrp = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    initial_quantity = models.PositiveIntegerField()
    current_quantity = models.PositiveIntegerField()

    class Meta:
        ordering = ["expiry_date"]
        verbose_name_plural = "Batches"
        constraints = [
            models.UniqueConstraint(
                fields=["business", "product", "location", "batch_number"],
                condition=Q(is_active=True),
                name="unique_active_batch_per_location",
            )
        ]

    @property
    def is_expired(self):
        return self.expiry_date < datetime.date.today()

    def __str__(self):
        return f"{self.product.name} [Batch: {self.batch_number}] Exp: {self.expiry_date}"


class StockBalance(TenantModel):
    location = models.ForeignKey(
        "tenants.Location",
        on_delete=models.PROTECT,
        related_name="stock_balances",
    )
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="stock_balances",
    )
    quantity = models.IntegerField(default=0)
    reserved_quantity = models.IntegerField(default=0)

    class Meta:
        ordering = ["location", "product"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "location", "product"],
                name="unique_stock_balance",
            )
        ]

    @property
    def available_quantity(self):
        return max(0, self.quantity - self.reserved_quantity)

    def __str__(self):
        return f"{self.product.name} @ {self.location.name}: {self.quantity}"


class StockMovement(AuditModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    business = models.ForeignKey(
        "tenants.Business",
        on_delete=models.CASCADE,
        related_name="stock_movements",
    )
    location = models.ForeignKey(
        "tenants.Location",
        on_delete=models.PROTECT,
        related_name="stock_movements",
    )
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="stock_movements",
    )
    batch = models.ForeignKey(
        Batch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_movements",
    )
    movement_type = models.CharField(
        max_length=30,
        choices=StockMovementType.choices,
    )
    quantity = models.PositiveIntegerField()
    before_quantity = models.IntegerField()
    after_quantity = models.IntegerField()
    source_type = models.CharField(max_length=50)  # e.g., PURCHASE, SALE, ADJUSTMENT, TRANSFER
    source_id = models.UUIDField(null=True, blank=True)
    reason = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.movement_type} {self.quantity} {self.product.name} @ {self.location.name}"