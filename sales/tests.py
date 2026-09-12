from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from accounts.models import User
from tenants.models import Business, BusinessMember, Location, MemberRole, IndustryType
from catalog.models import Category, Unit, Product
from partners.models import Customer
from sales.models import Invoice, InvoiceItem
from sales.services import InvoiceService, InvoiceItemService
from inventory.models import StockBalance, StockMovementType
from inventory.services import record_stock_movement


class SalesMultiTenantTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="sale@test.com", name="Salesman", password="password123")
        self.biz = Business.objects.create(name="Sales Biz", owner=self.user, industry_type=IndustryType.GENERAL_RETAIL)
        BusinessMember.objects.create(business=self.biz, user=self.user, role=MemberRole.OWNER)
        self.location = Location.objects.create(business=self.biz, name="Main Store", is_default=True)

        self.category = Category.objects.create(business=self.biz, name="Electronics")
        self.unit = Unit.objects.create(business=self.biz, name="Piece", short_name="PCS")
        self.product = Product.objects.create(
            business=self.biz,
            name="Laptop",
            sku="LAP-001",
            category=self.category,
            unit=self.unit,
            purchase_price=Decimal("500.00"),
            selling_price=Decimal("700.00"),
        )
        self.customer = Customer.objects.create(
            business=self.biz,
            name="Alpha Customer",
            email="cust@test.com",
            phone="1234567890",
            address="Street 1",
            city="City",
            state="State",
            pincode="123456",
        )

        # Seed initial stock
        record_stock_movement(
            business_id=self.biz.id,
            location_id=self.location.id,
            product_id=self.product.id,
            quantity=50,
            movement_type=StockMovementType.PURCHASE_IN,
            user=self.user,
        )

        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_create_invoice_and_item_decreases_stock(self):
        # Create invoice
        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-11",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)
        inv_id = res_inv.data["id"]

        # Add invoice item
        res_item = self.client.post(
            "/api/invoice-items/",
            {
                "invoice": inv_id,
                "product": str(self.product.id),
                "quantity": 10,
                "unit_price": "700.00",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_item.status_code, status.HTTP_201_CREATED)

        balance = StockBalance.objects.get(
            business=self.biz,
            location=self.location,
            product=self.product,
        )
        self.assertEqual(balance.quantity, 40)

    def test_insufficient_stock_rejection(self):
        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-11",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        inv_id = res_inv.data["id"]

        res_item = self.client.post(
            "/api/invoice-items/",
            {
                "invoice": inv_id,
                "product": str(self.product.id),
                "quantity": 999,
                "unit_price": "700.00",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_item.status_code, status.HTTP_400_BAD_REQUEST)
        balance = StockBalance.objects.get(business=self.biz, location=self.location, product=self.product)
        self.assertEqual(balance.quantity, 50)
