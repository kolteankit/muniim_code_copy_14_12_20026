import uuid
from datetime import timedelta
from django.db import models
from django.utils import timezone
from django.contrib.auth.hashers import make_password, check_password


class PlatformRole(models.TextChoices):
    PLATFORM_OWNER = "PLATFORM_OWNER", "Platform Owner"
    SECURITY_ADMIN = "SECURITY_ADMIN", "Security Admin"
    OPERATIONS_ADMIN = "OPERATIONS_ADMIN", "Operations Admin"
    SUPPORT_ADMIN = "SUPPORT_ADMIN", "Support Admin"
    FINANCE_ADMIN = "FINANCE_ADMIN", "Finance / Billing Admin"
    ANALYTICS_ADMIN = "ANALYTICS_ADMIN", "Analytics Admin"
    READ_ONLY_ADMIN = "READ_ONLY_ADMIN", "Read-Only Admin"


# Permission keys mapped to each role
ROLE_PERMISSIONS_MAP = {
    PlatformRole.PLATFORM_OWNER: [
        "dashboard.read", "business.read", "business.suspend", "business.activate",
        "business.archive", "business.features", "business.delete", "user.read",
        "user.deactivate", "user.activate", "admin.read", "admin.invite", "admin.manage",
        "rbac.read", "rbac.manage", "audit.read", "approval.read", "approval.decide",
        "operations.read", "operations.manage", "alerts.read", "alerts.manage",
        "exports.request", "exports.read", "exports.download", "plans.read",
        "plans.manage", "subscriptions.read", "subscriptions.manage", "analytics.read",
    ],
    PlatformRole.SECURITY_ADMIN: [
        "dashboard.read", "business.read", "user.read", "admin.read", "admin.invite",
        "admin.manage", "rbac.read", "rbac.manage", "audit.read", "approval.read",
        "approval.decide", "alerts.read", "alerts.manage", "analytics.read",
    ],
    PlatformRole.OPERATIONS_ADMIN: [
        "dashboard.read", "business.read", "business.suspend", "business.activate",
        "operations.read", "operations.manage", "alerts.read", "alerts.manage",
        "audit.read", "analytics.read",
    ],
    PlatformRole.SUPPORT_ADMIN: [
        "dashboard.read", "business.read", "user.read", "alerts.read",
        "audit.read",
    ],
    PlatformRole.FINANCE_ADMIN: [
        "dashboard.read", "business.read", "plans.read", "plans.manage",
        "subscriptions.read", "subscriptions.manage", "analytics.read", "exports.read",
    ],
    PlatformRole.ANALYTICS_ADMIN: [
        "dashboard.read", "business.read", "user.read", "analytics.read",
        "exports.read",
    ],
    PlatformRole.READ_ONLY_ADMIN: [
        "dashboard.read", "business.read", "user.read", "audit.read",
        "operations.read", "alerts.read", "plans.read", "subscriptions.read",
        "analytics.read",
    ],
}


class PlatformAdmin(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, db_index=True)
    full_name = models.CharField(max_length=150)
    password_hash = models.CharField(max_length=255)
    role = models.CharField(
        max_length=30,
        choices=PlatformRole.choices,
        default=PlatformRole.READ_ONLY_ADMIN,
        db_index=True,
    )
    is_active = models.BooleanField(default=True)
    mfa_enabled = models.BooleanField(default=False)
    mfa_secret = models.CharField(max_length=128, blank=True, null=True)
    failed_login_count = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    last_login_at = models.DateTimeField(null=True, blank=True)
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)
    created_by = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='created_admins'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Platform Admin"
        verbose_name_plural = "Platform Admins"

    def __str__(self):
        return f"{self.full_name} ({self.email}) - {self.get_role_display()}"

    def set_password(self, raw_password: str):
        self.password_hash = make_password(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password(raw_password, self.password_hash)

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False

    @property
    def is_locked(self) -> bool:
        if self.locked_until and self.locked_until > timezone.now():
            return True
        return False

    @property
    def permissions(self) -> list:
        return ROLE_PERMISSIONS_MAP.get(self.role, [])

    def has_perm(self, perm_key: str) -> bool:
        if not self.is_active or self.is_locked:
            return False
        if self.role == PlatformRole.PLATFORM_OWNER:
            return True
        return perm_key in self.permissions


class PlatformAdminSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    admin = models.ForeignKey(
        PlatformAdmin,
        on_delete=models.CASCADE,
        related_name='sessions'
    )
    session_token_hash = models.CharField(max_length=128, unique=True, db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True, default='')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_active_at = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def is_expired(self) -> bool:
        return timezone.now() >= self.expires_at


class AuditCategory(models.TextChoices):
    AUTH = "AUTH", "Authentication"
    ADMIN = "ADMIN", "Administration"
    DATA = "DATA", "Data Access"
    CONFIG = "CONFIG", "Configuration"
    SECURITY = "SECURITY", "Security"
    BILLING = "BILLING", "Billing & SaaS"


class AuditOutcome(models.TextChoices):
    SUCCESS = "SUCCESS", "Success"
    DENIED = "DENIED", "Denied"
    FAILED = "FAILED", "Failed"


class RiskLevel(models.TextChoices):
    LOW = "LOW", "Low"
    MEDIUM = "MEDIUM", "Medium"
    HIGH = "HIGH", "High"
    CRITICAL = "CRITICAL", "Critical"


class PlatformAuditLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        PlatformAdmin,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='audit_logs'
    )
    actor_email = models.CharField(max_length=254, db_index=True)
    actor_role = models.CharField(max_length=50, blank=True, default='')
    category = models.CharField(
        max_length=20,
        choices=AuditCategory.choices,
        default=AuditCategory.ADMIN,
        db_index=True
    )
    action = models.CharField(max_length=100, db_index=True)
    outcome = models.CharField(
        max_length=20,
        choices=AuditOutcome.choices,
        default=AuditOutcome.SUCCESS,
        db_index=True
    )
    risk_level = models.CharField(
        max_length=20,
        choices=RiskLevel.choices,
        default=RiskLevel.LOW,
        db_index=True
    )
    target_type = models.CharField(max_length=60, db_index=True)
    target_id = models.CharField(max_length=100, null=True, blank=True, db_index=True)
    business = models.ForeignKey(
        'tenants.Business',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='platform_audit_logs'
    )
    reason = models.TextField(blank=True, default='')
    before_state = models.JSONField(null=True, blank=True)
    after_state = models.JSONField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True, default='')
    occurred_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-occurred_at']
        indexes = [
            models.Index(fields=['category', '-occurred_at']),
            models.Index(fields=['action', '-occurred_at']),
            models.Index(fields=['business', '-occurred_at']),
        ]

    def __str__(self):
        return f"[{self.category}] {self.action} by {self.actor_email} ({self.outcome})"


class ApprovalStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"
    CANCELLED = "CANCELLED", "Cancelled"
    EXECUTED = "EXECUTED", "Executed"
    FAILED = "FAILED", "Failed"


class ApprovalRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    action_type = models.CharField(max_length=100, db_index=True)
    risk_level = models.CharField(
        max_length=20,
        choices=RiskLevel.choices,
        default=RiskLevel.CRITICAL
    )
    target_type = models.CharField(max_length=60)
    target_id = models.CharField(max_length=100, null=True, blank=True)
    business = models.ForeignKey(
        'tenants.Business',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approval_requests'
    )
    payload = models.JSONField(default=dict)
    reason = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.PENDING,
        db_index=True
    )
    requested_by = models.ForeignKey(
        PlatformAdmin,
        on_delete=models.PROTECT,
        related_name='approval_requests_submitted'
    )
    requested_at = models.DateTimeField(auto_now_add=True)
    approver = models.ForeignKey(
        PlatformAdmin,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approval_requests_decided'
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.TextField(blank=True, default='')
    expires_at = models.DateTimeField(null=True, blank=True)
    executed_at = models.DateTimeField(null=True, blank=True)
    execution_result = models.JSONField(null=True, blank=True)

    class Meta:
        ordering = ['-requested_at']

    def __str__(self):
        return f"Approval {self.action_type} ({self.status}) requested by {self.requested_by.email}"


class BillingInterval(models.TextChoices):
    MONTHLY = "MONTHLY", "Monthly"
    YEARLY = "YEARLY", "Yearly"


class PlanStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    ACTIVE = "ACTIVE", "Active"
    RETIRED = "RETIRED", "Retired"


class Plan(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=50, unique=True, db_index=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, default='')
    status = models.CharField(
        max_length=20,
        choices=PlanStatus.choices,
        default=PlanStatus.ACTIVE,
        db_index=True
    )
    billing_interval = models.CharField(
        max_length=20,
        choices=BillingInterval.choices,
        default=BillingInterval.MONTHLY
    )
    price_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    currency = models.CharField(max_length=10, default="INR")
    trial_days = models.PositiveIntegerField(default=14)
    limits = models.JSONField(default=dict, blank=True)
    entitlements = models.JSONField(default=dict, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['sort_order', 'name']

    def __str__(self):
        return f"{self.name} ({self.code}) - {self.price_amount} {self.currency}/{self.billing_interval}"


class SubscriptionStatus(models.TextChoices):
    TRIAL = "TRIAL", "Trial"
    ACTIVE = "ACTIVE", "Active"
    PAST_DUE = "PAST_DUE", "Past Due"
    CANCELLED = "CANCELLED", "Cancelled"
    EXPIRED = "EXPIRED", "Expired"


class Subscription(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    business = models.OneToOneField(
        'tenants.Business',
        on_delete=models.PROTECT,
        related_name='subscription'
    )
    plan = models.ForeignKey(
        Plan,
        on_delete=models.PROTECT,
        related_name='subscriptions'
    )
    status = models.CharField(
        max_length=20,
        choices=SubscriptionStatus.choices,
        default=SubscriptionStatus.TRIAL,
        db_index=True
    )
    trial_starts_at = models.DateTimeField(null=True, blank=True)
    trial_ends_at = models.DateTimeField(null=True, blank=True)
    current_period_start = models.DateTimeField(null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=255, blank=True, null=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    changed_by = models.ForeignKey(
        PlatformAdmin,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='subscriptions_changed'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.business.name} - {self.plan.name} ({self.status})"

    @property
    def is_trial_active(self) -> bool:
        if self.status == SubscriptionStatus.TRIAL and self.trial_ends_at:
            return timezone.now() <= self.trial_ends_at
        return False


class IncidentSeverity(models.TextChoices):
    SEV1 = "SEV1", "SEV1 - Critical Outage"
    SEV2 = "SEV2", "SEV2 - Major Degradation"
    SEV3 = "SEV3", "SEV3 - Minor Issue"
    SEV4 = "SEV4", "SEV4 - Low Impact"


class IncidentStatus(models.TextChoices):
    OPEN = "OPEN", "Open"
    INVESTIGATING = "INVESTIGATING", "Investigating"
    MITIGATED = "MITIGATED", "Mitigated"
    RESOLVED = "RESOLVED", "Resolved"
    CLOSED = "CLOSED", "Closed"


class PlatformIncident(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    incident_number = models.CharField(max_length=30, unique=True, db_index=True)
    title = models.CharField(max_length=200)
    description = models.TextField()
    severity = models.CharField(
        max_length=10,
        choices=IncidentSeverity.choices,
        default=IncidentSeverity.SEV3,
        db_index=True
    )
    status = models.CharField(
        max_length=20,
        choices=IncidentStatus.choices,
        default=IncidentStatus.OPEN,
        db_index=True
    )
    commander = models.ForeignKey(
        PlatformAdmin,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='incidents_commanded'
    )
    affected_services = models.JSONField(default=list, blank=True)
    updates = models.JSONField(default=list, blank=True)
    opened_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-opened_at']

    def __str__(self):
        return f"[{self.incident_number}] {self.title} ({self.status})"


class MaintenanceScope(models.TextChoices):
    FULL_PLATFORM = "FULL_PLATFORM", "Full Platform"
    PHARMACY = "PHARMACY", "Pharmacy Stores Only"
    GENERAL_RETAIL = "GENERAL_RETAIL", "Retail Stores Only"
    BUSINESS = "BUSINESS", "Single Business"


class MaintenanceWindow(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default='')
    scope = models.CharField(
        max_length=30,
        choices=MaintenanceScope.choices,
        default=MaintenanceScope.FULL_PLATFORM
    )
    target_business = models.ForeignKey(
        'tenants.Business',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='maintenance_windows'
    )
    starts_at = models.DateTimeField(db_index=True)
    ends_at = models.DateTimeField()
    user_message = models.TextField(blank=True, default='')
    is_active = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        PlatformAdmin,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='maintenance_windows_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-starts_at']

    def __str__(self):
        return f"{self.title} ({self.scope}) [{self.starts_at} to {self.ends_at}]"


class AlertSeverity(models.TextChoices):
    CRITICAL = "CRITICAL", "Critical"
    WARNING = "WARNING", "Warning"
    NOTICE = "NOTICE", "Notice"


class AlertCategory(models.TextChoices):
    SECURITY = "SECURITY", "Security"
    INFRASTRUCTURE = "INFRASTRUCTURE", "Infrastructure"
    BILLING = "BILLING", "Billing"
    PERFORMANCE = "PERFORMANCE", "Performance"
    SYSTEM = "SYSTEM", "System"


class AlertStatus(models.TextChoices):
    OPEN = "OPEN", "Open"
    ACKNOWLEDGED = "ACKNOWLEDGED", "Acknowledged"
    RESOLVED = "RESOLVED", "Resolved"
    SUPPRESSED = "SUPPRESSED", "Suppressed"


class PlatformAlert(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    severity = models.CharField(
        max_length=20,
        choices=AlertSeverity.choices,
        default=AlertSeverity.NOTICE,
        db_index=True
    )
    category = models.CharField(
        max_length=30,
        choices=AlertCategory.choices,
        default=AlertCategory.SYSTEM,
        db_index=True
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=AlertStatus.choices,
        default=AlertStatus.OPEN,
        db_index=True
    )
    source = models.CharField(max_length=100, default='system')
    dedupe_key = models.CharField(max_length=150, blank=True, db_index=True)
    occurrence_count = models.PositiveIntegerField(default=1)
    business = models.ForeignKey(
        'tenants.Business',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='platform_alerts'
    )
    first_seen_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)
    acknowledged_by = models.ForeignKey(
        PlatformAdmin,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='alerts_acknowledged'
    )
    acknowledged_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-last_seen_at']

    def __str__(self):
        return f"[{self.severity}] {self.title} ({self.status})"


class ExportType(models.TextChoices):
    BUSINESSES = "BUSINESSES", "Business Directory"
    USERS = "USERS", "User Directory"
    AUDIT_LOGS = "AUDIT_LOGS", "Audit Logs"
    INVOICES = "INVOICES", "Sales Invoices"
    PRODUCTS = "PRODUCTS", "Product Catalog"


class ExportFormat(models.TextChoices):
    CSV = "CSV", "CSV"
    JSON = "JSON", "JSON"
    XLSX = "XLSX", "Excel (XLSX)"


class ExportStatus(models.TextChoices):
    REQUESTED = "REQUESTED", "Requested"
    PENDING_APPROVAL = "PENDING_APPROVAL", "Pending Approval"
    APPROVED = "APPROVED", "Approved"
    GENERATING = "GENERATING", "Generating"
    READY = "READY", "Ready"
    DOWNLOADED = "DOWNLOADED", "Downloaded"
    EXPIRED = "EXPIRED", "Expired"
    FAILED = "FAILED", "Failed"


class DataExportRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    requested_by = models.ForeignKey(
        PlatformAdmin,
        on_delete=models.PROTECT,
        related_name='data_exports_requested'
    )
    export_type = models.CharField(
        max_length=30,
        choices=ExportType.choices,
        db_index=True
    )
    scope_business = models.ForeignKey(
        'tenants.Business',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='data_exports'
    )
    filters = models.JSONField(default=dict, blank=True)
    purpose = models.TextField()
    format = models.CharField(
        max_length=10,
        choices=ExportFormat.choices,
        default=ExportFormat.CSV
    )
    is_sensitive = models.BooleanField(default=False)
    status = models.CharField(
        max_length=20,
        choices=ExportStatus.choices,
        default=ExportStatus.REQUESTED,
        db_index=True
    )
    approval_request = models.ForeignKey(
        ApprovalRequest,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='export_requests'
    )
    file_path = models.CharField(max_length=500, blank=True, default='')
    record_count = models.PositiveIntegerField(default=0)
    file_size_bytes = models.BigIntegerField(default=0)
    download_count = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Export {self.export_type} ({self.status}) by {self.requested_by.email}"
