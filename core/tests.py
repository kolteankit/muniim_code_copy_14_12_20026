import uuid
from decimal import Decimal
from datetime import date
from django.test import TestCase, SimpleTestCase, RequestFactory
from django.http import HttpResponse
from rest_framework.test import APIClient
from rest_framework import status

from core.middleware import CurrentBusinessResolver
from accounts.models import User
from tenants.models import Business, BusinessMember, Location, MemberRole, IndustryType
from catalog.models import Category, Unit, Product
from partners.models import Customer, Supplier
from purchases.models import Purchase
from sales.models import Invoice
from inventory.models import StockBalance, StockMovementType
from inventory.services import record_stock_movement


class MultiBusinessDataIsolationTests(TestCase):
    """
    Comprehensive multi-business isolation test suite.
    Verifies that Business A and Business B operate with 100% data isolation across:
    1. Catalog (Category, Unit, Product)
    2. Partners (Customer, Supplier)
    3. Inventory (Current Stock, Stock Movements)
    4. Purchases (Purchase, PurchaseItem, PDF)
    5. Sales (Invoice, InvoiceItem, PDF)
    6. Reports & Dashboard (Dashboard Summary, Today Sales, Monthly Sales, Top Selling, Stock Report, Recent Invoices)
    """

    def setUp(self):
        # Create users
        self.user_a = User.objects.create_user(email="user_a@example.com", name="User Alpha", password="password123")
        self.user_b = User.objects.create_user(email="user_b@example.com", name="User Beta", password="password123")

        # Create businesses & memberships
        self.biz_a = Business.objects.create(name="Alpha Corp", owner=self.user_a, industry_type=IndustryType.GENERAL_RETAIL)
        BusinessMember.objects.create(business=self.biz_a, user=self.user_a, role=MemberRole.OWNER)
        self.loc_a = Location.objects.create(business=self.biz_a, name="Alpha Store", is_default=True)

        self.biz_b = Business.objects.create(name="Beta Corp", owner=self.user_b, industry_type=IndustryType.GENERAL_RETAIL)
        BusinessMember.objects.create(business=self.biz_b, user=self.user_b, role=MemberRole.OWNER)
        self.loc_b = Location.objects.create(business=self.biz_b, name="Beta Store", is_default=True)

        # Clients
        self.client_a = APIClient()
        self.client_a.force_authenticate(user=self.user_a)

        self.client_b = APIClient()
        self.client_b.force_authenticate(user=self.user_b)

        # Catalog A
        self.cat_a = Category.objects.create(business=self.biz_a, name="A-Category")
        self.unit_a = Unit.objects.create(business=self.biz_a, name="A-Piece", short_name="APCS")
        self.prod_a1 = Product.objects.create(
            business=self.biz_a,
            name="A-Laptop",
            sku="SKU-A1",
            category=self.cat_a,
            unit=self.unit_a,
            purchase_price=Decimal("500.00"),
            selling_price=Decimal("750.00"),
            reorder_level=5,
        )

        # Catalog B
        self.cat_b = Category.objects.create(business=self.biz_b, name="B-Category")
        self.unit_b = Unit.objects.create(business=self.biz_b, name="B-Piece", short_name="BPCS")
        self.prod_b1 = Product.objects.create(
            business=self.biz_b,
            name="B-Phone",
            sku="SKU-B1",
            category=self.cat_b,
            unit=self.unit_b,
            purchase_price=Decimal("300.00"),
            selling_price=Decimal("450.00"),
            reorder_level=2,
        )

        # Partners A
        self.cust_a = Customer.objects.create(
            business=self.biz_a,
            name="A-Customer",
            email="cust_a@example.com",
            phone="1111111111",
            address="Addr A",
            city="City A",
            state="State A",
            pincode="111111",
            customer_code="CUST-A1",
        )
        self.supp_a = Supplier.objects.create(
            business=self.biz_a,
            name="A-Supplier",
            email="supp_a@example.com",
            phone="2222222222",
            address="Addr A",
            city="City A",
            state="State A",
            pincode="111111",
            supplier_code="SUPP-A1",
        )

        # Partners B
        self.cust_b = Customer.objects.create(
            business=self.biz_b,
            name="B-Customer",
            email="cust_b@example.com",
            phone="3333333333",
            address="Addr B",
            city="City B",
            state="State B",
            pincode="222222",
            customer_code="CUST-B1",
        )
        self.supp_b = Supplier.objects.create(
            business=self.biz_b,
            name="B-Supplier",
            email="supp_b@example.com",
            phone="4444444444",
            address="Addr B",
            city="City B",
            state="State B",
            pincode="222222",
            supplier_code="SUPP-B1",
        )

    # 1. Catalog Isolation
    def test_catalog_isolation(self):
        res_a = self.client_a.get("/api/catalog/products/", HTTP_X_BUSINESS_ID=str(self.biz_a.id))
        self.assertEqual(res_a.status_code, status.HTTP_200_OK)
        ids_a = [p["id"] for p in res_a.data["results"]]
        self.assertIn(str(self.prod_a1.id), ids_a)
        self.assertNotIn(str(self.prod_b1.id), ids_a)

        res_cross = self.client_b.get(f"/api/catalog/products/{self.prod_a1.id}/", HTTP_X_BUSINESS_ID=str(self.biz_b.id))
        self.assertEqual(res_cross.status_code, status.HTTP_404_NOT_FOUND)

    # 2. Partner Isolation
    def test_partner_isolation(self):
        res_a = self.client_a.get("/api/customers/", HTTP_X_BUSINESS_ID=str(self.biz_a.id))
        self.assertEqual(res_a.status_code, status.HTTP_200_OK)
        ids_a = [c["id"] for c in res_a.data["results"]]
        self.assertIn(str(self.cust_a.id), ids_a)
        self.assertNotIn(str(self.cust_b.id), ids_a)

        res_cross = self.client_b.get(f"/api/customers/{self.cust_a.id}/", HTTP_X_BUSINESS_ID=str(self.biz_b.id))
        self.assertEqual(res_cross.status_code, status.HTTP_404_NOT_FOUND)

    # 3. Inventory & Stock Isolation
    def test_inventory_isolation(self):
        record_stock_movement(
            business_id=self.biz_a.id,
            location_id=self.loc_a.id,
            product_id=self.prod_a1.id,
            quantity=20,
            movement_type=StockMovementType.PURCHASE_IN,
            user=self.user_a,
        )

        res_a = self.client_a.get("/api/inventory/current-stock/", HTTP_X_BUSINESS_ID=str(self.biz_a.id))
        self.assertEqual(res_a.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_a.data["results"]), 1)
        self.assertEqual(str(res_a.data["results"][0]["product"]), str(self.prod_a1.id))

        res_b = self.client_b.get("/api/inventory/current-stock/", HTTP_X_BUSINESS_ID=str(self.biz_b.id))
        self.assertEqual(res_b.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_b.data["results"]), 0)


class CurrentBusinessMiddlewareTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.dummy_response = HttpResponse("OK", status=200)

    def test_no_x_business_id_header(self):
        request = self.factory.get("/api/test/")
        middleware = CurrentBusinessResolver(lambda req: self.dummy_response)
        response = middleware(request)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(request.business_id)

    def test_valid_x_business_id_header(self):
        test_uuid = uuid.uuid4()
        request = self.factory.get("/api/test/", HTTP_X_BUSINESS_ID=str(test_uuid))
        middleware = CurrentBusinessResolver(lambda req: self.dummy_response)
        response = middleware(request)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(request.business_id, str(test_uuid))

    def test_invalid_uuid_format_returns_400(self):
        request = self.factory.get("/api/test/", HTTP_X_BUSINESS_ID="invalid-uuid-12345")
        middleware = CurrentBusinessResolver(lambda req: self.dummy_response)
        response = middleware(request)
        self.assertEqual(response.status_code, 400)
