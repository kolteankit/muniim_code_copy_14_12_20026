from django.db import models
from core.models import AuditModel
from catalog.models import Product


class StockTransaction(AuditModel):
    TRANSACTION_TYPES = (('IN', 'Stock In'), ('OUT', 'Stock Out'))
    REFERENCE_TYPES = (
        ('purchase', 'Purchase'),
        ('sale', 'Sale'),
        ('adjustment', 'Adjustment'),
    )

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='stock_transactions')
    transaction_type = models.CharField(max_length=3, choices=TRANSACTION_TYPES)
    quantity = models.PositiveIntegerField()
    reference_type = models.CharField(max_length=20, choices=REFERENCE_TYPES)
    reference_id = models.PositiveIntegerField()
    transaction_date = models.DateTimeField(auto_now_add=True)
    opening_stock = models.IntegerField()
    closing_stock = models.PositiveIntegerField()
    remarks = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.product.sku} {self.transaction_type} {self.quantity}"