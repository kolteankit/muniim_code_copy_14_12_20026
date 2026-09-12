from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from accounts.models import User
from tenants.models import Business, BusinessMember, Location, MemberRole, IndustryType
from catalog.models import Category, Unit, Product
from partners.models import Supplier
from purchases.models import Purchase, PurchaseItem
from purchases.services import PurchaseService, PurchaseItemService
from inventory.models import StockBalance


class PurchaseMultiTenantTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="pur@test.com", name="Purchaser", password="password123")
        self.biz = Business.objects.create(name="Pur Biz", owner=self.user, industry_type=IndustryType.GENERAL_RETAIL)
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
        self.supplier = Supplier.objects.create(
            business=self.biz,
            name="Alpha Supplies",
            email="alpha@supplies.com",
            phone="1234567890",
            address="Street 1",
            city="City",
            state="State",
            pincode="123456",
        )

        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_create_purchase_and_item_increases_stock(self):
        # Create purchase
        res_po = self.client.post(
            "/api/purchases/",
            {
                "location": str(self.location.id),
                "supplier": str(self.supplier.id),
                "purchase_date": "2026-09-11",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_po.status_code, status.HTTP_201_CREATED)
        po_id = res_po.data["id"]

        # Add purchase item
        res_item = self.client.post(
            "/api/purchase-items/",
            {
                "purchase": po_id,
                "product": str(self.product.id),
                "quantity": 10,
                "unit_price": "500.00",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_item.status_code, status.HTTP_201_CREATED)

        # Check stock balance updated
        balance = StockBalance.objects.get(
            business=self.biz,
            location=self.location,
            product=self.product,
        )
        self.assertEqual(balance.quantity, 10)

    def test_delete_purchase_reverses_stock(self):
        po = PurchaseService.create_purchase(
            {
                "location": self.location,
                "supplier": self.supplier,
                "purchase_date": "2026-09-11",
            },
            business_id=self.biz.id,
            user=self.user,
        )

        PurchaseItemService.create_purchase_item(
            {
                "purchase": po,
                "product": self.product,
                "quantity": 15,
                "unit_price": Decimal("500.00"),
            },
            business_id=self.biz.id,
            user=self.user,
        )

        balance = StockBalance.objects.get(business=self.biz, location=self.location, product=self.product)
        self.assertEqual(balance.quantity, 15)

        # Delete purchase
        PurchaseService.delete_purchase(po, user=self.user)

        balance.refresh_from_db()
        self.assertEqual(balance.quantity, 0)