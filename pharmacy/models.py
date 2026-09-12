import uuid
from datetime import date
from django.db import models
from django.db.models import Q
from core.models import AuditModel, TenantModel


class ScheduleType(models.TextChoices):
    NONE = "NONE", "None / OTC"
    SCHEDULE_H = "SCHEDULE_H", "Schedule H"
    SCHEDULE_H1 = "SCHEDULE_H1", "Schedule H1"
    SCHEDULE_X = "SCHEDULE_X", "Schedule X"
    NARCOTIC = "NARCOTIC", "Narcotic"


class MedicineProfile(TenantModel):
    product = models.OneToOneField(
        "catalog.Product",
        on_delete=models.CASCADE,
        related_name="medicine_profile",
    )
    dosage_form = models.CharField(max_length=50)  # e.g., Tablet, Syrup, Injection, Capsule
    strength = models.CharField(max_length=50, blank=True, null=True)  # e.g., 500mg, 10ml
    composition = models.TextField(blank=True, null=True)
    schedule_type = models.CharField(
        max_length=20,
        choices=ScheduleType.choices,
        default=ScheduleType.NONE,
    )
    requires_prescription = models.BooleanField(default=False)
    storage_temperature = models.CharField(max_length=50, blank=True, null=True)

    def __str__(self):
        return f"{self.product.name} Profile ({self.dosage_form})"


class ProductBatch(TenantModel):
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
        verbose_name_plural = "Product Batches"
        constraints = [
            models.UniqueConstraint(
                fields=["business", "product", "location", "batch_number"],
                condition=Q(is_active=True),
                name="unique_active_product_batch_per_location",
            )
        ]

    @property
    def is_expired(self):
        return self.expiry_date < date.today()

    def __str__(self):
        return f"{self.product.name} [Batch: {self.batch_number}] Exp: {self.expiry_date}"


class Prescription(TenantModel):
    doctor_name = models.CharField(max_length=150)
    doctor_registration_no = models.CharField(max_length=50, blank=True, null=True)
    patient_name = models.CharField(max_length=150)
    patient_phone = models.CharField(max_length=20, blank=True, null=True)
    patient_age = models.PositiveIntegerField(blank=True, null=True)
    patient_gender = models.CharField(max_length=10, blank=True, null=True)
    prescription_date = models.DateField()
    notes = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ["-prescription_date"]

    def __str__(self):
        return f"Prescription for {self.patient_name} by Dr. {self.doctor_name}"


class PrescriptionItem(AuditModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    prescription = models.ForeignKey(
        Prescription,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="prescription_items",
    )
    dosage = models.CharField(max_length=100, blank=True, null=True)  # e.g., 1-0-1
    frequency = models.CharField(max_length=50, blank=True, null=True)
    duration_days = models.PositiveIntegerField(blank=True, null=True)
    quantity = models.PositiveIntegerField()

    def __str__(self):
        return f"{self.product.name} ({self.quantity}) for {self.prescription.patient_name}"
