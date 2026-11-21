import hmac
import hashlib
from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework import status
from unittest.mock import patch

from accounts.models import User
from tenants.models import Business, BusinessMember, MemberRole, Location, LocationType, IndustryType
from platform_admin.models import Plan, Subscription, SubscriptionStatus, BillingInterval
from catalog.models import Category, Unit, Product
from sales.models import Invoice
from subscriptions.guards import SubscriptionGuard
from subscriptions.models import (
    PlanDurationPricing,
    DurationType,
    DiscountCoupon,
    DiscountType,
    PaymentTransaction,
    PaymentStatus,
)
from subscriptions.services import RazorpayService, BillingService


class SubscriptionModelTests(APITestCase):
    def setUp(self):
        self.plan = Plan.objects.create(
            code="starter_test",
            name="Starter Test",
            price_amount=Decimal("399.00"),
            billing_interval=BillingInterval.MONTHLY,
            status="ACTIVE",
        )
        self.pricing_1y = PlanDurationPricing.objects.create(
            plan=self.plan,
            duration_type=DurationType.ONE_YEAR,
            duration_months=12,
            upfront_price=Decimal("3999.00"),
            badge_text="Recommended",
        )

    def test_effective_monthly_and_savings_calculation(self):
        # Base total for 12 months at ₹399/mo = ₹4,788
        # Upfront price = ₹3,999
        # Savings = ₹4,788 - ₹3,999 = ₹789
        self.assertEqual(self.pricing_1y.effective_monthly_price, Decimal("333.25"))
        self.assertEqual(self.pricing_1y.base_total_price, Decimal("4788.00"))
        self.assertEqual(self.pricing_1y.savings_amount, Decimal("789.00"))
        self.assertAlmostEqual(self.pricing_1y.savings_percentage, 16.5, places=1)

    def test_coupon_percentage_calculation_and_cap(self):
        coupon = DiscountCoupon.objects.create(
            code="TEST20",
            discount_type=DiscountType.PERCENTAGE,
            discount_value=Decimal("20.00"),
            min_order_value=Decimal("1000.00"),
            max_discount_amount=Decimal("500.00"),
            valid_from=timezone.now() - timedelta(days=1),
            valid_to=timezone.now() + timedelta(days=10),
            max_uses=10,
        )
        is_valid, _ = coupon.is_valid_for(self.plan, Decimal("3999.00"))
        self.assertTrue(is_valid)

        # 20% of ₹3999 is ₹799.80, but capped at ₹500
        discount = coupon.calculate_discount(Decimal("3999.00"))
        self.assertEqual(discount, Decimal("500.00"))

    def test_coupon_flat_calculation(self):
        coupon = DiscountCoupon.objects.create(
            code="FLAT200",
            discount_type=DiscountType.FLAT,
            discount_value=Decimal("200.00"),
            min_order_value=Decimal("500.00"),
            valid_from=timezone.now() - timedelta(days=1),
            valid_to=timezone.now() + timedelta(days=10),
        )
        discount = coupon.calculate_discount(Decimal("1099.00"))
        self.assertEqual(discount, Decimal("200.00"))


class RazorpayServiceTests(APITestCase):
    @patch("subscriptions.services.config")
    def test_verify_signature_success(self, mock_config):
        mock_config.side_effect = lambda k, default="": "test_secret_123" if k == "KEY_SECRET" else "test_key_id"
        order_id = "order_12345"
        payment_id = "pay_67890"

        # Generate correct signature
        msg = f"{order_id}|{payment_id}".encode("utf-8")
        correct_sig = hmac.new("test_secret_123".encode("utf-8"), msg, hashlib.sha256).hexdigest()

        is_valid = RazorpayService.verify_signature(order_id, payment_id, correct_sig)
        self.assertTrue(is_valid)

    @patch("subscriptions.services.config")
    def test_verify_signature_tampered_fails(self, mock_config):
        mock_config.side_effect = lambda k, default="": "test_secret_123" if k == "KEY_SECRET" else "test_key_id"
        is_valid = RazorpayService.verify_signature("order_12345", "pay_67890", "fake_signature_tampered")
        self.assertFalse(is_valid)


class BillingAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="pharma.owner@medicos.com",
            name="Pharma Owner",
            password="SecurePassword123!",
            role="staff",
        )
        self.business = Business.objects.create(
            owner=self.user,
            name="Apex Pharmacy",
            industry_type=IndustryType.PHARMACY,
        )
        self.member = BusinessMember.objects.create(
            business=self.business,
            user=self.user,
            role=MemberRole.OWNER,
            is_active=True,
        )
        self.plan = Plan.objects.create(
            code="growth",
            name="Growth",
            price_amount=Decimal("799.00"),
            billing_interval=BillingInterval.MONTHLY,
            status="ACTIVE",
            sort_order=2,
            limits={"max_businesses": 3, "max_branches": 3, "max_staff": 3},
        )
        self.pricing = PlanDurationPricing.objects.create(
            plan=self.plan,
            duration_type=DurationType.ONE_YEAR,
            duration_months=12,
            upfront_price=Decimal("7499.00"),
            badge_text="Recommended",
            is_active=True,
        )
        self.client.force_authenticate(user=self.user)

    def test_public_plans_list_api(self):
        resp = self.client.get("/api/billing/plans/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertGreaterEqual(len(resp.data["data"]), 1)
        plan_data = resp.data["data"][0]
        self.assertEqual(plan_data["code"], "growth")
        self.assertEqual(len(plan_data["duration_pricings"]), 1)
        self.assertEqual(Decimal(str(plan_data["duration_pricings"][0]["upfront_price"])), Decimal("7499.00"))

    def test_validate_coupon_api(self):
        coupon = DiscountCoupon.objects.create(
            code="SPECIAL10",
            discount_type=DiscountType.PERCENTAGE,
            discount_value=Decimal("10.00"),
            valid_from=timezone.now() - timedelta(days=1),
            valid_to=timezone.now() + timedelta(days=10),
            is_active=True,
        )
        resp = self.client.post("/api/billing/validate-coupon/", {
            "pricing_id": str(self.pricing.id),
            "coupon_code": "SPECIAL10",
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # 10% of 7499 = 749.90, final = 6749.10
        self.assertEqual(Decimal(str(resp.data["data"]["discount_amount"])), Decimal("749.90"))
        self.assertEqual(Decimal(str(resp.data["data"]["final_amount"])), Decimal("6749.10"))

    @patch("subscriptions.services.RazorpayService.create_order")
    @patch("subscriptions.views.config")
    def test_create_razorpay_order_api(self, mock_config, mock_create_order):
        mock_config.side_effect = lambda k, default="": "rzp_test_public_key" if k == "KEY_ID" else "rzp_test_secret"
        mock_create_order.return_value = {
            "id": "order_MockRazorpay123",
            "amount": 749900,
            "currency": "INR",
            "status": "created",
        }

        resp = self.client.post(
            "/api/billing/create-order/",
            {"pricing_id": str(self.pricing.id)},
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["data"]["razorpay_order_id"], "order_MockRazorpay123")
        self.assertEqual(resp.data["data"]["key_id"], "rzp_test_public_key")
        self.assertEqual(Decimal(str(resp.data["data"]["amount"])), Decimal("7499.00"))

        # Verify transaction logged in DB
        tx = PaymentTransaction.objects.filter(razorpay_order_id="order_MockRazorpay123").first()
        self.assertIsNotNone(tx)
        self.assertEqual(tx.status, PaymentStatus.INITIATED)

    def test_full_discount_coupon_activates_immediately(self):
        DiscountCoupon.objects.create(
            code="FREE100",
            discount_type=DiscountType.PERCENTAGE,
            discount_value=Decimal("100.00"),
            valid_from=timezone.now() - timedelta(days=1),
            valid_to=timezone.now() + timedelta(days=10),
            is_active=True,
        )
        resp = self.client.post(
            "/api/billing/create-order/",
            {
                "pricing_id": str(self.pricing.id),
                "coupon_code": "FREE100",
            },
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp.data["data"]["is_free"])

        # Check subscription is immediately active
        sub = Subscription.objects.get(business=self.business)
        self.assertEqual(sub.status, SubscriptionStatus.ACTIVE)
        self.assertEqual(sub.plan, self.plan)

    @patch("subscriptions.services.RazorpayService.verify_signature")
    def test_verify_payment_and_activate_subscription(self, mock_verify):
        mock_verify.return_value = True

        tx = PaymentTransaction.objects.create(
            business=self.business,
            pricing=self.pricing,
            razorpay_order_id="order_Verify123",
            subtotal_amount=Decimal("7499.00"),
            final_amount=Decimal("7499.00"),
            status=PaymentStatus.INITIATED,
        )

        resp = self.client.post(
            "/api/billing/verify-payment/",
            {
                "razorpay_order_id": "order_Verify123",
                "razorpay_payment_id": "pay_Success987",
                "razorpay_signature": "mock_valid_signature_hash",
            },
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])

        # Check transaction marked SUCCESS
        tx.refresh_from_db()
        self.assertEqual(tx.status, PaymentStatus.SUCCESS)
        self.assertEqual(tx.razorpay_payment_id, "pay_Success987")

        # Check Subscription active
        sub = Subscription.objects.get(business=self.business)
        self.assertEqual(sub.status, SubscriptionStatus.ACTIVE)
        self.assertEqual(sub.plan, self.plan)
        self.assertIsNotNone(sub.current_period_end)

    def test_my_subscription_api(self):
        Subscription.objects.create(
            business=self.business,
            plan=self.plan,
            status=SubscriptionStatus.ACTIVE,
            current_period_start=timezone.now(),
            current_period_end=timezone.now() + timedelta(days=365),
        )
        resp = self.client.get(
            "/api/billing/my-subscription/",
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["data"]["status"], "ACTIVE")
        self.assertEqual(resp.data["data"]["plan_code"], "growth")
        self.assertEqual(resp.data["data"]["duration_display"], "1 Year")
        self.assertEqual(resp.data["data"]["duration_type"], "1_YEAR")
        self.assertEqual(resp.data["data"]["duration_months"], 12)
        self.assertGreaterEqual(resp.data["data"]["days_remaining"], 364)


class SubscriptionGuardTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="guard.owner@test.com",
            name="Guard Owner",
            password="SecurePassword123!",
            role="staff",
        )
        self.staff_user1 = User.objects.create_user(
            email="staff1@test.com",
            name="Staff One",
            password="SecurePassword123!",
        )
        self.staff_user2 = User.objects.create_user(
            email="staff2@test.com",
            name="Staff Two",
            password="SecurePassword123!",
        )
        self.business = Business.objects.create(
            owner=self.user,
            name="Guard Pharmacy",
            industry_type=IndustryType.PHARMACY,
        )
        self.member = BusinessMember.objects.create(
            business=self.business,
            user=self.user,
            role=MemberRole.OWNER,
            is_active=True,
        )
        self.location = Location.objects.create(
            business=self.business,
            name="Main Store",
            type=LocationType.STORE,
            is_default=True,
            is_active=True,
        )

        self.starter_plan = Plan.objects.create(
            code="starter_guard",
            name="Starter Guard",
            price_amount=Decimal("399.00"),
            status="ACTIVE",
            limits={
                "max_businesses": 1,
                "max_branches": 1,
                "max_staff": 2,
                "max_products": 2,
                "max_invoices_per_month": 2,
                "analytics_retention_days": 30,
            },
            entitlements={
                "top_selling_products": False,
            },
        )
        self.growth_plan = Plan.objects.create(
            code="growth_guard",
            name="Growth Guard",
            price_amount=Decimal("799.00"),
            status="ACTIVE",
            limits={
                "max_businesses": 3,
                "max_branches": 3,
                "max_staff": 5,
                "max_products": 100,
                "max_invoices_per_month": 100,
                "analytics_retention_days": 90,
            },
            entitlements={
                "top_selling_products": True,
            },
        )
        self.business_plan = Plan.objects.create(
            code="business_guard",
            name="Business Guard",
            price_amount=Decimal("1499.00"),
            status="ACTIVE",
            limits={
                "max_businesses": 10,
                "max_branches": 10,
                "max_staff": 20,
                "max_products": 1000,
                "max_invoices_per_month": 1000,
                "analytics_retention_days": 9999,
            },
            entitlements={
                "top_selling_products": True,
            },
        )

        self.sub = Subscription.objects.create(
            business=self.business,
            plan=self.starter_plan,
            status=SubscriptionStatus.ACTIVE,
            current_period_start=timezone.now(),
            current_period_end=timezone.now() + timedelta(days=30),
        )

        self.client.force_authenticate(user=self.user)

    def test_starter_branch_limit_enforced_and_growth_allowed(self):
        # Starter plan max_branches = 1. Main Store already exists.
        resp = self.client.post(
            "/api/tenants/locations/",
            {"name": "Second Branch", "type": "STORE"},
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("branch(es)", resp.data.get("detail", str(resp.data)))

        # Upgrade to Growth plan (max_branches = 3)
        self.sub.plan = self.growth_plan
        self.sub.save()

        resp_ok = self.client.post(
            "/api/tenants/locations/",
            {"name": "Second Branch", "type": "STORE"},
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp_ok.status_code, status.HTTP_201_CREATED)

    def test_starter_staff_limit_enforced(self):
        # Starter plan max_staff = 2. Owner is 1. Adding 1 staff should succeed.
        resp1 = self.client.post(
            "/api/tenants/members/",
            {"user": self.staff_user1.id, "role": "STAFF"},
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp1.status_code, status.HTTP_201_CREATED)

        # Adding another staff (count = 3) exceeds max_staff of 2 -> 403 Forbidden
        resp2 = self.client.post(
            "/api/tenants/members/",
            {"user": self.staff_user2.id, "role": "STAFF"},
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp2.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("staff logins", resp2.data.get("detail", str(resp2.data)))

    def test_business_limit_enforced(self):
        # User owns 1 business with Starter plan (max_businesses = 1)
        resp = self.client.post(
            "/api/tenants/businesses/",
            {"name": "Second Business", "industry_type": "PHARMACY"},
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("limit of 1 business(es)", resp.data.get("detail", str(resp.data)))

        # Upgrade plan to Growth (max_businesses = 3)
        self.sub.plan = self.growth_plan
        self.sub.save()

        resp_ok = self.client.post(
            "/api/tenants/businesses/",
            {"name": "Second Business", "industry_type": "PHARMACY"},
        )
        self.assertEqual(resp_ok.status_code, status.HTTP_201_CREATED)

    def test_product_limit_enforced(self):
        # Starter plan max_products = 2
        category = Category.objects.create(business=self.business, name="Medicines")
        unit = Unit.objects.create(business=self.business, name="Tablet", short_name="TAB")

        Product.objects.create(
            business=self.business, name="Med A", sku="MED-A",
            category=category, unit=unit, purchase_price=10, selling_price=20,
        )
        Product.objects.create(
            business=self.business, name="Med B", sku="MED-B",
            category=category, unit=unit, purchase_price=10, selling_price=20,
        )

        # 3rd product should be rejected
        resp = self.client.post(
            "/api/catalog/products/",
            {
                "name": "Med C",
                "sku": "MED-C",
                "category": str(category.id),
                "unit": str(unit.id),
                "purchase_price": "10.00",
                "selling_price": "20.00",
            },
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("products", resp.data.get("detail", str(resp.data)))

    def test_monthly_invoice_limit_enforced(self):
        # Starter plan max_invoices_per_month = 2
        Invoice.objects.create(
            business=self.business, location=self.location,
            invoice_date=timezone.now().date(), total_amount=Decimal("100.00"),
        )
        Invoice.objects.create(
            business=self.business, location=self.location,
            invoice_date=timezone.now().date(), total_amount=Decimal("150.00"),
        )

        resp = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "invoice_date": str(timezone.now().date()),
                "items": [],
            },
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("monthly limit of 2 invoices", resp.data.get("detail", str(resp.data)))

    def test_top_selling_products_feature_entitlement(self):
        # Starter plan: top_selling_products entitlement is False -> 403 Forbidden
        resp = self.client.get(
            "/api/reports/top-selling-products/",
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Top Selling Products", resp.data.get("detail", str(resp.data)))

        # Growth plan: top_selling_products entitlement is True -> 200 OK
        self.sub.plan = self.growth_plan
        self.sub.save()

        resp_ok = self.client.get(
            "/api/reports/top-selling-products/",
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp_ok.status_code, status.HTTP_200_OK)

    def test_expired_subscription_blocks_actions(self):
        self.sub.status = SubscriptionStatus.EXPIRED
        self.sub.save()

        # Cannot add location
        resp_loc = self.client.post(
            "/api/tenants/locations/",
            {"name": "New Loc", "type": "STORE"},
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp_loc.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("subscription is inactive", resp_loc.data.get("detail", str(resp_loc.data)))

        # Cannot create invoice
        resp_inv = self.client.post(
            "/api/invoices/",
            {"location": str(self.location.id), "invoice_date": str(timezone.now().date()), "items": []},
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp_inv.status_code, status.HTTP_403_FORBIDDEN)

    def test_analytics_cutoff_date_calculation(self):
        # Starter: 30 days
        self.sub.plan = self.starter_plan
        self.sub.save()
        cutoff_starter = SubscriptionGuard.get_analytics_cutoff_date(self.business.id)
        self.assertEqual(cutoff_starter, (timezone.now() - timedelta(days=30)).date())

        # Growth: 90 days
        self.sub.plan = self.growth_plan
        self.sub.save()
        cutoff_growth = SubscriptionGuard.get_analytics_cutoff_date(self.business.id)
        self.assertEqual(cutoff_growth, (timezone.now() - timedelta(days=90)).date())

        # Business: Unlimited / Lifetime (None)
        self.sub.plan = self.business_plan
        self.sub.save()
        cutoff_biz = SubscriptionGuard.get_analytics_cutoff_date(self.business.id)
        self.assertIsNone(cutoff_biz)

    def test_trial_plan_in_public_plans_api(self):
        trial_plan, _ = Plan.objects.get_or_create(
            code="trial",
            defaults={
                "name": "Trial Plan",
                "description": "14-Day Free Trial for exploring all features of Muniim ERP.",
                "price_amount": Decimal("0.00"),
                "billing_interval": BillingInterval.MONTHLY,
                "trial_days": 14,
                "sort_order": 0,
                "limits": {
                    "max_businesses": 2,
                    "max_branches": 2,
                    "max_staff": 2,
                    "max_invoices_per_month": 50,
                    "max_products": 200,
                    "analytics_retention_days": None,
                },
                "entitlements": {
                    "dashboard_summary": True,
                    "today_sales": True,
                    "recent_invoices": True,
                    "stock_report": True,
                    "monthly_sales": True,
                    "top_selling_products": True,
                },
            },
        )
        pricing_14d, _ = PlanDurationPricing.objects.get_or_create(
            plan=trial_plan,
            duration_type=DurationType.FOURTEEN_DAYS,
            defaults={
                "duration_months": 0,
                "upfront_price": Decimal("0.00"),
                "badge_text": "Free 14 Days",
                "sort_order": 0,
            },
        )

        resp = self.client.get("/api/billing/plans/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        plans = resp.data["data"]
        self.assertTrue(len(plans) >= 1)

        trial_data = next((p for p in plans if p["code"] == "trial"), None)
        self.assertIsNotNone(trial_data)
        self.assertEqual(trial_data["name"], "Trial Plan")
        self.assertEqual(float(trial_data["price_amount"]), 0.0)
        self.assertEqual(trial_data["limits"]["max_businesses"], 2)
        self.assertEqual(trial_data["limits"]["max_branches"], 2)
        self.assertEqual(trial_data["limits"]["max_invoices_per_month"], 50)
        self.assertEqual(trial_data["limits"]["max_products"], 200)
        self.assertIsNone(trial_data["limits"]["analytics_retention_days"])
        self.assertTrue(trial_data["entitlements"]["top_selling_products"])

        # Check Option B duration pricing
        self.assertEqual(len(trial_data["duration_pricings"]), 1)
        dp = trial_data["duration_pricings"][0]
        self.assertEqual(dp["duration_type"], "14_DAYS")
        self.assertEqual(float(dp["upfront_price"]), 0.0)
        self.assertEqual(dp["badge_text"], "Free 14 Days")

    def test_trial_plan_checkout_and_coupons_blocked(self):
        trial_plan = Plan.objects.filter(code="trial").first()
        if not trial_plan:
            trial_plan = Plan.objects.create(
                code="trial",
                name="Trial Plan",
                price_amount=Decimal("0.00"),
                status="ACTIVE",
            )
        pricing_trial, _ = PlanDurationPricing.objects.get_or_create(
            plan=trial_plan,
            duration_type=DurationType.FOURTEEN_DAYS,
            defaults={
                "duration_months": 0,
                "upfront_price": Decimal("0.00"),
            },
        )

        # Checkout order creation should fail
        resp_order = self.client.post(
            "/api/billing/create-order/",
            {"pricing_id": str(pricing_trial.id)},
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp_order.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("cannot be purchased", resp_order.data["message"])

        # Coupon validation should fail
        resp_coupon = self.client.post(
            "/api/billing/validate-coupon/",
            {"pricing_id": str(pricing_trial.id), "coupon_code": "SAVE10"},
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp_coupon.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("cannot be applied to the Free Trial", resp_coupon.data["message"])

    def test_second_business_shares_owner_trial_window(self):
        # 1. First business has a trial ending in 10 days
        trial_ends = timezone.now() + timedelta(days=10)
        self.sub.status = SubscriptionStatus.TRIAL
        self.sub.trial_ends_at = trial_ends
        self.sub.save()

        # 2. Owner creates second business
        biz2 = Business.objects.create(
            name="Second Store",
            owner=self.user,
            industry_type=IndustryType.PHARMACY,
        )
        sub2 = SubscriptionGuard.get_or_create_default_subscription(biz2)

        # 3. Assert sub2 shares the exact same trial_ends_at as sub1, NOT a fresh 14 days
        self.assertEqual(sub2.status, SubscriptionStatus.TRIAL)
        self.assertEqual(sub2.trial_ends_at, trial_ends)

    def test_second_business_created_after_trial_expiry_is_expired(self):
        # 1. First business has an expired trial
        expired_date = timezone.now() - timedelta(days=2)
        self.sub.status = SubscriptionStatus.EXPIRED
        self.sub.trial_ends_at = expired_date
        self.sub.save()

        # 2. Owner creates second business
        biz2 = Business.objects.create(
            name="After Expiry Store",
            owner=self.user,
            industry_type=IndustryType.PHARMACY,
        )
        sub2 = SubscriptionGuard.get_or_create_default_subscription(biz2)

        # 3. Assert sub2 is immediately EXPIRED
        self.assertEqual(sub2.status, SubscriptionStatus.EXPIRED)
        self.assertEqual(sub2.trial_ends_at, expired_date)

    def test_second_business_inherits_owner_active_paid_plan(self):
        # 1. Owner has Growth plan (allows 3 businesses) on first business
        active_until = timezone.now() + timedelta(days=365)
        self.sub.plan = self.growth_plan
        self.sub.status = SubscriptionStatus.ACTIVE
        self.sub.current_period_start = timezone.now()
        self.sub.current_period_end = active_until
        self.sub.save()

        # 2. Owner creates second business
        biz2 = Business.objects.create(
            name="Growth Branch 2 Store",
            owner=self.user,
            industry_type=IndustryType.PHARMACY,
        )
        sub2 = SubscriptionGuard.get_or_create_default_subscription(biz2)

        # 3. Assert sub2 automatically gets Growth plan and ACTIVE status
        self.assertEqual(sub2.status, SubscriptionStatus.ACTIVE)
        self.assertEqual(sub2.plan, self.growth_plan)
        self.assertEqual(sub2.current_period_end, active_until)


class ProratedPlanUpgradeTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="upgrade.owner@medicos.com",
            name="Upgrade Owner",
            password="SecurePassword123!",
            role="staff",
        )
        self.business = Business.objects.create(
            owner=self.user,
            name="Apex Pharmacy",
            industry_type=IndustryType.PHARMACY,
        )
        self.member = BusinessMember.objects.create(
            business=self.business,
            user=self.user,
            role=MemberRole.OWNER,
            is_active=True,
        )
        self.client.force_authenticate(user=self.user)

        self.starter_plan = Plan.objects.create(
            code="starter",
            name="Starter Plan",
            price_amount=Decimal("400.00"),
            billing_interval=BillingInterval.MONTHLY,
            status="ACTIVE",
            sort_order=1,
            limits={"max_businesses": 1, "max_branches": 1, "max_staff": 1},
        )
        self.starter_pricing = PlanDurationPricing.objects.create(
            plan=self.starter_plan,
            duration_type=DurationType.ONE_MONTH,
            duration_months=1,
            upfront_price=Decimal("400.00"),
            is_active=True,
        )

        self.growth_plan = Plan.objects.create(
            code="growth",
            name="Growth Plan",
            price_amount=Decimal("1000.00"),
            billing_interval=BillingInterval.MONTHLY,
            status="ACTIVE",
            sort_order=2,
            limits={"max_businesses": 3, "max_branches": 3, "max_staff": 3},
        )
        self.growth_pricing = PlanDurationPricing.objects.create(
            plan=self.growth_plan,
            duration_type=DurationType.ONE_MONTH,
            duration_months=1,
            upfront_price=Decimal("1000.00"),
            is_active=True,
        )

    def test_proration_calculation_mid_cycle_upgrade(self):
        # Setup: Business purchased Starter for 30 days (₹400), 15 days elapsed, 15 days remaining
        now = timezone.now()
        start_date = now - timedelta(days=15)
        end_date = now + timedelta(days=15)

        sub = Subscription.objects.create(
            business=self.business,
            plan=self.starter_plan,
            status=SubscriptionStatus.ACTIVE,
            current_period_start=start_date,
            current_period_end=end_date,
        )

        PaymentTransaction.objects.create(
            business=self.business,
            subscription=sub,
            pricing=self.starter_pricing,
            razorpay_order_id="order_starter_1",
            subtotal_amount=Decimal("400.00"),
            final_amount=Decimal("400.00"),
            status=PaymentStatus.SUCCESS,
        )

        # Calculate checkout price for Growth Plan (₹1000)
        subtotal, discount, prorated_credit, final_amount, coupon, proration_info = (
            BillingService.calculate_checkout_price(self.growth_pricing, business=self.business)
        )

        # 15 days out of 30 days remaining = 50% of ₹400 = ₹200.00 credit
        self.assertEqual(subtotal, Decimal("1000.00"))
        self.assertEqual(discount, Decimal("0.00"))
        self.assertEqual(prorated_credit, Decimal("200.00"))
        self.assertEqual(final_amount, Decimal("800.00"))
        self.assertEqual(proration_info["previous_plan_code"], "starter")
        self.assertEqual(proration_info["remaining_days"], 15)

    @patch("subscriptions.services.RazorpayService.create_order")
    @patch("subscriptions.views.config")
    def test_create_order_applies_prorated_credit(self, mock_config, mock_create_order):
        mock_config.side_effect = lambda k, default="": "rzp_test_public_key" if k == "KEY_ID" else "rzp_test_secret"
        mock_create_order.return_value = {
            "id": "order_upgrade_rzp",
            "amount": 80000,
            "currency": "INR",
            "status": "created",
        }

        now = timezone.now()
        sub = Subscription.objects.create(
            business=self.business,
            plan=self.starter_plan,
            status=SubscriptionStatus.ACTIVE,
            current_period_start=now - timedelta(days=15),
            current_period_end=now + timedelta(days=15),
        )
        PaymentTransaction.objects.create(
            business=self.business,
            subscription=sub,
            pricing=self.starter_pricing,
            razorpay_order_id="order_starter_prev",
            subtotal_amount=Decimal("400.00"),
            final_amount=Decimal("400.00"),
            status=PaymentStatus.SUCCESS,
        )

        resp = self.client.post(
            "/api/billing/create-order/",
            {"pricing_id": str(self.growth_pricing.id)},
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(str(resp.data["data"]["amount"])), Decimal("800.00"))
        self.assertEqual(Decimal(str(resp.data["data"]["prorated_credit"])), Decimal("200.00"))

        tx = PaymentTransaction.objects.filter(razorpay_order_id="order_upgrade_rzp").first()
        self.assertIsNotNone(tx)
        self.assertEqual(tx.prorated_credit, Decimal("200.00"))
        self.assertEqual(tx.final_amount, Decimal("800.00"))

    @patch("subscriptions.services.RazorpayService.verify_signature")
    def test_upgrade_payment_verification_starts_fresh_cycle_without_stacking_old_days(self, mock_verify):
        mock_verify.return_value = True

        now = timezone.now()
        sub = Subscription.objects.create(
            business=self.business,
            plan=self.starter_plan,
            status=SubscriptionStatus.ACTIVE,
            current_period_start=now - timedelta(days=15),
            current_period_end=now + timedelta(days=15),
        )

        tx = PaymentTransaction.objects.create(
            business=self.business,
            pricing=self.growth_pricing,
            razorpay_order_id="order_growth_verify",
            subtotal_amount=Decimal("1000.00"),
            prorated_credit=Decimal("200.00"),
            final_amount=Decimal("800.00"),
            status=PaymentStatus.INITIATED,
        )

        resp = self.client.post(
            "/api/billing/verify-payment/",
            {
                "razorpay_order_id": "order_growth_verify",
                "razorpay_payment_id": "pay_growth_success",
                "razorpay_signature": "mock_sig",
            },
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        sub.refresh_from_db()
        self.assertEqual(sub.plan, self.growth_plan)
        self.assertEqual(sub.status, SubscriptionStatus.ACTIVE)
        # Verify that new end date is fresh 30 days from now, NOT stacked onto old end date
        days_from_now = (sub.current_period_end - timezone.now()).days
        self.assertIn(days_from_now, [29, 30])

    def test_same_plan_renewal_does_not_deduct_proration_and_extends_validity(self):
        now = timezone.now()
        sub = Subscription.objects.create(
            business=self.business,
            plan=self.starter_plan,
            status=SubscriptionStatus.ACTIVE,
            current_period_start=now - timedelta(days=15),
            current_period_end=now + timedelta(days=15),
        )

        # Renewing Starter Plan:
        subtotal, discount, prorated_credit, final_amount, coupon, _ = (
            BillingService.calculate_checkout_price(self.starter_pricing, business=self.business)
        )
        self.assertEqual(prorated_credit, Decimal("0.00"))
        self.assertEqual(final_amount, Decimal("400.00"))

        # When activated/extended, end date extends by 30 days
        old_end = sub.current_period_end
        BillingService.activate_or_extend_subscription(self.business, self.starter_pricing)
        sub.refresh_from_db()
        self.assertEqual((sub.current_period_end - old_end).days, 30)

    def test_upgrade_from_trial_gives_zero_credit(self):
        Subscription.objects.create(
            business=self.business,
            plan=self.starter_plan,
            status=SubscriptionStatus.TRIAL,
            trial_starts_at=timezone.now(),
            trial_ends_at=timezone.now() + timedelta(days=10),
        )

        subtotal, discount, prorated_credit, final_amount, _, _ = (
            BillingService.calculate_checkout_price(self.growth_pricing, business=self.business)
        )
        self.assertEqual(prorated_credit, Decimal("0.00"))
        self.assertEqual(final_amount, Decimal("1000.00"))

    def test_full_credit_covers_upgrade_price_activates_immediately(self):
        now = timezone.now()
        sub = Subscription.objects.create(
            business=self.business,
            plan=self.starter_plan,
            status=SubscriptionStatus.ACTIVE,
            current_period_start=now - timedelta(days=5),
            current_period_end=now + timedelta(days=355),
        )
        PaymentTransaction.objects.create(
            business=self.business,
            subscription=sub,
            pricing=self.starter_pricing,
            razorpay_order_id="order_starter_high",
            subtotal_amount=Decimal("5000.00"),
            final_amount=Decimal("5000.00"),
            status=PaymentStatus.SUCCESS,
        )

        resp = self.client.post(
            "/api/billing/create-order/",
            {"pricing_id": str(self.growth_pricing.id)},
            HTTP_X_BUSINESS_ID=str(self.business.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp.data["data"]["is_free"])
        self.assertEqual(resp.data["data"]["plan_name"], "Growth Plan")

        sub.refresh_from_db()
        self.assertEqual(sub.plan, self.growth_plan)
        self.assertEqual(sub.status, SubscriptionStatus.ACTIVE)





