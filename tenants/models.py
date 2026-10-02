import uuid
from django.db import models, transaction
from django.conf import settings
from django.db.models import Q


class IndustryType(models.TextChoices):
    GENERAL_RETAIL = "GENERAL_RETAIL", "General Retail"
    PHARMACY = "PHARMACY", "Pharmacy"
    FMCG_GROCERY = "FMCG_GROCERY", "FMCG / Grocery"
    APPAREL = "APPAREL", "Apparel & Fashion"
    ELECTRONICS = "ELECTRONICS", "Electronics"
    RESTAURANT = "RESTAURANT", "Restaurant / F&B"


DEFAULT_FEATURES = {
    IndustryType.GENERAL_RETAIL: {
        "track_batches": False,
        "track_expiry": False,
        "has_prescriptions": False,
        "has_variants": False,
        "track_serials": False,
    },
    IndustryType.PHARMACY: {
        "track_batches": True,
        "track_expiry": True,
        "has_prescriptions": True,
        "has_variants": False,
        "track_serials": False,
    },
    IndustryType.FMCG_GROCERY: {
        "track_batches": True,
        "track_expiry": True,
        "has_prescriptions": False,
        "has_variants": False,
        "track_serials": False,
    },
    IndustryType.APPAREL: {
        "track_batches": False,
        "track_expiry": False,
        "has_prescriptions": False,
        "has_variants": True,
        "track_serials": False,
    },
    IndustryType.ELECTRONICS: {
        "track_batches": False,
        "track_expiry": False,
        "has_prescriptions": False,
        "has_variants": False,
        "track_serials": True,
    },
    IndustryType.RESTAURANT: {
        "track_batches": True,
        "track_expiry": True,
        "has_prescriptions": False,
        "has_variants": False,
        "track_serials": False,
    },
}


class MemberRole(models.TextChoices):
    OWNER = "OWNER", "Owner"
    MANAGER = "MANAGER", "Manager"
    STAFF = "STAFF", "Staff"


class LocationType(models.TextChoices):
    STORE = "STORE", "Store"
    WAREHOUSE = "WAREHOUSE", "Warehouse"


class BusinessStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    SUSPENDED = "SUSPENDED", "Suspended"
    ARCHIVED = "ARCHIVED", "Archived"
    DELETED = "DELETED", "Deleted"


def business_logo_upload_path(instance, filename):
    ext = filename.split('.')[-1]
    return f"businesses/{instance.id}/logo.{ext}"


def business_qr_upload_path(instance, filename):
    ext = filename.split('.')[-1]
    return f"businesses/{instance.id}/qr.{ext}"


class Business(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="owned_businesses"
    )
    name = models.CharField(max_length=150)
    industry_type = models.CharField(
        max_length=20,
        choices=IndustryType.choices,
        default=IndustryType.GENERAL_RETAIL
    )
    features = models.JSONField(default=dict, blank=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    website = models.URLField(max_length=255, blank=True, null=True)
    address_line1 = models.CharField(max_length=200, blank=True, null=True)
    address_line2 = models.CharField(max_length=200, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    pincode = models.CharField(max_length=10, blank=True, null=True)
    gstin = models.CharField(max_length=20, blank=True, null=True)
    logo = models.ImageField(upload_to=business_logo_upload_path, blank=True, null=True)
    logo_url = models.URLField(blank=True, null=True)
    qr_code = models.ImageField(upload_to=business_qr_upload_path, blank=True, null=True)
    qr_code_url = models.URLField(blank=True, null=True)
    currency = models.CharField(max_length=10, default="INR")
    timezone = models.CharField(max_length=50, default="Asia/Kolkata")
    status = models.CharField(
        max_length=20,
        choices=BusinessStatus.choices,
        default=BusinessStatus.ACTIVE,
        db_index=True
    )
    is_active = models.BooleanField(default=True)
    suspended_at = models.DateTimeField(null=True, blank=True)
    suspension_reason = models.TextField(null=True, blank=True)
    archived_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Businesses"

    def has_feature(self, feature_name: str) -> bool:
        if isinstance(self.features, dict) and feature_name in self.features:
            return bool(self.features[feature_name])
        defaults = DEFAULT_FEATURES.get(self.industry_type, {})
        return bool(defaults.get(feature_name, False))

    @property
    def is_pharmacy(self):
        return self.industry_type == IndustryType.PHARMACY or self.has_feature("has_prescriptions")

    def save(self, *args, **kwargs):
        if not self.features:
            self.features = DEFAULT_FEATURES.get(self.industry_type, {}).copy()
        super().save(*args, **kwargs)
        if not self.is_active and self.pk:
            self.locations.filter(is_active=True).update(is_active=False)

    def __str__(self):
        return self.name


class BusinessMember(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE,
        related_name="members"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="business_memberships"
    )
    role = models.CharField(
        max_length=10,
        choices=MemberRole.choices,
        default=MemberRole.STAFF
    )
    is_active = models.BooleanField(default=True)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-joined_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "user"],
                name="unique_business_member"
            )
        ]

    def __str__(self):
        return f"{self.user} - {self.business.name} ({self.role})"


class Location(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE,
        related_name="locations"
    )
    name = models.CharField(max_length=150)
    type = models.CharField(
        max_length=20,
        choices=LocationType.choices,
        default=LocationType.STORE
    )
    address_line1 = models.CharField(max_length=200, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    pincode = models.CharField(max_length=10, blank=True, null=True)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["business"],
                condition=Q(is_default=True, is_active=True),
                name="unique_active_default_location_per_business"
            )
        ]

    def save(self, *args, **kwargs):
        with transaction.atomic():
            if self.is_default and self.is_active:
                # Clear default on other locations of this business
                Location.objects.filter(
                    business=self.business,
                    is_default=True
                ).exclude(pk=self.pk).update(is_default=False)
            super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.get_type_display()}) - {self.business.name}"
