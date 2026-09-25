from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from accounts.models import User
from tenants.models import Business, BusinessMember, Location, MemberRole, IndustryType
from catalog.models import Category, Unit, Product
from partners.models import Supplier
from purchases.models import Purchase, PurchaseItem, PurchaseStatus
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
        po.refresh_from_db()
        self.assertFalse(po.is_active)
        self.assertEqual(po.status, PurchaseStatus.CANCELLED)

    def test_delete_purchase_api_reverses_stock_and_marks_cancelled(self):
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

        res_item = self.client.post(
            "/api/purchase-items/",
            {
                "purchase": po_id,
                "product": str(self.product.id),
                "quantity": 20,
                "unit_price": "500.00",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_item.status_code, status.HTTP_201_CREATED)

        balance = StockBalance.objects.get(business=self.biz, location=self.location, product=self.product)
        self.assertEqual(balance.quantity, 20)

        # Delete purchase via DELETE /api/purchases/<id>/
        del_resp = self.client.delete(
            f"/api/purchases/{po_id}/",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)

        balance.refresh_from_db()
        self.assertEqual(balance.quantity, 0)

        po = Purchase.objects.get(id=po_id)
        self.assertFalse(po.is_active)
        self.assertEqual(po.status, PurchaseStatus.CANCELLED)

        # Detail on deleted purchase returns 404
        get_resp = self.client.get(
            f"/api/purchases/{po_id}/",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(get_resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_delete_purchase_insufficient_stock_returns_400(self):
        res_po = self.client.post(
            "/api/purchases/",
            {
                "location": str(self.location.id),
                "supplier": str(self.supplier.id),
                "purchase_date": "2026-09-11",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        po_id = res_po.data["id"]

        self.client.post(
            "/api/purchase-items/",
            {
                "purchase": po_id,
                "product": str(self.product.id),
                "quantity": 10,
                "unit_price": "500.00",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )

        # Simulate stock consumed (e.g. sold 8 units)
        from inventory.services import record_stock_movement
        from inventory.models import StockMovementType
        record_stock_movement(
            business_id=self.biz.id,
            location_id=self.location.id,
            product_id=self.product.id,
            quantity=8,
            movement_type=StockMovementType.SALE_OUT,
            user=self.user,
        )

        # Try to delete purchase requiring reversal of 10 units (only 2 left)
        del_resp = self.client.delete(
            f"/api/purchases/{po_id}/",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(del_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", del_resp.data)

    def test_delete_purchase_with_soft_deleted_product_succeeds_gracefully(self):
        prod = Product.objects.create(
            business=self.biz,
            name="Temp Product",
            sku="TMP-001",
            category=self.category,
            unit=self.unit,
            purchase_price=Decimal("100.00"),
            selling_price=Decimal("150.00"),
        )
        res_po = self.client.post(
            "/api/purchases/",
            {
                "location": str(self.location.id),
                "supplier": str(self.supplier.id),
                "purchase_date": "2026-09-11",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        po_id = res_po.data["id"]

        self.client.post(
            "/api/purchase-items/",
            {
                "purchase": po_id,
                "product": str(prod.id),
                "quantity": 5,
                "unit_price": "100.00",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )

        # Soft delete the product
        prod.soft_delete(user=self.user)
        self.assertFalse(prod.is_active)

        # Deleting purchase should succeed gracefully (not throw 500)
        del_resp = self.client.delete(
            f"/api/purchases/{po_id}/",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)

        po = Purchase.objects.get(id=po_id)
        self.assertFalse(po.is_active)
        self.assertEqual(po.status, PurchaseStatus.CANCELLED)

    def test_delete_purchase_item_excludes_from_purchase_detail(self):
        res_po = self.client.post(
            "/api/purchases/",
            {
                "location": str(self.location.id),
                "supplier": str(self.supplier.id),
                "purchase_date": "2026-09-11",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        po_id = res_po.data["id"]

        res_item1 = self.client.post(
            "/api/purchase-items/",
            {
                "purchase": po_id,
                "product": str(self.product.id),
                "quantity": 5,
                "unit_price": "500.00",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        item1_id = res_item1.data["id"]

        # Detail has 1 item
        detail_resp = self.client.get(
            f"/api/purchases/{po_id}/",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(len(detail_resp.data["items"]), 1)

        # Delete the item
        del_item_resp = self.client.delete(
            f"/api/purchase-items/{item1_id}/",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(del_item_resp.status_code, status.HTTP_204_NO_CONTENT)

        # Detail should now have 0 items
        detail_resp2 = self.client.get(
            f"/api/purchases/{po_id}/",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(len(detail_resp2.data["items"]), 0)
        self.assertEqual(Decimal(str(detail_resp2.data["total_amount"])), Decimal("0.00"))

    def test_cannot_add_item_to_cancelled_or_deleted_purchase(self):
        po = PurchaseService.create_purchase(
            {
                "location": self.location,
                "supplier": self.supplier,
                "purchase_date": "2026-09-11",
            },
            business_id=self.biz.id,
            user=self.user,
        )
        PurchaseService.delete_purchase(po, user=self.user)

        # Attempt to add item to deleted purchase
        res = self.client.post(
            "/api/purchase-items/",
            {
                "purchase": str(po.id),
                "product": str(self.product.id),
                "quantity": 5,
                "unit_price": "500.00",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)