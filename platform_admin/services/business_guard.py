from django.utils import timezone
from django.db import transaction
from tenants.models import Business, BusinessStatus
from inventory.models import Batch


class BusinessGuardService:
    @staticmethod
    def validate_feature_toggle(business: Business, new_features: dict) -> tuple[bool, str]:
        """
        Guards against inventory corruption when feature flags are modified.
        Blocks disabling batch tracking if non-zero active stock batches exist.
        """
        current_features = business.features or {}
        
        # Check if attempting to disable batch tracking
        was_tracking_batches = current_features.get("track_batches", False)
        will_track_batches = new_features.get("track_batches", was_tracking_batches)
        
        if was_tracking_batches and not will_track_batches:
            active_batches_exist = Batch.objects.filter(
                business=business,
                is_active=True,
                current_quantity__gt=0
            ).exists()
            
            if active_batches_exist:
                return False, "Cannot disable batch tracking while active stock batches with quantity > 0 exist in this store. Clear or adjust inventory batches first."
        
        return True, ""

    @staticmethod
    @transaction.atomic
    def tombstone_business(business: Business, reason: str = "") -> Business:
        """
        Performs compliant deletion under Indian GST and statutory accounting laws:
        - Marks business as DELETED and is_active=False
        - Anonymizes Personal Identifiable Information (PII)
        - Leaves invoices, tax ledgers, and inventory records intact for 6-year retention
        """
        business.status = BusinessStatus.DELETED
        business.is_active = False
        business.deleted_at = timezone.now()
        business.suspension_reason = reason or "Permanent deletion requested and executed."
        
        # Anonymize PII
        business.phone = None
        business.email = f"deleted_{business.id}@anonymized.muniim.internal"
        business.save(update_fields=["status", "is_active", "deleted_at", "suspension_reason", "phone", "email"])
        
        # Deactivate locations and memberships
        business.locations.filter(is_active=True).update(is_active=False)
        business.members.filter(is_active=True).update(is_active=False)

        return business

