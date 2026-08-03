from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status
from accounts.models import User
from catalog.models import Category, Unit, Product
from partners.models import Supplier
from inventory.models import StockTransaction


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
            supplier_code='SUP-1'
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

        txn = StockTransaction.objects.filter(product=self.product, transaction_type='IN').first()
        self.assertIsNotNone(txn)
        self.assertEqual(txn.reference_type, 'purchase')
        self.assertEqual(txn.closing_stock, 10)

        purchase_updated = self.client.get(f"/api/purchases/{purchase['id']}/").data
        self.assertEqual(purchase_updated['total_amount'], '1000.00')