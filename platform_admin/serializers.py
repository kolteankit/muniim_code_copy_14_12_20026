from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field, OpenApiTypes
from tenants.models import Business, BusinessMember, Location, IndustryType
from accounts.models import User
from .models import (
    PlatformAdmin, PlatformAdminSession, PlatformAuditLog,
    ApprovalRequest, ApprovalStatus, Plan, Subscription, PlatformIncident,
    MaintenanceWindow, PlatformAlert, DataExportRequest,
    PlatformRole, ROLE_PERMISSIONS_MAP, RiskLevel, BillingInterval
)


# ==========================================
# 1. Auth & Session Serializers
# ==========================================
class AdminLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class MFAVerifySerializer(serializers.Serializer):
    challenge_token = serializers.CharField()
    totp_code = serializers.CharField(max_length=8)


class PlatformAdminSerializer(serializers.ModelSerializer):
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = PlatformAdmin
        fields = [
            'id', 'email', 'full_name', 'role', 'is_active',
            'mfa_enabled', 'failed_login_count', 'locked_until',
            'last_login_at', 'last_login_ip', 'created_at', 'permissions'
        ]
        read_only_fields = fields

    @extend_schema_field(serializers.ListField(child=serializers.CharField()))
    def get_permissions(self, obj):
        return obj.permissions


class PlatformAdminSessionSerializer(serializers.ModelSerializer):
    admin_email = serializers.CharField(source='admin.email', read_only=True)
    admin_name = serializers.CharField(source='admin.full_name', read_only=True)

    class Meta:
        model = PlatformAdminSession
        fields = [
            'id', 'admin_email', 'admin_name', 'ip_address',
            'user_agent', 'is_active', 'created_at', 'last_active_at', 'expires_at'
        ]


class AdminTokenRefreshSerializer(serializers.Serializer):
    refresh_token = serializers.CharField(required=False, allow_blank=True, default='')


class MFASetupResponseSerializer(serializers.Serializer):
    secret = serializers.CharField()
    provisioning_uri = serializers.CharField()
    mfa_enabled = serializers.BooleanField()


class MFAEnableSerializer(serializers.Serializer):
    totp_code = serializers.CharField(max_length=8)


class MFADisableSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True)
    totp_code = serializers.CharField(max_length=8, required=False, allow_blank=True)


class InviteAdminSerializer(serializers.Serializer):
    email = serializers.EmailField()
    full_name = serializers.CharField(max_length=150)
    role = serializers.ChoiceField(choices=PlatformRole.choices)
    temporary_password = serializers.CharField(min_length=8, write_only=True)


class AssignRoleSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=PlatformRole.choices)
    reason = serializers.CharField(required=False, allow_blank=True)


# ==========================================
# 2. Business & Tenant Serializers
# ==========================================
class PlatformBusinessListSerializer(serializers.ModelSerializer):
    owner_name = serializers.CharField(source='owner.name', read_only=True)
    owner_email = serializers.CharField(source='owner.email', read_only=True)
    locations_count = serializers.IntegerField(source='locations.count', read_only=True)
    members_count = serializers.IntegerField(source='members.count', read_only=True)
    plan_name = serializers.SerializerMethodField()

    class Meta:
        model = Business
        fields = [
            'id', 'name', 'industry_type', 'status', 'is_active',
            'city', 'state', 'gstin', 'owner_name', 'owner_email',
            'locations_count', 'members_count', 'plan_name',
            'created_at', 'suspended_at', 'archived_at', 'deleted_at'
        ]

    @extend_schema_field(OpenApiTypes.STR)
    def get_plan_name(self, obj):
        if hasattr(obj, 'subscription') and obj.subscription and obj.subscription.plan:
            return obj.subscription.plan.name
        return "No Plan"


class PlatformBusinessDetailSerializer(serializers.ModelSerializer):
    owner = serializers.SerializerMethodField()
    locations = serializers.SerializerMethodField()
    members = serializers.SerializerMethodField()
    subscription = serializers.SerializerMethodField()
    monthly_sales_summary = serializers.SerializerMethodField()
    approval_history = serializers.SerializerMethodField()
    has_pending_delete_request = serializers.SerializerMethodField()
    pending_delete_request_id = serializers.SerializerMethodField()

    class Meta:
        model = Business
        fields = [
            'id', 'name', 'industry_type', 'status', 'is_active',
            'phone', 'email', 'website', 'address_line1', 'address_line2',
            'city', 'state', 'pincode', 'gstin', 'currency', 'timezone',
            'features', 'owner', 'locations', 'members', 'subscription',
            'monthly_sales_summary', 'approval_history',
            'has_pending_delete_request', 'pending_delete_request_id',
            'created_at', 'updated_at', 'suspended_at', 'suspension_reason',
            'archived_at', 'deleted_at'
        ]

    @extend_schema_field(serializers.DictField())
    def get_owner(self, obj):
        return {
            'id': str(obj.owner.id),
            'name': obj.owner.name,
            'email': obj.owner.email,
            'phone': obj.owner.phone,
        }

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_locations(self, obj):
        return [
            {
                'id': str(loc.id),
                'name': loc.name,
                'type': loc.type,
                'city': loc.city,
                'is_default': loc.is_default,
                'is_active': loc.is_active,
            }
            for loc in obj.locations.all()
        ]

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_members(self, obj):
        return [
            {
                'id': str(m.id),
                'user_id': str(m.user.id),
                'name': m.user.name,
                'email': m.user.email,
                'role': m.role,
                'is_active': m.is_active,
                'joined_at': m.joined_at,
            }
            for m in obj.members.select_related('user').all()
        ]

    @extend_schema_field(serializers.DictField(allow_null=True))
    def get_subscription(self, obj):
        if hasattr(obj, 'subscription') and obj.subscription:
            sub = obj.subscription
            return {
                'id': str(sub.id),
                'plan_name': sub.plan.name,
                'plan_code': sub.plan.code,
                'status': sub.status,
                'trial_ends_at': sub.trial_ends_at,
                'current_period_end': sub.current_period_end,
            }
        return None

    @extend_schema_field(serializers.DictField())
    def get_monthly_sales_summary(self, obj):
        # Lightweight summary
        from sales.models import Invoice
        from django.utils import timezone
        now = timezone.now()
        thirty_days_ago = now - timezone.timedelta(days=30)
        recent_invoices = Invoice.objects.filter(business=obj, created_at__gte=thirty_days_ago)
        from django.db.models import Sum, Count
        agg = recent_invoices.aggregate(total_amount=Sum('total_amount'), total_count=Count('id'))
        return {
            '30d_gmv': float(agg['total_amount'] or 0),
            '30d_invoice_count': agg['total_count'] or 0,
        }

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_approval_history(self, obj):
        requests = obj.approval_requests.all().select_related('requested_by', 'approver').order_by('-requested_at')
        return [
            {
                "id": str(req.id),
                "action_type": req.action_type,
                "status": "APPROVED" if req.status == ApprovalStatus.EXECUTED else req.status,
                "raw_status": req.status,
                "governance_status": "APPROVED" if req.status == ApprovalStatus.EXECUTED else req.status,
                "reason": req.reason,
                "requested_by": req.requested_by.email if req.requested_by else None,
                "requested_at": req.requested_at.isoformat() if req.requested_at else None,
                "approver": req.approver.email if req.approver else None,
                "decided_at": req.decided_at.isoformat() if req.decided_at else None,
                "decision_note": req.decision_note,
                "execution_result": req.execution_result,
            }
            for req in requests
        ]

    @extend_schema_field(serializers.BooleanField())
    def get_has_pending_delete_request(self, obj):
        return obj.approval_requests.filter(
            action_type="BUSINESS_PERMANENT_DELETE",
            status=ApprovalStatus.PENDING
        ).exists()

    @extend_schema_field(OpenApiTypes.STR)
    def get_pending_delete_request_id(self, obj):
        pending = obj.approval_requests.filter(
            action_type="BUSINESS_PERMANENT_DELETE",
            status=ApprovalStatus.PENDING
        ).first()
        return str(pending.id) if pending else None


class BusinessSuspendSerializer(serializers.Serializer):
    reason = serializers.CharField(required=True, min_length=5)


class BusinessFeaturesSerializer(serializers.Serializer):
    features = serializers.DictField(required=True)
    reason = serializers.CharField(required=False, allow_blank=True)


class BusinessDeleteRequestSerializer(serializers.Serializer):
    reason = serializers.CharField(required=True, min_length=10)
    typed_confirmation = serializers.CharField(required=True)


# ==========================================
# 3. User Directory Serializers
# ==========================================
class PlatformUserListSerializer(serializers.ModelSerializer):
    businesses_count = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'name', 'email', 'phone', 'role', 'is_active',
            'is_staff', 'is_superuser', 'created_at', 'businesses_count'
        ]

    @extend_schema_field(OpenApiTypes.INT)
    def get_businesses_count(self, obj):
        return obj.business_memberships.count()


class PlatformUserDetailSerializer(serializers.ModelSerializer):
    memberships = serializers.SerializerMethodField()
    owned_businesses = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'name', 'email', 'phone', 'role', 'is_active',
            'is_staff', 'created_at', 'updated_at', 'memberships', 'owned_businesses'
        ]

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_memberships(self, obj):
        return [
            {
                'id': str(m.id),
                'business_id': str(m.business.id),
                'business_name': m.business.name,
                'role': m.role,
                'is_active': m.is_active,
                'joined_at': m.joined_at,
            }
            for m in obj.business_memberships.select_related('business').all()
        ]

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_owned_businesses(self, obj):
        return [
            {
                'id': str(b.id),
                'name': b.name,
                'industry_type': b.industry_type,
                'status': b.status,
                'is_active': b.is_active,
            }
            for b in obj.owned_businesses.all()
        ]


class UserDeactivateSerializer(serializers.Serializer):
    reason = serializers.CharField(required=True, min_length=5)


# ==========================================
# 4. Audit & Approvals Serializers
# ==========================================
class PlatformAuditLogSerializer(serializers.ModelSerializer):
    business_name = serializers.CharField(source='business.name', read_only=True)

    class Meta:
        model = PlatformAuditLog
        fields = [
            'id', 'actor_email', 'actor_role', 'category', 'action',
            'outcome', 'risk_level', 'target_type', 'target_id',
            'business', 'business_name', 'reason', 'before_state',
            'after_state', 'ip_address', 'occurred_at'
        ]


class ApprovalRequestSerializer(serializers.ModelSerializer):
    requester_email = serializers.CharField(source='requested_by.email', read_only=True)
    requester_name = serializers.CharField(source='requested_by.full_name', read_only=True, default='')
    approver_email = serializers.CharField(source='approver.email', read_only=True, allow_null=True)
    approver_name = serializers.CharField(source='approver.full_name', read_only=True, allow_null=True)
    business_name = serializers.CharField(source='business.name', read_only=True, allow_null=True)
    submitted_at = serializers.DateTimeField(source='requested_at', read_only=True)
    created_at = serializers.DateTimeField(source='requested_at', read_only=True)
    governance_status = serializers.SerializerMethodField()
    status_display = serializers.SerializerMethodField()
    target_user = serializers.SerializerMethodField()
    target_name = serializers.SerializerMethodField()
    target_display = serializers.SerializerMethodField()
    can_approve = serializers.SerializerMethodField()
    can_reject = serializers.SerializerMethodField()

    class Meta:
        model = ApprovalRequest
        fields = [
            'id', 'action_type', 'risk_level', 'target_type', 'target_id',
            'business', 'business_name', 'target_user', 'target_name', 'target_display',
            'payload', 'reason', 'status', 'governance_status', 'status_display',
            'requested_by', 'requester_email', 'requester_name', 'requested_at',
            'submitted_at', 'created_at',
            'approver', 'approver_email', 'approver_name', 'decided_at', 'decision_note',
            'expires_at', 'executed_at', 'execution_result',
            'can_approve', 'can_reject'
        ]
        read_only_fields = [
            'id', 'status', 'requested_by', 'requested_at', 'approver',
            'decided_at', 'executed_at', 'execution_result'
        ]

    @extend_schema_field(OpenApiTypes.STR)
    def get_governance_status(self, obj):
        if obj.status == ApprovalStatus.EXECUTED:
            return "APPROVED"
        return obj.status

    @extend_schema_field(OpenApiTypes.STR)
    def get_status_display(self, obj):
        if obj.status == ApprovalStatus.EXECUTED:
            return "Approved"
        return obj.get_status_display()

    @extend_schema_field(OpenApiTypes.STR)
    def get_target_user(self, obj):
        # Frontend table column: "TARGET USER"
        if obj.target_type == 'Business':
            if obj.business and obj.business.owner:
                return obj.business.owner.email or obj.business.name
            if obj.payload and obj.payload.get('business_name'):
                return obj.payload.get('business_name')
            if obj.business:
                return obj.business.name
        elif obj.target_type == 'User':
            if obj.payload and obj.payload.get('user_email'):
                return obj.payload.get('user_email')
        return obj.target_id or 'N/A'

    @extend_schema_field(OpenApiTypes.STR)
    def get_target_name(self, obj):
        if obj.business:
            return obj.business.name
        if obj.payload and obj.payload.get('business_name'):
            return obj.payload.get('business_name')
        return obj.target_id or ''

    @extend_schema_field(OpenApiTypes.STR)
    def get_target_display(self, obj):
        if obj.business:
            return f"{obj.business.name} ({obj.target_type})"
        if obj.payload and obj.payload.get('business_name'):
            return f"{obj.payload.get('business_name')} ({obj.target_type})"
        return f"{obj.target_type}: {obj.target_id}"

    @extend_schema_field(serializers.BooleanField())
    def get_can_approve(self, obj):
        request = self.context.get('request')
        if not request or not hasattr(request, 'admin'):
            return False
        # Four-eyes enforcement: cannot approve own request
        if obj.requested_by_id == request.admin.id:
            return False
        if obj.status != ApprovalStatus.PENDING:
            return False
        return True

    @extend_schema_field(serializers.BooleanField())
    def get_can_reject(self, obj):
        return obj.status == ApprovalStatus.PENDING


class ApprovalDecisionSerializer(serializers.Serializer):
    decision_note = serializers.CharField(required=False, allow_blank=True)


# ==========================================
# 5. Operations, Incidents & Alerts Serializers
# ==========================================
class PlatformIncidentSerializer(serializers.ModelSerializer):
    commander_name = serializers.CharField(source='commander.full_name', read_only=True, allow_null=True)

    class Meta:
        model = PlatformIncident
        fields = [
            'id', 'incident_number', 'title', 'description', 'severity',
            'status', 'commander', 'commander_name', 'affected_services',
            'updates', 'opened_at', 'resolved_at', 'created_at'
        ]


class IncidentCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    description = serializers.CharField()
    severity = serializers.ChoiceField(choices=[('SEV1', 'SEV1'), ('SEV2', 'SEV2'), ('SEV3', 'SEV3'), ('SEV4', 'SEV4')])
    affected_services = serializers.ListField(child=serializers.CharField(), required=False, default=list)


class IncidentUpdateSerializer(serializers.Serializer):
    message = serializers.CharField(required=True)
    status = serializers.ChoiceField(choices=[('OPEN', 'OPEN'), ('INVESTIGATING', 'INVESTIGATING'), ('MITIGATED', 'MITIGATED'), ('RESOLVED', 'RESOLVED'), ('CLOSED', 'CLOSED')], required=False)


class MaintenanceWindowSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.full_name', read_only=True, allow_null=True)
    target_business_name = serializers.CharField(source='target_business.name', read_only=True, allow_null=True)

    class Meta:
        model = MaintenanceWindow
        fields = [
            'id', 'title', 'description', 'scope', 'target_business',
            'target_business_name', 'starts_at', 'ends_at', 'user_message',
            'is_active', 'created_by_name', 'created_at'
        ]


class PlatformAlertSerializer(serializers.ModelSerializer):
    business_name = serializers.CharField(source='business.name', read_only=True, allow_null=True)
    acknowledged_by_name = serializers.CharField(source='acknowledged_by.full_name', read_only=True, allow_null=True)

    class Meta:
        model = PlatformAlert
        fields = [
            'id', 'severity', 'category', 'title', 'message',
            'status', 'source', 'occurrence_count', 'business',
            'business_name', 'first_seen_at', 'last_seen_at',
            'acknowledged_by_name', 'acknowledged_at'
        ]


# ==========================================
# 6. Data Export Serializers
# ==========================================
class DataExportRequestSerializer(serializers.ModelSerializer):
    requester_email = serializers.CharField(source='requested_by.email', read_only=True)
    scope_business_name = serializers.CharField(source='scope_business.name', read_only=True, allow_null=True)

    class Meta:
        model = DataExportRequest
        fields = [
            'id', 'export_type', 'scope_business', 'scope_business_name',
            'filters', 'purpose', 'format', 'is_sensitive', 'status',
            'record_count', 'file_size_bytes', 'download_count',
            'expires_at', 'requester_email', 'created_at'
        ]


class CreateDataExportSerializer(serializers.Serializer):
    export_type = serializers.ChoiceField(choices=['BUSINESSES', 'USERS', 'AUDIT_LOGS', 'INVOICES', 'PRODUCTS'])
    scope_business_id = serializers.UUIDField(required=False, allow_null=True)
    filters = serializers.DictField(required=False, default=dict)
    purpose = serializers.CharField(required=True, min_length=5)
    format = serializers.ChoiceField(choices=['CSV', 'JSON', 'XLSX'], default='CSV')


# ==========================================
# 7. SaaS Plans & Subscriptions Serializers
# ==========================================
class PlanSerializer(serializers.ModelSerializer):
    subscribers_count = serializers.IntegerField(source='subscriptions.count', read_only=True)

    class Meta:
        model = Plan
        fields = [
            'id', 'code', 'name', 'description', 'status',
            'billing_interval', 'price_amount', 'currency', 'trial_days',
            'limits', 'entitlements', 'sort_order', 'subscribers_count',
            'created_at', 'updated_at'
        ]


class SubscriptionSerializer(serializers.ModelSerializer):
    business_name = serializers.CharField(source='business.name', read_only=True)
    plan_name = serializers.CharField(source='plan.name', read_only=True)
    plan_code = serializers.CharField(source='plan.code', read_only=True)

    class Meta:
        model = Subscription
        fields = [
            'id', 'business', 'business_name', 'plan', 'plan_name',
            'plan_code', 'status', 'trial_starts_at', 'trial_ends_at',
            'current_period_start', 'current_period_end', 'cancel_reason',
            'cancelled_at', 'created_at', 'updated_at'
        ]


class SubscriptionAssignSerializer(serializers.Serializer):
    business_id = serializers.UUIDField()
    plan_id = serializers.UUIDField()
    status = serializers.ChoiceField(choices=['TRIAL', 'ACTIVE'], default='ACTIVE')
    reason = serializers.CharField(required=False, allow_blank=True)


class ExtendTrialSerializer(serializers.Serializer):
    additional_days = serializers.IntegerField(min_value=1, max_value=365)
    reason = serializers.CharField(required=False, allow_blank=True)


class AlertSuppressSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, default="Suppressed by admin")


class MaintenanceScheduleSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=True)
    starts_at = serializers.DateTimeField(required=True)
    ends_at = serializers.DateTimeField(required=True)
    scope = serializers.CharField(max_length=50, required=False, default="FULL_PLATFORM")
    user_message = serializers.CharField(required=False, allow_blank=True)

    def validate(self, data):
        if data.get("ends_at") <= data.get("starts_at"):
            raise serializers.ValidationError({"ends_at": "Maintenance end time must be after the start time."})
        return data



class PlanCreateUpdateSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=50, required=True)
    name = serializers.CharField(max_length=100, required=True)
    price_amount = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=0)
    billing_interval = serializers.ChoiceField(choices=BillingInterval.choices, default=BillingInterval.MONTHLY)
    trial_days = serializers.IntegerField(default=14, required=False)
    limits = serializers.DictField(required=False, default=dict)
    entitlements = serializers.DictField(required=False, default=dict)
    description = serializers.CharField(required=False, allow_blank=True)


class PlatformAdminCouponSerializer(serializers.ModelSerializer):
    applicable_plan_codes = serializers.SerializerMethodField()
    is_expired = serializers.SerializerMethodField()

    class Meta:
        from subscriptions.models import DiscountCoupon
        model = DiscountCoupon
        fields = [
            'id', 'code', 'description', 'discount_type', 'discount_value',
            'min_order_value', 'max_discount_amount', 'valid_from', 'valid_to',
            'max_uses', 'used_count', 'applicable_plans', 'applicable_plan_codes',
            'is_active', 'is_expired', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'used_count', 'created_at', 'updated_at']

    @extend_schema_field(serializers.ListField(child=serializers.CharField()))
    def get_applicable_plan_codes(self, obj):
        return list(obj.applicable_plans.values_list('code', flat=True))

    @extend_schema_field(serializers.BooleanField())
    def get_is_expired(self, obj):
        from django.utils import timezone
        return obj.valid_to < timezone.now()


class PlatformAdminCouponCreateUpdateSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=50, required=True)
    description = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    discount_type = serializers.ChoiceField(choices=["PERCENTAGE", "FLAT"], default="PERCENTAGE")
    discount_value = serializers.DecimalField(max_digits=10, decimal_places=2, required=True)
    min_order_value = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=0)
    max_discount_amount = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True)
    valid_from = serializers.DateTimeField(required=False)
    valid_to = serializers.DateTimeField(required=True)
    max_uses = serializers.IntegerField(required=False, default=100, min_value=1)
    is_active = serializers.BooleanField(required=False, default=True)
    applicable_plan_ids = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)

    def validate_code(self, value):
        return value.strip().upper()

    def validate(self, data):
        from django.utils import timezone
        valid_from = data.get('valid_from') or timezone.now()
        valid_to = data.get('valid_to')
        if valid_to and valid_to <= valid_from:
            raise serializers.ValidationError({"valid_to": "Expiration date must be after the start date."})
        if data.get('discount_type') == 'PERCENTAGE':
            val = data.get('discount_value')
            if val is not None and (val <= 0 or val > 100):
                raise serializers.ValidationError({"discount_value": "Percentage discount must be between 1 and 100."})
        return data
