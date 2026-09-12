from decimal import Decimal
from django.test import TestCase
from django.core.exceptions import ValidationError
from rest_framework.test import APIClient
from rest_framework import status

from accounts.models import User
from tenants.models import Business, BusinessMember, Location, MemberRole, IndustryType
from catalog.models import Category, Unit, Product
from inventory.models import StockBalance, StockMovement, StockMovementType
from inventory.services import record_stock_movement


class InventoryMultiTenantTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="inv@test.com", name="Inv Tester", password="password123")
        self.biz = Business.objects.create(name="Inv Biz", owner=self.user, industry_type=IndustryType.GENERAL_RETAIL)
        BusinessMember.objects.create(business=self.biz, user=self.user, role=MemberRole.OWNER)
        self.location = Location.objects.create(business=self.biz, name="Main Store", is_default=True)

        self.category = Category.objects.create(business=self.biz, name="Gadgets")
        self.unit = Unit.objects.create(business=self.biz, name="Piece", short_name="PCS")
        self.product = Product.objects.create(
            business=self.biz,
            name="Smart Watch",
            sku="SW-001",
            category=self.category,
            unit=self.unit,
            purchase_price=Decimal("100.00"),
            selling_price=Decimal("150.00"),
            reorder_level=5,
        )

        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_stock_movement_in_updates_balance_and_creates_ledger(self):
        balance, movement = record_stock_movement(
            business_id=self.biz.id,
            location_id=self.location.id,
            product_id=self.product.id,
            quantity=50,
            movement_type=StockMovementType.PURCHASE_IN,
            source_type="PURCHASE",
            source_id=self.product.id,
            user=self.user,
        )
        self.assertEqual(movement.quantity, 50)
        self.assertEqual(movement.movement_type, StockMovementType.PURCHASE_IN)

        balance = StockBalance.objects.get(
            business=self.biz,
            location=self.location,
            product=self.product,
        )
        self.assertEqual(balance.quantity, 50)

    def test_stock_movement_out_decreases_balance(self):
        # First stock in
        record_stock_movement(
            business_id=self.biz.id,
            location_id=self.location.id,
            product_id=self.product.id,
            quantity=50,
            movement_type=StockMovementType.PURCHASE_IN,
            user=self.user,
        )

        # Then stock out
        record_stock_movement(
            business_id=self.biz.id,
            location_id=self.location.id,
            product_id=self.product.id,
            quantity=20,
            movement_type=StockMovementType.SALE_OUT,
            user=self.user,
        )

        balance = StockBalance.objects.get(
            business=self.biz,
            location=self.location,
            product=self.product,
        )
        self.assertEqual(balance.quantity, 30)

    def test_stock_out_more_than_available_raises_validation_error(self):
        record_stock_movement(
            business_id=self.biz.id,
            location_id=self.location.id,
            product_id=self.product.id,
            quantity=10,
            movement_type=StockMovementType.PURCHASE_IN,
            user=self.user,
        )

        with self.assertRaises(ValidationError):
            record_stock_movement(
                business_id=self.biz.id,
                location_id=self.location.id,
                product_id=self.product.id,
                quantity=100,
                movement_type=StockMovementType.SALE_OUT,
                user=self.user,
            )

    def test_current_stock_api_endpoint(self):
        record_stock_movement(
            business_id=self.biz.id,
            location_id=self.location.id,
            product_id=self.product.id,
            quantity=25,
            movement_type=StockMovementType.ADJUSTMENT_IN,
            user=self.user,
        )

        resp = self.client.get(
            "/api/inventory/current-stock/",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data["results"]), 1)
        self.assertEqual(resp.data["results"][0]["quantity"], 25)