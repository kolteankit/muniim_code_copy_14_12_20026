from django.contrib import admin
from .models import MedicineProfile, ProductBatch, Prescription, PrescriptionItem


@admin.register(MedicineProfile)
class MedicineProfileAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "dosage_form", "strength", "schedule_type", "requires_prescription", "business")
    list_filter = ("dosage_form", "schedule_type", "requires_prescription", "business")
    search_fields = ("product__name", "dosage_form", "composition")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(ProductBatch)
class ProductBatchAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "batch_number", "location", "expiry_date", "current_quantity", "is_active", "business")
    list_filter = ("is_active", "location", "business")
    search_fields = ("batch_number", "product__name")
    readonly_fields = ("id", "created_at", "updated_at")


class PrescriptionItemInline(admin.TabularInline):
    model = PrescriptionItem
    extra = 1
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = ("id", "doctor_name", "patient_name", "prescription_date", "business")
    list_filter = ("prescription_date", "business")
    search_fields = ("doctor_name", "patient_name", "patient_phone")
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = [PrescriptionItemInline]
