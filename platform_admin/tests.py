import json
import uuid
import io
from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from django.core.management import call_command
from rest_framework.test import APIClient
from rest_framework import status

from tenants.models import Business, BusinessMember, Location, IndustryType, MemberRole, LocationType, BusinessStatus
from accounts.models import User
from catalog.models import Product, Category, Unit
from inventory.models import Batch
from platform_admin.models import (
    PlatformAdmin, PlatformAdminSession, PlatformRole, PlatformAuditLog, ApprovalRequest,
    ApprovalStatus, Plan, Subscription, SubscriptionStatus,
    PlatformIncident, IncidentStatus, PlatformAlert, AlertStatus,
    DataExportRequest, ExportStatus, ExportType, RiskLevel
)
from platform_admin.tokens import generate_admin_tokens, ADMIN_ACCESS_COOKIE
from platform_admin.services.mfa import MFAService
import hashlib


class PlatformAdminIntegrationTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        # Create Platform Owner
        self.owner = PlatformAdmin(
            email="owner@muniim.internal",
            full_name="Platform Owner",
            role=PlatformRole.PLATFORM_OWNER,
            is_active=True,
            mfa_enabled=False,
            mfa_secret=MFAService.generate_secret()
        )
        self.owner.set_password("AdminSecurePassword123!")
        self.owner.save()

        # Create Security Admin
        self.sec_admin = PlatformAdmin(
            email="security@muniim.internal",
            full_name="Security Admin",
            role=PlatformRole.SECURITY_ADMIN,
            is_active=True,
            mfa_enabled=False,
            mfa_secret=MFAService.generate_secret()
        )
        self.sec_admin.set_password("SecurityPass123!")
        self.sec_admin.save()

        # Create Business Owner & Store
        self.biz_user = User.objects.create_user(
            email="merchant@pharmacy.com",
            name="Merchant Owner",
            password="MerchantPass123!",
            role="admin"
        )

        self.business = Business.objects.create(
            name="Apollo Pharmacy Store",
            owner=self.biz_user,
            industry_type=IndustryType.PHARMACY,
            features={"track_batches": True, "has_prescriptions": True},
            city="Mumbai",
            state="Maharashtra",
            gstin="27ABCDE1234F1Z5"
        )

        self.location = Location.objects.create(
            business=self.business,
            name="Main Branch",
            type=LocationType.STORE,
            city="Mumbai",
            is_default=True
        )

        self.member = BusinessMember.objects.create(
            business=self.business,
            user=self.biz_user,
            role=MemberRole.OWNER,
            is_active=True
        )

        # SaaS Plan
        self.plan = Plan.objects.create(
            code="pharmacy_pro",
            name="Pharmacy Pro Plan",
            price_amount=1999.00,
            billing_interval="MONTHLY",
            trial_days=14,
            limits={"max_locations": 5, "max_users": 10},
            entitlements={"track_batches": True}
        )

        self.subscription = Subscription.objects.create(
            business=self.business,
            plan=self.plan,
            status=SubscriptionStatus.ACTIVE,
            current_period_start=timezone.now(),
            current_period_end=timezone.now() + timedelta(days=30)
        )

    def _auth_as_owner(self):
        token, _ = generate_admin_tokens(self.owner)
        self.client.cookies[ADMIN_ACCESS_COOKIE] = token
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        PlatformAdminSession.objects.create(
            admin=self.owner,
            session_token_hash=token_hash,
            expires_at=timezone.now() + timedelta(hours=2),
            is_active=True
        )
        return token

    def _auth_as_sec_admin(self):
        token, _ = generate_admin_tokens(self.sec_admin)
        self.client.cookies[ADMIN_ACCESS_COOKIE] = token
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        PlatformAdminSession.objects.create(
            admin=self.sec_admin,
            session_token_hash=token_hash,
            expires_at=timezone.now() + timedelta(hours=2),
            is_active=True
        )
        return token

    # ============================================================
    # 1. Auth & Session Security Tests
    # ============================================================
    def test_admin_login_success_and_cookie_set(self):
        response = self.client.post("/api/platform-admin/auth/login/", {
            "email": "owner@muniim.internal",
            "password": "AdminSecurePassword123!"
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertIn(ADMIN_ACCESS_COOKIE, response.cookies)
        self.assertEqual(response.data["admin"]["email"], "owner@muniim.internal")

    def test_admin_login_invalid_password_lockout(self):
        for _ in range(4):
            res = self.client.post("/api/platform-admin/auth/login/", {
                "email": "owner@muniim.internal",
                "password": "WrongPassword!"
            })
            self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

        # 5th attempt locks account
        res5 = self.client.post("/api/platform-admin/auth/login/", {
            "email": "owner@muniim.internal",
            "password": "WrongPassword!"
        })
        self.assertEqual(res5.status_code, status.HTTP_401_UNAUTHORIZED)
        self.owner.refresh_from_db()
        self.assertTrue(self.owner.is_locked)

    def test_admin_me_profile(self):
        self._auth_as_owner()
        response = self.client.get("/api/platform-admin/auth/me/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["admin"]["role"], "PLATFORM_OWNER")
        self.assertIn("dashboard.read", response.data["admin"]["permissions"])

    def test_admin_logout_clears_cookies(self):
        self._auth_as_owner()
        response = self.client.post("/api/platform-admin/auth/logout/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    # ============================================================
    # 2. Command Center & Dashboard Tests
    # ============================================================
    def test_platform_overview_stats(self):
        self._auth_as_owner()
        response = self.client.get("/api/platform-admin/overview/stats/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["businesses"]["total"], 1)
        self.assertEqual(response.data["data"]["businesses"]["active"], 1)

    def test_industry_breakdown(self):
        self._auth_as_owner()
        response = self.client.get("/api/platform-admin/overview/industry-stats/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(any(i["industry_code"] == "PHARMACY" and i["business_count"] == 1 for i in response.data["data"]))

    def test_live_activity_feed(self):
        self._auth_as_owner()
        response = self.client.get("/api/platform-admin/overview/activity-feed/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsInstance(response.data["data"], list)

    # ============================================================
    # 3. Business Lifecycle & Feature Flag Safety Tests
    # ============================================================
    def test_business_suspend_and_reactivate(self):
        self._auth_as_owner()
        # Suspend
        res_suspend = self.client.post(f"/api/platform-admin/businesses/{self.business.id}/suspend/", {
            "reason": "Suspected compliance violation"
        })
        self.assertEqual(res_suspend.status_code, status.HTTP_200_OK)
        self.business.refresh_from_db()
        self.assertEqual(self.business.status, BusinessStatus.SUSPENDED)
        self.assertFalse(self.business.is_active)

        # Reactivate
        res_act = self.client.post(f"/api/platform-admin/businesses/{self.business.id}/activate/")
        self.assertEqual(res_act.status_code, status.HTTP_200_OK)
        self.business.refresh_from_db()
        self.assertEqual(self.business.status, BusinessStatus.ACTIVE)
        self.assertTrue(self.business.is_active)

    def test_feature_flag_guard_blocks_disabling_batches_with_active_stock(self):
        self._auth_as_owner()

        category = Category.objects.create(
            business=self.business,
            name="Medicines"
        )
        unit = Unit.objects.create(
            business=self.business,
            name="Strips",
            short_name="STRIP"
        )

        product = Product.objects.create(
            business=self.business,
            category=category,
            unit=unit,
            name="Paracetamol 500mg",
            sku="PARA-500",
            purchase_price=10.00,
            selling_price=20.00
        )

        Batch.objects.create(
            business=self.business,
            product=product,
            location=self.location,
            batch_number="BATCH-001",
            expiry_date=timezone.now().date() + timedelta(days=180),
            purchase_price=10.00,
            selling_price=20.00,
            initial_quantity=100,
            current_quantity=50,
            is_active=True
        )

        # Attempt to disable track_batches
        response = self.client.patch(f"/api/platform-admin/businesses/{self.business.id}/features/", {
            "features": {"track_batches": False},
            "reason": "Test disabling batches"
        }, format="json")

        self.assertEqual(response.status_code, status.HTTP_422_UNPROCESSABLE_ENTITY)
        self.assertIn("Cannot disable batch tracking while active stock batches", response.data["message"])

    def test_delete_request_queues_four_eyes_approval(self):
        self._auth_as_owner()
        response = self.client.post(f"/api/platform-admin/businesses/{self.business.id}/delete-request/", {
            "reason": "Merchant requested account closure",
            "typed_confirmation": self.business.name
        })
        self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED)
        self.assertIn("approval_request_id", response.data)
        approval_id = response.data["approval_request_id"]

        approval = ApprovalRequest.objects.get(id=approval_id)
        self.assertEqual(approval.status, ApprovalStatus.PENDING)

    # ============================================================
    # 4. User Directory Tests
    # ============================================================
    def test_list_users_and_affiliations(self):
        self._auth_as_owner()
        res_users = self.client.get("/api/platform-admin/users/")
        self.assertEqual(res_users.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(res_users.data["meta"]["total_records"], 1)

        res_memberships = self.client.get(f"/api/platform-admin/users/{self.biz_user.id}/memberships/")
        self.assertEqual(res_memberships.status_code, status.HTTP_200_OK)
        self.assertEqual(res_memberships.data["data"][0]["business_name"], "Apollo Pharmacy Store")

    def test_user_deactivate_and_reactivate(self):
        self._auth_as_owner()
        res_deact = self.client.post(f"/api/platform-admin/users/{self.biz_user.id}/deactivate/", {
            "reason": "Terminated employee"
        })
        self.assertEqual(res_deact.status_code, status.HTTP_200_OK)
        self.biz_user.refresh_from_db()
        self.assertFalse(self.biz_user.is_active)

        res_act = self.client.post(f"/api/platform-admin/users/{self.biz_user.id}/activate/")
        self.assertEqual(res_act.status_code, status.HTTP_200_OK)
        self.biz_user.refresh_from_db()
        self.assertTrue(self.biz_user.is_active)

    # ============================================================
    # 5. RBAC & Platform Roles Tests
    # ============================================================
    def test_invite_platform_admin(self):
        self._auth_as_owner()
        response = self.client.post("/api/platform-admin/rbac/admins/invite/", {
            "email": "ops@muniim.internal",
            "full_name": "Operations Lead",
            "role": "OPERATIONS_ADMIN",
            "temporary_password": "TempPassword123!"
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(PlatformAdmin.objects.filter(email="ops@muniim.internal").exists())

    # ============================================================
    # 6. Immutable Audit Logs Tests
    # ============================================================
    def test_audit_logs_recorded_and_queryable(self):
        self._auth_as_owner()
        # Trigger an action
        self.client.post(f"/api/platform-admin/businesses/{self.business.id}/suspend/", {
            "reason": "Testing audit log capture"
        })

        response = self.client.get("/api/platform-admin/audit/logs/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(any(log["action"] == "business.suspend" for log in response.data["data"]))

    # ============================================================
    # 7. Four-Eyes Approvals (Dual Control) Tests
    # ============================================================
    def test_four_eyes_approval_blocks_self_approval(self):
        self._auth_as_owner()
        # Owner requests deletion
        res_del = self.client.post(f"/api/platform-admin/businesses/{self.business.id}/delete-request/", {
            "reason": "Self-approval test",
            "typed_confirmation": self.business.name
        })
        approval_id = res_del.data["approval_request_id"]

        # Owner tries to approve their own request -> Must be blocked!
        res_approve = self.client.post(f"/api/platform-admin/approvals/{approval_id}/approve/")
        self.assertEqual(res_approve.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Four-Eyes Violation", res_approve.data["message"])

    def test_four_eyes_approval_succeeds_with_second_admin(self):
        self._auth_as_owner()
        res_del = self.client.post(f"/api/platform-admin/businesses/{self.business.id}/delete-request/", {
            "reason": "Valid dual-control deletion",
            "typed_confirmation": self.business.name
        })
        approval_id = res_del.data["approval_request_id"]

        # Switch to Security Admin (Second person)
        self._auth_as_sec_admin()
        res_approve = self.client.post(f"/api/platform-admin/approvals/{approval_id}/approve/", {
            "decision_note": "Verified tax audit completion; authorized for tombstone."
        })
        self.assertEqual(res_approve.status_code, status.HTTP_200_OK)
        self.assertEqual(res_approve.data["approval_status"], ApprovalStatus.EXECUTED)

        # Confirm compliant tombstoning
        self.business.refresh_from_db()
        self.assertEqual(self.business.status, BusinessStatus.DELETED)
        self.assertFalse(self.business.is_active)

    # ============================================================
    # 8. Operations, Health & Incidents Tests
    # ============================================================
    def test_subsystem_health_probe(self):
        self._auth_as_owner()
        response = self.client.get("/api/platform-admin/operations/health/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("database", response.data["data"]["subsystems"])

    def test_incident_lifecycle(self):
        self._auth_as_owner()
        res_create = self.client.post("/api/platform-admin/operations/incidents/create/", {
            "title": "Payment Webhook Degradation",
            "description": "Third-party payment responses timing out.",
            "severity": "SEV2",
            "affected_services": ["PAYMENT"]
        })
        self.assertEqual(res_create.status_code, status.HTTP_201_CREATED)
        incident_id = res_create.data["incident"]["id"]

        res_update = self.client.post(f"/api/platform-admin/operations/incidents/{incident_id}/update/", {
            "message": "Failover to backup payment gateway completed.",
            "status": "RESOLVED"
        })
        self.assertEqual(res_update.status_code, status.HTTP_200_OK)
        self.assertEqual(res_update.data["incident"]["status"], "RESOLVED")

    # ============================================================
    # 9. Alert Center Tests
    # ============================================================
    def test_alert_acknowledge_and_resolve(self):
        self._auth_as_owner()
        alert = PlatformAlert.objects.create(
            severity="WARNING",
            category="SECURITY",
            title="Multiple failed login spikes",
            message="15 failed attempts in 2 minutes from IP 192.168.1.100",
            status=AlertStatus.OPEN
        )

        res_ack = self.client.post(f"/api/platform-admin/alerts/{alert.id}/acknowledge/")
        self.assertEqual(res_ack.status_code, status.HTTP_200_OK)
        alert.refresh_from_db()
        self.assertEqual(alert.status, AlertStatus.ACKNOWLEDGED)

        res_res = self.client.post(f"/api/platform-admin/alerts/{alert.id}/resolve/")
        self.assertEqual(res_res.status_code, status.HTTP_200_OK)
        alert.refresh_from_db()
        self.assertEqual(alert.status, AlertStatus.RESOLVED)

    # ============================================================
    # 10. Data Export Center Tests
    # ============================================================
    def test_data_export_and_download(self):
        self._auth_as_owner()
        res_req = self.client.post("/api/platform-admin/exports/request/", {
            "export_type": "BUSINESSES",
            "purpose": "Monthly accounting summary",
            "format": "CSV"
        })
        self.assertEqual(res_req.status_code, status.HTTP_201_CREATED)
        export_id = res_req.data["data"]["id"]

        res_down = self.client.get(f"/api/platform-admin/exports/{export_id}/download/")
        self.assertEqual(res_down.status_code, status.HTTP_200_OK)
        self.assertEqual(res_down["Content-Type"], "text/csv")
        self.assertIn("Apollo Pharmacy Store", res_down.content.decode())

    # ============================================================
    # 11. SaaS Plans & Subscriptions Tests
    # ============================================================
    def test_create_plan_and_extend_trial(self):
        self._auth_as_owner()
        res_plan = self.client.post("/api/platform-admin/plans/save/", {
            "code": "enterprise_tier",
            "name": "Enterprise Unlimited Tier",
            "price_amount": 4999.00,
            "billing_interval": "YEARLY",
            "trial_days": 30,
            "limits": {"max_locations": 50, "max_users": 100}
        }, format="json")
        self.assertEqual(res_plan.status_code, status.HTTP_201_CREATED)

        res_extend = self.client.post(f"/api/platform-admin/subscriptions/{self.subscription.id}/extend-trial/", {
            "additional_days": 15,
            "reason": "Customer requested trial extension during onboarding"
        })
        self.assertEqual(res_extend.status_code, status.HTTP_200_OK)
        self.subscription.refresh_from_db()
        self.assertEqual(self.subscription.status, SubscriptionStatus.TRIAL)

    def test_platform_usage_analytics(self):
        self._auth_as_owner()
        response = self.client.get("/api/platform-admin/analytics/usage/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["totals"]["businesses"], 1)

    def test_platform_admin_coupon_crud_lifecycle(self):
        self._auth_as_owner()

        # 1. Create Coupon
        payload = {
            "code": "festive25",
            "description": "Festive 25% discount",
            "discount_type": "PERCENTAGE",
            "discount_value": 25.00,
            "min_order_value": 1000.00,
            "max_discount_amount": 750.00,
            "valid_to": (timezone.now() + timedelta(days=30)).isoformat(),
            "max_uses": 50,
            "is_active": True,
        }
        res_create = self.client.post("/api/platform-admin/coupons/", payload, format="json")
        self.assertEqual(res_create.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_create.data["data"]["code"], "FESTIVE25")
        coupon_id = res_create.data["data"]["id"]

        # Duplicate code should fail
        res_dup = self.client.post("/api/platform-admin/coupons/", payload, format="json")
        self.assertEqual(res_dup.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. List Coupons
        res_list = self.client.get("/api/platform-admin/coupons/")
        self.assertEqual(res_list.status_code, status.HTTP_200_OK)
        self.assertTrue(len(res_list.data["data"]) >= 1)

        # 3. Retrieve Single Coupon
        res_get = self.client.get(f"/api/platform-admin/coupons/{coupon_id}/")
        self.assertEqual(res_get.status_code, status.HTTP_200_OK)
        self.assertEqual(res_get.data["data"]["code"], "FESTIVE25")

        # 4. Patch Coupon
        res_patch = self.client.patch(f"/api/platform-admin/coupons/{coupon_id}/", {
            "discount_value": 30.00,
            "description": "Updated to 30% discount"
        }, format="json")
        self.assertEqual(res_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(float(res_patch.data["data"]["discount_value"]), 30.00)

        # 5. Delete / Deactivate Coupon
        res_del = self.client.delete(f"/api/platform-admin/coupons/{coupon_id}/")
        self.assertEqual(res_del.status_code, status.HTTP_200_OK)

        # 6. Verify security / unauthorized access
        self.client.cookies.clear()
        res_unauth = self.client.get("/api/platform-admin/coupons/")
        self.assertIn(res_unauth.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

    # ============================================================
    # 12. Security & Core Business Logic Audit Tests (Issues 1 - 7)
    # ============================================================
    def test_session_invalidation_after_logout_and_termination(self):
        # 1. Login and get valid access cookie
        res_login = self.client.post("/api/platform-admin/auth/login/", {
            "email": "owner@muniim.internal",
            "password": "AdminSecurePassword123!"
        })
        self.assertEqual(res_login.status_code, status.HTTP_200_OK)
        access_token = res_login.data["tokens"]["access"]

        # Call authenticated endpoint - works
        res_me = self.client.get("/api/platform-admin/auth/me/")
        self.assertEqual(res_me.status_code, status.HTTP_200_OK)

        # Logout
        res_logout = self.client.post("/api/platform-admin/auth/logout/")
        self.assertEqual(res_logout.status_code, status.HTTP_200_OK)

        # Subsequent request with old token is rejected
        self.client.cookies[ADMIN_ACCESS_COOKIE] = access_token
        res_after = self.client.get("/api/platform-admin/auth/me/")
        self.assertEqual(res_after.status_code, status.HTTP_403_FORBIDDEN)

    def test_suspended_store_blocked_from_erp_endpoints(self):
        from core.permissions import IsBusinessMember
        from rest_framework.request import Request
        from django.test.client import RequestFactory

        factory = RequestFactory()
        req = factory.get('/api/sales/invoices/')
        drf_req = Request(req)
        drf_req._user = self.biz_user
        drf_req.business_id = str(self.business.id)

        perm = IsBusinessMember()
        # Active store allows access
        self.assertTrue(perm.has_permission(drf_req, None))

        # Suspend store via Super Admin API
        self._auth_as_owner()
        res_suspend = self.client.post(f"/api/platform-admin/businesses/{self.business.id}/suspend/", {
            "reason": "Non-compliance suspension"
        })
        self.assertEqual(res_suspend.status_code, status.HTTP_200_OK)

        # Refresh business from DB
        self.business.refresh_from_db()
        self.assertEqual(self.business.status, BusinessStatus.SUSPENDED)
        self.assertFalse(self.business.is_active)

        # Verify access is now rejected
        self.assertFalse(perm.has_permission(drf_req, None))

    def test_admin_token_refresh_flow(self):
        # Login
        res_login = self.client.post("/api/platform-admin/auth/login/", {
            "email": "owner@muniim.internal",
            "password": "AdminSecurePassword123!"
        })
        refresh_token = res_login.data["tokens"]["refresh"]

        # Refresh token
        res_ref = self.client.post("/api/platform-admin/auth/refresh/", {
            "refresh_token": refresh_token
        })
        self.assertEqual(res_ref.status_code, status.HTTP_200_OK)
        self.assertTrue(res_ref.data["success"])
        self.assertIn("access", res_ref.data["tokens"])

        # Authenticate with new access token
        new_access = res_ref.data["tokens"]["access"]
        self.client.cookies[ADMIN_ACCESS_COOKIE] = new_access
        res_me = self.client.get("/api/platform-admin/auth/me/")
        self.assertEqual(res_me.status_code, status.HTTP_200_OK)

    def test_admin_mfa_setup_and_enable_flow(self):
        self._auth_as_sec_admin()

        # 1. Setup endpoint
        res_setup = self.client.get("/api/platform-admin/auth/mfa/setup/")
        self.assertEqual(res_setup.status_code, status.HTTP_200_OK)
        secret = res_setup.data["secret"]
        self.assertIn("otpauth://", res_setup.data["provisioning_uri"])

        # 2. Enable endpoint with TOTP code
        import pyotp
        totp = pyotp.TOTP(secret)
        code = totp.now()

        res_enable = self.client.post("/api/platform-admin/auth/mfa/enable/", {
            "totp_code": code
        })
        self.assertEqual(res_enable.status_code, status.HTTP_200_OK)
        self.sec_admin.refresh_from_db()
        self.assertTrue(self.sec_admin.mfa_enabled)

        # 3. Disable endpoint with password
        res_disable = self.client.post("/api/platform-admin/auth/mfa/disable/", {
            "password": "SecurityPass123!"
        })
        self.assertEqual(res_disable.status_code, status.HTTP_200_OK)
        self.sec_admin.refresh_from_db()
        self.assertFalse(self.sec_admin.mfa_enabled)

    def test_user_reactivation_restores_store_memberships(self):
        self._auth_as_owner()

        # Deactivate user
        res_deact = self.client.post(f"/api/platform-admin/users/{self.biz_user.id}/deactivate/", {
            "reason": "Account under investigation"
        })
        self.assertEqual(res_deact.status_code, status.HTTP_200_OK)
        self.member.refresh_from_db()
        self.assertFalse(self.member.is_active)

        # Reactivate user
        res_react = self.client.post(f"/api/platform-admin/users/{self.biz_user.id}/activate/")
        self.assertEqual(res_react.status_code, status.HTTP_200_OK)
        self.biz_user.refresh_from_db()
        self.member.refresh_from_db()
        self.assertTrue(self.biz_user.is_active)
        self.assertTrue(self.member.is_active)

    def test_export_audit_logs_and_json_format(self):
        self._auth_as_owner()

        # Request JSON export of Audit Logs
        res_req = self.client.post("/api/platform-admin/exports/request/", {
            "export_type": "AUDIT_LOGS",
            "purpose": "Security review",
            "format": "JSON"
        })
        self.assertEqual(res_req.status_code, status.HTTP_201_CREATED)
        export_id = res_req.data["data"]["id"]

        # Download JSON
        res_down = self.client.get(f"/api/platform-admin/exports/{export_id}/download/")
        self.assertEqual(res_down.status_code, status.HTTP_200_OK)
        self.assertEqual(res_down["Content-Type"], "application/json")
        data = json.loads(res_down.content.decode())
        self.assertIsInstance(data, list)

    def test_create_platform_admin_command(self):
        out = io.StringIO()
        call_command(
            "create_platform_admin",
            email="cmd_admin@muniim.internal",
            password="CmdPassword123!",
            name="Command Admin",
            role="OPERATIONS_ADMIN",
            mfa=True,
            stdout=out
        )
        output = out.getvalue()
        self.assertIn("[SUCCESS]", output)
        self.assertIn("MFA:      Enabled", output)
        self.assertIn("Secret:", output)
        self.assertIn("OTP URI:", output)

        admin = PlatformAdmin.objects.get(email="cmd_admin@muniim.internal")
        self.assertEqual(admin.full_name, "Command Admin")
        self.assertEqual(admin.role, PlatformRole.OPERATIONS_ADMIN)
        self.assertTrue(admin.mfa_enabled)
        self.assertIsNotNone(admin.mfa_secret)
        self.assertTrue(admin.check_password("CmdPassword123!"))

    def test_admin_login_mfa_failsafe_cannot_bypass(self):
        # Create admin with mfa_enabled=True but empty mfa_secret
        admin_no_secret = PlatformAdmin(
            email="mfa_test@muniim.internal",
            full_name="MFA Test Admin",
            role=PlatformRole.SUPPORT_ADMIN,
            is_active=True,
            mfa_enabled=True,
            mfa_secret=None
        )
        admin_no_secret.set_password("MfaPass123!")
        admin_no_secret.save()

        # Login should NOT bypass MFA
        res_login = self.client.post("/api/platform-admin/auth/login/", {
            "email": "mfa_test@muniim.internal",
            "password": "MfaPass123!"
        })
        self.assertEqual(res_login.status_code, status.HTTP_200_OK)
        self.assertTrue(res_login.data.get("mfa_required"))
        self.assertIn("challenge_token", res_login.data)

        # Verify mfa_secret was initialized
        admin_no_secret.refresh_from_db()
        self.assertIsNotNone(admin_no_secret.mfa_secret)

    def test_user_reactivation_does_not_reactivate_suspended_store_memberships(self):
        self._auth_as_owner()

        # Create second store that is suspended
        suspended_biz = Business.objects.create(
            name="Suspended Pharmacy",
            owner=self.biz_user,
            industry_type=IndustryType.PHARMACY,
            status=BusinessStatus.SUSPENDED,
            is_active=False
        )
        suspended_member = BusinessMember.objects.create(
            business=suspended_biz,
            user=self.biz_user,
            role=MemberRole.STAFF,
            is_active=False
        )

        # Deactivate user
        self.client.post(f"/api/platform-admin/users/{self.biz_user.id}/deactivate/", {
            "reason": "Deactivation test"
        })

        # Reactivate user
        res_react = self.client.post(f"/api/platform-admin/users/{self.biz_user.id}/activate/")
        self.assertEqual(res_react.status_code, status.HTTP_200_OK)

        # Active store membership should be reactivated
        self.member.refresh_from_db()
        self.assertTrue(self.member.is_active)

        # Suspended store membership should remain inactive
        suspended_member.refresh_from_db()
        self.assertFalse(suspended_member.is_active)

    def test_approvals_list_all_filter(self):
        self._auth_as_owner()
        # Create an executed approval
        ApprovalRequest.objects.create(
            action_type="TEST_ACTION",
            status=ApprovalStatus.EXECUTED,
            requested_by=self.owner,
            approver=self.sec_admin,
            reason="Test executed action",
            expires_at=timezone.now() + timedelta(days=1)
        )

        # Default query returns all requests without omitting executed or approved ones
        res_default = self.client.get("/api/platform-admin/approvals/")
        self.assertEqual(res_default.status_code, status.HTTP_200_OK)
        statuses_default = [item["status"] for item in res_default.data["data"]]
        self.assertIn("EXECUTED", statuses_default)

        # Query with status=PENDING returns only pending
        res_pending = self.client.get("/api/platform-admin/approvals/?status=PENDING")
        self.assertEqual(res_pending.status_code, status.HTTP_200_OK)
        for item in res_pending.data["data"]:
            self.assertEqual(item["status"], "PENDING")

        # Query with status=all returns both pending and executed
        res_all = self.client.get("/api/platform-admin/approvals/?status=all")
        self.assertEqual(res_all.status_code, status.HTTP_200_OK)
        statuses = [item["status"] for item in res_all.data["data"]]
        self.assertIn("EXECUTED", statuses)

    def test_alerts_severity_all_filter(self):
        self._auth_as_owner()
        PlatformAlert.objects.create(
            severity="CRITICAL",
            category="SECURITY",
            title="Critical Alert Test",
            message="Test critical alert message",
            status=AlertStatus.OPEN
        )
        PlatformAlert.objects.create(
            severity="WARNING",
            category="INFRASTRUCTURE",
            title="Warning Alert Test",
            message="Test warning alert message",
            status=AlertStatus.OPEN
        )

        # Filter with severity=all
        res_all = self.client.get("/api/platform-admin/alerts/?severity=all")
        self.assertEqual(res_all.status_code, status.HTTP_200_OK)
        severities = [a["severity"] for a in res_all.data["data"]]
        self.assertIn("CRITICAL", severities)
        self.assertIn("WARNING", severities)

        # Filter with severity=critical
        res_crit = self.client.get("/api/platform-admin/alerts/?severity=critical")
        self.assertEqual(res_crit.status_code, status.HTTP_200_OK)
        for a in res_crit.data["data"]:
            self.assertEqual(a["severity"], "CRITICAL")

    def test_maintenance_window_invalid_time_range(self):
        self._auth_as_owner()
        now = timezone.now()
        res = self.client.post("/api/platform-admin/operations/maintenance/schedule/", {
            "title": "Invalid Window",
            "starts_at": (now + timedelta(hours=2)).isoformat(),
            "ends_at": (now + timedelta(hours=1)).isoformat(), # ends before start
            "scope": "FULL_PLATFORM"
        })
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("ends_at", res.data["errors"])

    def test_export_xlsx_binary_download(self):
        self._auth_as_owner()
        res_req = self.client.post("/api/platform-admin/exports/request/", {
            "export_type": "BUSINESSES",
            "purpose": "Statutory audit test",
            "format": "XLSX"
        })
        self.assertEqual(res_req.status_code, status.HTTP_201_CREATED)
        export_id = res_req.data["data"]["id"]

        res_down = self.client.get(f"/api/platform-admin/exports/{export_id}/download/")
        self.assertEqual(res_down.status_code, status.HTTP_200_OK)
        self.assertEqual(
            res_down["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        self.assertTrue(len(res_down.content) > 100)

    def test_extend_trial_from_past_expiry(self):
        self._auth_as_owner()
        # Set subscription trial_ends_at in past
        self.subscription.trial_ends_at = timezone.now() - timedelta(days=5)
        self.subscription.status = SubscriptionStatus.PAST_DUE
        self.subscription.save()

        res = self.client.post(f"/api/platform-admin/subscriptions/{self.subscription.id}/extend-trial/", {
            "additional_days": 10,
            "reason": "Grace period extension"
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.subscription.refresh_from_db()
        # New trial_ends_at should be >= now + 9 days
        self.assertTrue(self.subscription.trial_ends_at > timezone.now() + timedelta(days=9))
        self.assertEqual(self.subscription.status, SubscriptionStatus.TRIAL)

    def test_approvals_stats_endpoint(self):
        self._auth_as_owner()
        # Create requests in various statuses
        ApprovalRequest.objects.create(
            action_type="TEST_PENDING",
            status=ApprovalStatus.PENDING,
            requested_by=self.sec_admin,
            reason="Pending check",
            expires_at=timezone.now() + timedelta(days=1)
        )
        ApprovalRequest.objects.create(
            action_type="TEST_EXECUTED",
            status=ApprovalStatus.EXECUTED,
            requested_by=self.owner,
            approver=self.sec_admin,
            reason="Executed check",
            expires_at=timezone.now() + timedelta(days=1)
        )
        ApprovalRequest.objects.create(
            action_type="TEST_REJECTED",
            status=ApprovalStatus.REJECTED,
            requested_by=self.owner,
            approver=self.sec_admin,
            reason="Rejected check",
            expires_at=timezone.now() + timedelta(days=1)
        )

        res = self.client.get("/api/platform-admin/approvals/stats/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data["success"])
        stats_data = res.data["data"]
        self.assertGreaterEqual(stats_data["pending"], 1)
        self.assertGreaterEqual(stats_data["approved"], 1)
        self.assertGreaterEqual(stats_data["rejected"], 1)
        self.assertEqual(stats_data["total"], stats_data["pending"] + stats_data["approved"] + stats_data["rejected"])

    def test_approvals_filter_by_approved_and_rejected(self):
        self._auth_as_owner()
        ApprovalRequest.objects.create(
            action_type="TEST_EXECUTED_2",
            status=ApprovalStatus.EXECUTED,
            requested_by=self.owner,
            approver=self.sec_admin,
            reason="Executed 2",
            expires_at=timezone.now() + timedelta(days=1)
        )
        ApprovalRequest.objects.create(
            action_type="TEST_REJECTED_2",
            status=ApprovalStatus.REJECTED,
            requested_by=self.owner,
            approver=self.sec_admin,
            reason="Rejected 2",
            expires_at=timezone.now() + timedelta(days=1)
        )

        # Query with status=APPROVED should find EXECUTED requests
        res_approved = self.client.get("/api/platform-admin/approvals/?status=APPROVED")
        self.assertEqual(res_approved.status_code, status.HTTP_200_OK)
        for item in res_approved.data["data"]:
            self.assertIn(item["status"], ["APPROVED", "EXECUTED"])
            self.assertEqual(item["governance_status"], "APPROVED")
            self.assertIn("target_user", item)
            self.assertIn("submitted_at", item)

        # Query with status=REJECTED
        res_rejected = self.client.get("/api/platform-admin/approvals/?status=REJECTED")
        self.assertEqual(res_rejected.status_code, status.HTTP_200_OK)
        for item in res_rejected.data["data"]:
            self.assertEqual(item["status"], "REJECTED")
            self.assertEqual(item["governance_status"], "REJECTED")

    def test_approvals_search_and_time_filters(self):
        self._auth_as_owner()
        ApprovalRequest.objects.create(
            action_type="UNIQUE_SEARCH_ACTION",
            status=ApprovalStatus.PENDING,
            requested_by=self.sec_admin,
            reason="Special needle in haystack reason",
            expires_at=timezone.now() + timedelta(days=1)
        )

        # Search by keyword
        res_search = self.client.get("/api/platform-admin/approvals/?q=needle&status=all")
        self.assertEqual(res_search.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(res_search.data["data"]), 1)
        self.assertEqual(res_search.data["data"][0]["action_type"], "UNIQUE_SEARCH_ACTION")

        # Time filter (last 7 days)
        res_time = self.client.get("/api/platform-admin/approvals/?time_range=7d&status=all")
        self.assertEqual(res_time.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(res_time.data["data"]), 1)

    def test_business_governance_tracking(self):
        self._auth_as_owner()
        # Request deletion of test business
        res_del = self.client.post(f"/api/platform-admin/businesses/{self.business.id}/delete-request/", {
            "reason": "Statutory GDPR erasure request",
            "typed_confirmation": self.business.name
        })
        self.assertEqual(res_del.status_code, status.HTTP_202_ACCEPTED)
        app_id = res_del.data["approval_request_id"]

        # Inspect business profile, verifying pending delete request is tracked
        res_biz = self.client.get(f"/api/platform-admin/businesses/{self.business.id}/")
        self.assertEqual(res_biz.status_code, status.HTTP_200_OK)
        self.assertTrue(res_biz.data["data"]["has_pending_delete_request"])
        self.assertEqual(res_biz.data["data"]["pending_delete_request_id"], app_id)
        self.assertGreaterEqual(len(res_biz.data["data"]["approval_history"]), 1)

        # Switch to security admin to approve
        self._auth_as_sec_admin()
        res_approve = self.client.post(f"/api/platform-admin/approvals/{app_id}/approve/", {
            "decision_note": "Legal compliance verified"
        })
        self.assertEqual(res_approve.status_code, status.HTTP_200_OK)

        # Verify business detail now shows approved in governance history
        self._auth_as_owner()
        res_biz_after = self.client.get(f"/api/platform-admin/businesses/{self.business.id}/")
        self.assertEqual(res_biz_after.status_code, status.HTTP_200_OK)
        self.assertFalse(res_biz_after.data["data"]["has_pending_delete_request"])
        history = res_biz_after.data["data"]["approval_history"]
        approved_item = next(h for h in history if h["id"] == app_id)
        self.assertEqual(approved_item["status"], "APPROVED")
        self.assertEqual(approved_item["decision_note"], "Legal compliance verified")


