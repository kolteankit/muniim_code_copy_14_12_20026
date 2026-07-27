from django.test import TestCase
from django.core.exceptions import ValidationError
from accounts.models import User
from catalog.models import Category, Unit, Product
from inventory.services import record_stock_movement
from inventory.models import StockTransaction


class StockMovementTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email='test@x.com', name='Test', password='pass1234')
        self.category = Category.objects.create(name='Test Cat', created_by=self.user)
        self.unit = Unit.objects.create(name='Piece', symbol='PCS', created_by=self.user)
        self.product = Product.objects.create(
            name='Test Product', sku='SKU-001', category=self.category, unit=self.unit,
            purchase_price=100, selling_price=150, current_stock=0, created_by=self.user
        )

    def test_stock_in_increases_current_stock(self):
        record_stock_movement(self.product.id, 50, 'IN', 'adjustment', 0, self.user)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 50)

    def test_stock_out_decreases_current_stock(self):
        record_stock_movement(self.product.id, 50, 'IN', 'adjustment', 0, self.user)
        record_stock_movement(self.product.id, 20, 'OUT', 'adjustment', 0, self.user)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 30)

    def test_stock_out_more_than_available_raises_error(self):
        record_stock_movement(self.product.id, 10, 'IN', 'adjustment', 0, self.user)
        with self.assertRaises(ValidationError):
            record_stock_movement(self.product.id, 100, 'OUT', 'adjustment', 0, self.user)

    def test_transaction_records_opening_and_closing_stock(self):
        txn = record_stock_movement(self.product.id, 30, 'IN', 'adjustment', 0, self.user)
        self.assertEqual(txn.opening_stock, 0)
        self.assertEqual(txn.closing_stock, 30)

    def test_low_stock_flag(self):
        self.product.reorder_level = 20
        self.product.current_stock = 15
        self.product.save()
        self.assertTrue(self.product.is_low_stock)