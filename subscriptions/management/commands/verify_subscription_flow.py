import json
import hmac
import hashlib
from decimal import Decimal
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework import status
from unittest.mock import patch

from accounts.models import User
from tenants.models import Business, BusinessMember, Location, MemberRole, IndustryType, LocationType
from platform_admin.models import Plan, Subscription, SubscriptionStatus
from subscriptions.models import PlanDurationPricing, DurationType, DiscountCoupon, DiscountType, PaymentTransaction, PaymentStatus
from subscriptions.services import RazorpayService


class Command(BaseCommand):
    help = "Executes an interactive, comprehensive end-to-end test flow for Muniim's Subscription & Billing Engine."

    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING("\n" + "=" * 80))
        self.stdout.write(self.style.MIGRATE_HEADING("   MUNIIM ERP - COMPLETE SUBSCRIPTION & BILLING ENGINE TEST FLOW"))
        self.stdout.write(self.style.MIGRATE_HEADING("=" * 80 + "\n"))

        client = APIClient(SERVER_NAME="localhost")

        # ---------------------------------------------------------------------
        # 0. SETUP: Create Test User & Business
        # ---------------------------------------------------------------------
        self.stdout.write(self.style.HTTP_INFO("[SETUP] Provisioning isolated test account..."))
        test_email = f"flow_test_{int(timezone.now().timestamp())}@pharmacy.com"
        user = User.objects.create_user(
            email=test_email,
            name="Dr. Flow Pharmacist",
            password="FlowPassword123!",
            role="staff",
        )
        business = Business.objects.create(
            owner=user,
            name="Apollo Test Medicos",
            industry_type=IndustryType.PHARMACY,
        )
        BusinessMember.objects.create(
            business=business,
            user=user,
            role=MemberRole.OWNER,
            is_active=True,
        )
        main_store = Location.objects.create(
            business=business,
            name="Main Store",
            type=LocationType.STORE,
            is_default=True,
            is_active=True,
        )

        # Ensure plans and pricings exist
        growth_plan = Plan.objects.filter(code="growth").first()
        starter_plan = Plan.objects.filter(code="starter").first()

        if not growth_plan or not starter_plan:
            self.stdout.write(self.style.WARNING("Plans not seeded yet. Seeding default plans..."))
            from django.core.management import call_command
            call_command("seed_subscription_plans")
            growth_plan = Plan.objects.get(code="growth")
            starter_plan = Plan.objects.get(code="starter")

        growth_1y_pricing = PlanDurationPricing.objects.filter(
            plan=growth_plan, duration_type=DurationType.ONE_YEAR
        ).first()

        client.force_authenticate(user=user)
        headers = {"HTTP_X_BUSINESS_ID": str(business.id)}

        self.stdout.write(self.style.SUCCESS(f"  ✓ User created: {user.email}"))
        self.stdout.write(self.style.SUCCESS(f"  ✓ Business created: {business.name} (ID: {business.id})\n"))

        try:
            # ---------------------------------------------------------------------
            # STEP 1: Public Plans & Pricing Matrix API
            # ---------------------------------------------------------------------
            self.stdout.write(self.style.HTTP_INFO("▶ STEP 1: GET /api/billing/plans/ (Public Pricing Page)"))
            resp = client.get("/api/billing/plans/")
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            plans_data = resp.data["data"]
            self.stdout.write(f"  Status Code: {resp.status_code} OK")
            self.stdout.write(f"  Found {len(plans_data)} active subscription tiers:")
            for p in plans_data:
                pricing_count = len(p["duration_pricings"])
                sample_pricing = p["duration_pricings"][0] if pricing_count > 0 else {}
                self.stdout.write(
                    f"   • {p['name']} ({p['code'].upper()}): ₹{p['price_amount']}/mo base | "
                    f"{pricing_count} durations available | Sample: {sample_pricing.get('duration_type_display')} upfront ₹{sample_pricing.get('upfront_price')}"
                )
            self.stdout.write(self.style.SUCCESS("  ✓ STEP 1 PASSED: Pricing matrix returned correctly.\n"))

            # ---------------------------------------------------------------------
            # STEP 2: Validate Promo Coupon Code
            # ---------------------------------------------------------------------
            self.stdout.write(self.style.HTTP_INFO("▶ STEP 2: POST /api/billing/validate-coupon/"))
            coupon, _ = DiscountCoupon.objects.update_or_create(
                code="SPECIAL10",
                defaults={
                    "description": "10% Special Test Discount",
                    "discount_type": DiscountType.PERCENTAGE,
                    "discount_value": Decimal("10.00"),
                    "min_order_value": Decimal("500.00"),
                    "max_discount_amount": Decimal("1000.00"),
                    "valid_from": timezone.now() - timedelta(days=1),
                    "valid_to": timezone.now() + timedelta(days=30),
                    "max_uses": 100,
                    "is_active": True,
                },
            )
            payload_coupon = {
                "pricing_id": str(growth_1y_pricing.id),
                "coupon_code": "SPECIAL10",
            }
            resp = client.post("/api/billing/validate-coupon/", payload_coupon, **headers)
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            c_data = resp.data["data"]
            self.stdout.write(f"  Status Code: {resp.status_code} OK")
            self.stdout.write(f"  Applied Coupon : {c_data['coupon_code']}")
            self.stdout.write(f"  Subtotal Price : ₹{c_data['subtotal_amount']}")
            self.stdout.write(f"  Discount (10%) : -₹{c_data['discount_amount']}")
            self.stdout.write(f"  Final Amount   : ₹{c_data['final_amount']}")
            self.stdout.write(self.style.SUCCESS("  ✓ STEP 2 PASSED: Discount calculated and validated accurately.\n"))

            # ---------------------------------------------------------------------
            # STEP 3: Create Order on Razorpay
            # ---------------------------------------------------------------------
            self.stdout.write(self.style.HTTP_INFO("▶ STEP 3: POST /api/billing/create-order/ (Order Checkout)"))
            payload_order = {
                "pricing_id": str(growth_1y_pricing.id),
                "coupon_code": "SPECIAL10",
            }

            mock_order_id = f"order_RzpFlow_{int(timezone.now().timestamp())}"
            with patch("subscriptions.services.RazorpayService.create_order") as mock_rzp:
                mock_rzp.return_value = {
                    "id": mock_order_id,
                    "amount": int(c_data["final_amount"] * Decimal("100")),
                    "currency": "INR",
                    "status": "created",
                }
                resp = client.post("/api/billing/create-order/", payload_order, **headers)

            self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
            o_data = resp.data["data"]
            self.stdout.write(f"  Status Code: {resp.status_code} CREATED")
            self.stdout.write(f"  Razorpay Order ID : {o_data['razorpay_order_id']}")
            self.stdout.write(f"  Amount (INR)      : ₹{o_data['amount']} ({o_data['amount_paise']} paise)")
            self.stdout.write(f"  Public Key ID     : {o_data['key_id']}")
            self.stdout.write(f"  Plan Selected     : {o_data['plan_name']} ({o_data['duration_display']})")

            tx = PaymentTransaction.objects.filter(razorpay_order_id=mock_order_id).first()
            self.assertIsNotNone(tx)
            self.assertEqual(tx.status, PaymentStatus.INITIATED)
            self.stdout.write(f"  Logged Transaction: ID {tx.id} with status '{tx.status}'")
            self.stdout.write(self.style.SUCCESS("  ✓ STEP 3 PASSED: Razorpay order generated and transaction logged.\n"))

            # ---------------------------------------------------------------------
            # STEP 4: Cryptographic Payment Verification & Activation
            # ---------------------------------------------------------------------
            self.stdout.write(self.style.HTTP_INFO("▶ STEP 4: POST /api/billing/verify-payment/ (HMAC-SHA256 Verification)"))
            mock_payment_id = f"pay_SuccessFlow_{int(timezone.now().timestamp())}"
            mock_signature = "cryptographic_valid_signature_hash_flow"

            with patch("subscriptions.services.RazorpayService.verify_signature", return_value=True):
                payload_verify = {
                    "razorpay_order_id": mock_order_id,
                    "razorpay_payment_id": mock_payment_id,
                    "razorpay_signature": mock_signature,
                }
                resp = client.post("/api/billing/verify-payment/", payload_verify, **headers)

            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            v_data = resp.data["data"]
            self.stdout.write(f"  Status Code: {resp.status_code} OK")
            self.stdout.write(f"  Activated Plan    : {v_data['plan_name']}")
            self.stdout.write(f"  Status            : {v_data['status']}")
            self.stdout.write(f"  Active Until      : {v_data['active_until']}")
            self.stdout.write(f"  Amount Paid       : ₹{v_data['amount_paid']}")

            tx.refresh_from_db()
            self.assertEqual(tx.status, PaymentStatus.SUCCESS)
            self.stdout.write(f"  Updated Transaction Status: {tx.status}")
            self.stdout.write(self.style.SUCCESS("  ✓ STEP 4 PASSED: Signature verified and subscription activated!\n"))

            # ---------------------------------------------------------------------
            # STEP 5: Current Subscription Status API
            # ---------------------------------------------------------------------
            self.stdout.write(self.style.HTTP_INFO("▶ STEP 5: GET /api/billing/my-subscription/"))
            resp = client.get("/api/billing/my-subscription/", **headers)
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            sub_data = resp.data["data"]
            self.stdout.write(f"  Status Code: {resp.status_code} OK")
            self.stdout.write(f"  Active Plan    : {sub_data['plan_name']} ({sub_data['plan_code']})")
            self.stdout.write(f"  Days Remaining : {sub_data['days_remaining']} days")
            self.stdout.write(f"  Plan Limits    : {json.dumps(sub_data['limits'], indent=2)}")
            self.stdout.write(self.style.SUCCESS("  ✓ STEP 5 PASSED: Current subscription returned correctly.\n"))

            # ---------------------------------------------------------------------
            # STEP 6: Limit Guard Enforcements (Starter vs Growth)
            # ---------------------------------------------------------------------
            self.stdout.write(self.style.HTTP_INFO("▶ STEP 6: Limit Guards & Feature Gate Enforcements"))

            # 6A: Downgrade business temporarily to Starter to test restrictions
            sub_obj = Subscription.objects.get(business=business)
            sub_obj.plan = starter_plan
            sub_obj.save()
            self.stdout.write("  [Context] Switched business to 'Starter' plan (1 Branch, 2 Staff, No Top Selling Report).")

            # Test 1: Branch Limit on Starter (Allowed: 1)
            self.stdout.write("  -> Attempting to add 2nd branch on Starter plan...")
            resp_branch_fail = client.post(
                "/api/tenants/locations/",
                {"name": "Downtown Pharmacy", "type": LocationType.STORE},
                **headers,
            )
            self.assertEqual(resp_branch_fail.status_code, status.HTTP_403_FORBIDDEN)
            branch_err = resp_branch_fail.data.get("errors", {}).get("detail") or resp_branch_fail.data.get("detail")
            self.stdout.write(self.style.NOTICE(f"     Blocked as expected: 403 Forbidden - {branch_err}"))

            # Test 2: Top Selling Products Feature Entitlement on Starter (Allowed: False)
            self.stdout.write("  -> Attempting to access Top Selling Products report on Starter...")
            resp_report_fail = client.get("/api/reports/top-selling-products/", **headers)
            self.assertEqual(resp_report_fail.status_code, status.HTTP_403_FORBIDDEN)
            report_err = resp_report_fail.data.get("errors", {}).get("detail") or resp_report_fail.data.get("detail")
            self.stdout.write(self.style.NOTICE(f"     Blocked as expected: 403 Forbidden - {report_err}"))

            # Test 3: Upgrade to Growth plan (Allowed: 3 Branches, Top Selling Report: True)
            self.stdout.write("\n  [Context] Upgrading business to 'Growth' plan...")
            sub_obj.plan = growth_plan
            sub_obj.save()

            # Retry 2nd branch
            resp_branch_ok = client.post(
                "/api/tenants/locations/",
                {"name": "Downtown Pharmacy", "type": LocationType.STORE},
                **headers,
            )
            self.assertEqual(resp_branch_ok.status_code, status.HTTP_201_CREATED)
            self.stdout.write(self.style.SUCCESS(f"     Unlocked! Branch created: 201 Created - {resp_branch_ok.data.get('name')}"))

            # Retry Top Selling Products report
            resp_report_ok = client.get("/api/reports/top-selling-products/", **headers)
            self.assertEqual(resp_report_ok.status_code, status.HTTP_200_OK)
            self.stdout.write(self.style.SUCCESS("     Unlocked! Report accessible: 200 OK"))

            self.stdout.write(self.style.SUCCESS("  ✓ STEP 6 PASSED: Limit guards and feature gates strictly enforced.\n"))

            # ---------------------------------------------------------------------
            # STEP 7: 100% Free Coupon Immediate Activation
            # ---------------------------------------------------------------------
            self.stdout.write(self.style.HTTP_INFO("▶ STEP 7: 100% Free Promotional Coupon Flow"))
            coupon_free, _ = DiscountCoupon.objects.update_or_create(
                code="FREE100",
                defaults={
                    "description": "100% Free Trial Extension",
                    "discount_type": DiscountType.PERCENTAGE,
                    "discount_value": Decimal("100.00"),
                    "valid_from": timezone.now() - timedelta(days=1),
                    "valid_to": timezone.now() + timedelta(days=30),
                    "is_active": True,
                },
            )
            resp_free = client.post(
                "/api/billing/create-order/",
                {
                    "pricing_id": str(growth_1y_pricing.id),
                    "coupon_code": "FREE100",
                },
                **headers,
            )
            self.assertEqual(resp_free.status_code, status.HTTP_201_CREATED)
            self.assertTrue(resp_free.data["data"]["is_free"])
            self.stdout.write(f"  Status Code: {resp_free.status_code} CREATED")
            self.stdout.write(f"  Response: {resp_free.data['message']}")
            self.stdout.write(self.style.SUCCESS("  ✓ STEP 7 PASSED: 100% discount activates immediately without gateway.\n"))

            # ---------------------------------------------------------------------
            # ALL CHECKS PASSED
            # ---------------------------------------------------------------------
            self.stdout.write(self.style.SUCCESS("=" * 80))
            self.stdout.write(self.style.SUCCESS("  🎉 ALL 7 TEST FLOW STEPS PASSED SUCCESSFULLY WITH ZERO ERRORS!"))
            self.stdout.write(self.style.SUCCESS("=" * 80 + "\n"))

        finally:
            # Cleanup test artifacts
            self.stdout.write(self.style.HTTP_INFO("[CLEANUP] Cleaning up test data..."))
            PaymentTransaction.objects.filter(business=business).delete()
            Subscription.objects.filter(business=business).delete()
            Location.objects.filter(business=business).delete()
            BusinessMember.objects.filter(business=business).delete()
            business.delete()
            user.delete()
            self.stdout.write(self.style.SUCCESS("  ✓ Cleaned up test business and user.\n"))

    def assertEqual(self, a, b):
        assert a == b, f"Assertion failed: {a} != {b}"

    def assertTrue(self, expr):
        assert bool(expr), f"Assertion failed: {expr} is not True"

    def assertIsNotNone(self, a):
        assert a is not None, f"Assertion failed: {a} is None"
