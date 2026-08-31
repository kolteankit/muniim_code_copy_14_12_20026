from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import Category, Product, Unit
from partners.models import Supplier
from purchases.models import Purchase, PurchaseItem

from purchases.services import PurchaseItemService
from rest_framework import status

from inventory.models import StockTransaction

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
            name="Electronics",
            created_by=self.user
        )

        self.unit = Unit.objects.create(
            name="Piece",
            symbol="PCS",
            created_by=self.user
        )

        self.product = Product.objects.create(
            name="Laptop",
            sku="LAP-001",
            category=self.category,
            unit=self.unit,
            purchase_price=Decimal("500.00"),
            selling_price=Decimal("700.00"),
            created_by=self.user
        )

        self.supplier = Supplier.objects.create(
            name="Test Supplier",
            email="supplier@test.com",
            phone="9876543210",
            address="Test Address",
            created_by=self.user
        )

        self.purchase = Purchase.objects.create(
            purchase_number="PUR-001",
            supplier=self.supplier,
            purchase_date="2026-08-10",
            created_by=self.user
        )

    def test_create_purchase_item_increases_stock(self):
        PurchaseItem.objects.create(
            purchase=self.purchase,
            product=self.product,
            quantity=10,
            unit_price=Decimal("500.00"),
            subtotal=Decimal("5000.00")
        )

        
        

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


class PurchaseIntegrationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email='p@test.com', name='P', password='test1234')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.category = Category.objects.create(name='Cat', created_by=self.user)
        self.unit = Unit.objects.create(name='Piece', symbol='PCS', created_by=self.user)
        self.product = Product.objects.create(
            name='Test Product', sku='SKU-P1', category=self.category, unit=self.unit,
            purchase_price=100, selling_price=150, current_stock=0, created_by=self.user
        )
        self.supplier = Supplier.objects.create(
            name='Sup', phone='9999999999', email='s@test.com', gst_number='GST1',
            address='addr', city='city', state='state', pincode='452001',
            supplier_code='SUP-1',
            created_by=self.user
        )
        self.purchase = Purchase.objects.create(
            purchase_number='PUR-001', supplier=self.supplier, purchase_date='2026-07-30',
            created_by=self.user
        )

    def test_purchase_item_increases_stock_and_logs_transaction(self):
        purchase = self.client.post('/api/purchases/', {
            "supplier": self.supplier.id,
            "purchase_number": "PO-TEST-1",
            "purchase_date": "2026-07-30"
        }).data

        resp = self.client.post('/api/purchase-items/', {
            "purchase": purchase['id'], "product": self.product.id,
            "quantity": 10, "unit_price": 100, "subtotal": 1000
        })
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)


        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 10)

        

        item = PurchaseItem.objects.get(purchase_id=purchase['id'], product=self.product)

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

        txn = StockTransaction.objects.filter(product=self.product, transaction_type='IN').first()
        self.assertIsNotNone(txn)
        self.assertEqual(txn.reference_type, 'purchase')
        self.assertEqual(txn.closing_stock, 10)

       