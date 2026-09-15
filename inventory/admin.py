from django.contrib import admin
from .models import Batch, StockBalance, StockMovement


@admin.register(Batch)
class BatchAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "batch_number", "location", "expiry_date", "current_quantity", "is_active", "business")
    list_filter = ("expiry_date", "location", "business", "is_active")
    search_fields = ("batch_number", "product__name")


@admin.register(StockBalance)
class StockBalanceAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "location", "quantity", "reserved_quantity", "business")
    list_filter = ("location", "business")
    search_fields = ("product__name",)


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("id", "movement_type", "product", "location", "quantity", "before_quantity", "after_quantity", "created_at", "business")
    list_filter = ("movement_type", "location", "business")
    search_fields = ("product__name",)
