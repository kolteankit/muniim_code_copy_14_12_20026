from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import Category, Product, Unit
from partners.models import Supplier
from purchases.models import Purchase, PurchaseItem


class PurchaseStockTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="purchase@test.com",
            name="Purchase Tester",
            password="test1234"
        )

        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.category = Category.objects.create(
            name="Electronics"
        )

        self.unit = Unit.objects.create(
            name="Piece",
            symbol="PCS"
        )

        self.product = Product.objects.create(
            name="Laptop",
            sku="LAP-001",
            category=self.category,
            unit=self.unit,
            purchase_price=Decimal("500.00"),
            selling_price=Decimal("700.00")
        )

        self.supplier = Supplier.objects.create(
            name="Test Supplier",
            email="supplier@test.com",
            phone="9876543210",
            address="Test Address"
        )

        self.purchase = Purchase.objects.create(
            purchase_number="PUR-001",
            supplier=self.supplier,
            purchase_date="2026-08-10"
        )

    def test_create_purchase_item_increases_stock(self):
        PurchaseItem.objects.create(
            purchase=self.purchase,
            product=self.product,
            quantity=10,
            unit_price=Decimal("500.00"),
            subtotal=Decimal("5000.00")
        )

        # Direct model creation does NOT update stock.
        # Service must be tested for business logic.
        from purchases.services import PurchaseItemService

        # Remove the manually-created item and reset stock.
        item = PurchaseItem.objects.get(
            purchase=self.purchase
        )
        item.delete()

        self.product.refresh_from_db()
        self.product.current_stock = 0
        self.product.save(update_fields=["current_stock"])

        PurchaseItemService.create_purchase_item({
            "purchase": self.purchase,
            "product": self.product,
            "quantity": 10,
            "unit_price": Decimal("500.00")
        })

        self.product.refresh_from_db()

        self.assertEqual(
            self.product.current_stock,
            10
        )

    def test_update_purchase_item_quantity_updates_stock(self):
        from purchases.services import PurchaseItemService

        item = PurchaseItemService.create_purchase_item({
            "purchase": self.purchase,
            "product": self.product,
            "quantity": 10,
            "unit_price": Decimal("500.00")
        })

        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 10)

        PurchaseItemService.update_purchase_item(
            item,
            {
                "quantity": 15,
                "unit_price": Decimal("500.00"),
                "product": self.product
            }
        )

        self.product.refresh_from_db()

        self.assertEqual(
            self.product.current_stock,
            15
        )

    def test_delete_purchase_item_decreases_stock(self):
        from purchases.services import PurchaseItemService

        item = PurchaseItemService.create_purchase_item({
            "purchase": self.purchase,
            "product": self.product,
            "quantity": 10,
            "unit_price": Decimal("500.00")
        })

        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 10)

        PurchaseItemService.delete_purchase_item(item)

        self.product.refresh_from_db()

        self.assertEqual(
            self.product.current_stock,
            0
        )

    def test_delete_purchase_reverses_stock(self):
        from purchases.services import PurchaseItemService, PurchaseService

        PurchaseItemService.create_purchase_item({
            "purchase": self.purchase,
            "product": self.product,
            "quantity": 10,
            "unit_price": Decimal("500.00")
        })

        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 10)

        PurchaseService.delete_purchase(
            self.purchase
        )

        self.product.refresh_from_db()
        self.purchase.refresh_from_db()

        self.assertEqual(
            self.product.current_stock,
            0
        )

        self.assertFalse(
            self.purchase.is_active
        )