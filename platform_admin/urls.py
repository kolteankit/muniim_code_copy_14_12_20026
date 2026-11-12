from django.urls import path
from .views.auth_views import (
    AdminLoginView, MFAVerifyView, AdminLogoutView, AdminMeView,
    AdminSessionsListView, TerminateSessionView, AdminTokenRefreshView,
    MFASetupView, MFAEnableView, MFADisableView
)
from .views.dashboard_views import (
    PlatformOverviewStatsView, IndustryBreakdownView, LiveActivityFeedView
)
from .views.business_views import (
    ListAllBusinessesView, BusinessDetailView, SuspendBusinessView,
    ActivateBusinessView, ArchiveBusinessView, OverrideFeaturesView,
    RequestDeleteBusinessView
)
from .views.user_views import (
    ListAllUsersView, UserDetailView, UserStoreAffiliationsView,
    DeactivateUserView, ReactivateUserView
)
from .views.rbac_views import (
    ListPlatformAdminsView, InvitePlatformAdminView, ListPlatformRolesView,
    PermissionCatalogView, AssignRoleView, RevokeRoleView
)
from .views.audit_views import (
    QueryAuditLogsView, AuditStateDiffView, RetentionPoliciesView
)
from .views.approval_views import (
    ListPendingApprovalsView, ApprovalStatsView, ApprovalDetailView, ApproveRequestView, RejectRequestView
)
from .views.operations_views import (
    SubsystemHealthProbesView, ListIncidentsView, CreateIncidentView,
    PostIncidentUpdateView, ListMaintenanceWindowsView, ScheduleMaintenanceView
)
from .views.alert_views import (
    ListActiveAlertsView, AcknowledgeAlertView, ResolveAlertView, SuppressAlertView
)
from .views.export_views import (
    RequestDataExportView, ListExportRequestsView, CheckExportProgressView,
    SecureDownloadExportView
)
from .views.saas_views import (
    ListPlansView, CreateOrUpdatePlanView, ListSubscriptionsView,
    AssignSubscriptionView, ExtendTrialView, PlatformUsageAnalyticsView,
    ListCreateCouponsView, CouponDetailView
)

urlpatterns = [
    # ----------------------------------------------------
    # 1. Authentication & Session Security (10 APIs)
    # ----------------------------------------------------
    path('auth/login/', AdminLoginView.as_view(), name='platform-admin-login'),
    path('auth/refresh/', AdminTokenRefreshView.as_view(), name='platform-admin-refresh'),
    path('auth/mfa/verify/', MFAVerifyView.as_view(), name='platform-admin-mfa-verify'),
    path('auth/mfa/setup/', MFASetupView.as_view(), name='platform-admin-mfa-setup'),
    path('auth/mfa/enable/', MFAEnableView.as_view(), name='platform-admin-mfa-enable'),
    path('auth/mfa/disable/', MFADisableView.as_view(), name='platform-admin-mfa-disable'),
    path('auth/logout/', AdminLogoutView.as_view(), name='platform-admin-logout'),
    path('auth/me/', AdminMeView.as_view(), name='platform-admin-me'),
    path('auth/sessions/', AdminSessionsListView.as_view(), name='platform-admin-sessions'),
    path('auth/sessions/<uuid:session_id>/terminate/', TerminateSessionView.as_view(), name='platform-admin-terminate-session'),

    # ----------------------------------------------------
    # 2. Command Center & Dashboard (3 APIs)
    # ----------------------------------------------------
    path('overview/stats/', PlatformOverviewStatsView.as_view(), name='platform-admin-stats'),
    path('overview/industry-stats/', IndustryBreakdownView.as_view(), name='platform-admin-industry-stats'),
    path('overview/activity-feed/', LiveActivityFeedView.as_view(), name='platform-admin-activity-feed'),

    # ----------------------------------------------------
    # 3. Business & Tenant Management (7 APIs)
    # ----------------------------------------------------
    path('businesses/', ListAllBusinessesView.as_view(), name='platform-admin-businesses-list'),
    path('businesses/<uuid:business_id>/', BusinessDetailView.as_view(), name='platform-admin-business-detail'),
    path('businesses/<uuid:business_id>/suspend/', SuspendBusinessView.as_view(), name='platform-admin-business-suspend'),
    path('businesses/<uuid:business_id>/activate/', ActivateBusinessView.as_view(), name='platform-admin-business-activate'),
    path('businesses/<uuid:business_id>/archive/', ArchiveBusinessView.as_view(), name='platform-admin-business-archive'),
    path('businesses/<uuid:business_id>/features/', OverrideFeaturesView.as_view(), name='platform-admin-business-features'),
    path('businesses/<uuid:business_id>/delete-request/', RequestDeleteBusinessView.as_view(), name='platform-admin-business-delete-request'),

    # ----------------------------------------------------
    # 4. Global User Directory (5 APIs)
    # ----------------------------------------------------
    path('users/', ListAllUsersView.as_view(), name='platform-admin-users-list'),
    path('users/<uuid:user_id>/', UserDetailView.as_view(), name='platform-admin-user-detail'),
    path('users/<uuid:user_id>/memberships/', UserStoreAffiliationsView.as_view(), name='platform-admin-user-memberships'),
    path('users/<uuid:user_id>/deactivate/', DeactivateUserView.as_view(), name='platform-admin-user-deactivate'),
    path('users/<uuid:user_id>/activate/', ReactivateUserView.as_view(), name='platform-admin-user-activate'),

    # ----------------------------------------------------
    # 5. Platform RBAC & Admin Roles (6 APIs)
    # ----------------------------------------------------
    path('rbac/admins/', ListPlatformAdminsView.as_view(), name='platform-admin-rbac-admins'),
    path('rbac/admins/invite/', InvitePlatformAdminView.as_view(), name='platform-admin-rbac-invite'),
    path('rbac/roles/', ListPlatformRolesView.as_view(), name='platform-admin-rbac-roles'),
    path('rbac/permissions/', PermissionCatalogView.as_view(), name='platform-admin-rbac-permissions'),
    path('rbac/admins/<uuid:admin_id>/assign-role/', AssignRoleView.as_view(), name='platform-admin-rbac-assign-role'),
    path('rbac/admins/<uuid:admin_id>/revoke-role/', RevokeRoleView.as_view(), name='platform-admin-rbac-revoke-role'),

    # ----------------------------------------------------
    # 6. Immutable Audit Logs & Retention (3 APIs)
    # ----------------------------------------------------
    path('audit/logs/', QueryAuditLogsView.as_view(), name='platform-admin-audit-logs'),
    path('audit/logs/<uuid:log_id>/', AuditStateDiffView.as_view(), name='platform-admin-audit-diff'),
    path('audit/retention-policies/', RetentionPoliciesView.as_view(), name='platform-admin-retention-policies'),

    # ----------------------------------------------------
    # 7. Four-Eyes Approvals (5 APIs)
    # ----------------------------------------------------
    path('approvals/', ListPendingApprovalsView.as_view(), name='platform-admin-approvals-list'),
    path('approvals/stats/', ApprovalStatsView.as_view(), name='platform-admin-approvals-stats'),
    path('approvals/<uuid:approval_id>/', ApprovalDetailView.as_view(), name='platform-admin-approval-detail'),
    path('approvals/<uuid:approval_id>/approve/', ApproveRequestView.as_view(), name='platform-admin-approval-approve'),
    path('approvals/<uuid:approval_id>/reject/', RejectRequestView.as_view(), name='platform-admin-approval-reject'),

    # ----------------------------------------------------
    # 8. Operations & System Health (6 APIs)
    # ----------------------------------------------------
    path('operations/health/', SubsystemHealthProbesView.as_view(), name='platform-admin-health'),
    path('operations/incidents/', ListIncidentsView.as_view(), name='platform-admin-incidents-list'),
    path('operations/incidents/create/', CreateIncidentView.as_view(), name='platform-admin-incident-create'),
    path('operations/incidents/<uuid:incident_id>/update/', PostIncidentUpdateView.as_view(), name='platform-admin-incident-update'),
    path('operations/maintenance/', ListMaintenanceWindowsView.as_view(), name='platform-admin-maintenance-list'),
    path('operations/maintenance/schedule/', ScheduleMaintenanceView.as_view(), name='platform-admin-maintenance-schedule'),

    # ----------------------------------------------------
    # 9. Alert Center (4 APIs)
    # ----------------------------------------------------
    path('alerts/', ListActiveAlertsView.as_view(), name='platform-admin-alerts-list'),
    path('alerts/<uuid:alert_id>/acknowledge/', AcknowledgeAlertView.as_view(), name='platform-admin-alert-acknowledge'),
    path('alerts/<uuid:alert_id>/resolve/', ResolveAlertView.as_view(), name='platform-admin-alert-resolve'),
    path('alerts/<uuid:alert_id>/suppress/', SuppressAlertView.as_view(), name='platform-admin-alert-suppress'),

    # ----------------------------------------------------
    # 10. Data Export Center (4 APIs)
    # ----------------------------------------------------
    path('exports/request/', RequestDataExportView.as_view(), name='platform-admin-export-request'),
    path('exports/', ListExportRequestsView.as_view(), name='platform-admin-exports-list'),
    path('exports/<uuid:export_id>/status/', CheckExportProgressView.as_view(), name='platform-admin-export-status'),
    path('exports/<uuid:export_id>/download/', SecureDownloadExportView.as_view(), name='platform-admin-export-download'),

    # ----------------------------------------------------
    # 11. SaaS Plans & Subscriptions (8 APIs)
    # ----------------------------------------------------
    path('plans/', ListPlansView.as_view(), name='platform-admin-plans-list'),
    path('plans/save/', CreateOrUpdatePlanView.as_view(), name='platform-admin-plans-save'),
    path('coupons/', ListCreateCouponsView.as_view(), name='platform-admin-coupons-list-create'),
    path('coupons/<uuid:coupon_id>/', CouponDetailView.as_view(), name='platform-admin-coupon-detail'),
    path('subscriptions/', ListSubscriptionsView.as_view(), name='platform-admin-subscriptions-list'),
    path('subscriptions/assign/', AssignSubscriptionView.as_view(), name='platform-admin-subscriptions-assign'),
    path('subscriptions/<uuid:subscription_id>/extend-trial/', ExtendTrialView.as_view(), name='platform-admin-subscription-extend-trial'),
    path('analytics/usage/', PlatformUsageAnalyticsView.as_view(), name='platform-admin-usage-analytics'),
]
