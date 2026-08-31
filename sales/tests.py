from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from accounts.models import User
from catalog.models import Category, Product, Unit
from partners.models import Customer
from inventory.models import StockTransaction
from inventory.services import record_stock_movement

from sales.models import Invoice
from sales.services import (
    InvoiceItemService,
    InvoiceService,
)


class SalesStockTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="sales@test.com",
            name="Sales Tester",
            password="test1234"
        )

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
            current_stock=20,
            created_by=self.user
        )

        self.customer = Customer.objects.create(
            name="Test Customer",
            email="customer@test.com",
            phone="9876543210",
            address="Test Address",
            created_by=self.user
        )

        self.invoice = Invoice.objects.create(
            invoice_number="INV-001",
            customer=self.customer,
            invoice_date="2026-08-10",
            created_by=self.user
        )

    def test_create_invoice_item_decreases_stock(self):

        InvoiceItemService.create_invoice_item({
            "invoice": self.invoice,
            "product": self.product,
            "quantity": 5,
            "unit_price": Decimal("700.00")
        })

        self.product.refresh_from_db()

        self.assertEqual(
            self.product.current_stock,
            15
        )

    def test_insufficient_stock_is_rejected(self):

        with self.assertRaises(ValueError):
            InvoiceItemService.create_invoice_item({
                "invoice": self.invoice,
                "product": self.product,
                "quantity": 100,
                "unit_price": Decimal("700.00")
            })

        self.product.refresh_from_db()

        self.assertEqual(
            self.product.current_stock,
            20
        )

    def test_update_invoice_item_quantity(self):

        item = InvoiceItemService.create_invoice_item({
            "invoice": self.invoice,
            "product": self.product,
            "quantity": 5,
            "unit_price": Decimal("700.00")
        })

        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 15)

        InvoiceItemService.update_invoice_item(
            item,
            {
                "invoice": self.invoice,
                "product": self.product,
                "quantity": 8,
                "unit_price": Decimal("700.00")
            }
        )

        self.product.refresh_from_db()

        self.assertEqual(
            self.product.current_stock,
            12
        )

    def test_delete_invoice_item_restores_stock(self):

        item = InvoiceItemService.create_invoice_item({
            "invoice": self.invoice,
            "product": self.product,
            "quantity": 5,
            "unit_price": Decimal("700.00")
        })

        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 15)

        InvoiceItemService.delete_invoice_item(item)

        self.product.refresh_from_db()

        self.assertEqual(
            self.product.current_stock,
            20
        )

    def test_delete_invoice_restores_stock(self):

        InvoiceItemService.create_invoice_item({
            "invoice": self.invoice,
            "product": self.product,
            "quantity": 5,
            "unit_price": Decimal("700.00")
        })

        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 15)

        InvoiceService.delete_invoice(
            self.invoice
        )

        self.product.refresh_from_db()
        self.invoice.refresh_from_db()

        self.assertEqual(
            self.product.current_stock,
            20
        )

        self.assertFalse(
            self.invoice.is_active
        )

class SalesIntegrationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email='s@test.com', name='S', password='test1234')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.category = Category.objects.create(name='Cat', created_by=self.user)
        self.unit = Unit.objects.create(name='Piece', symbol='PCS', created_by=self.user)
        self.product = Product.objects.create(
            name='Test Product', sku='SKU-S1', category=self.category, unit=self.unit,
            purchase_price=100, selling_price=150, current_stock=0, created_by=self.user
        )
        self.customer = Customer.objects.create(
            name='Cust', phone='9999999999', email='c@test.com', gst_number='GST2',
            address='addr', city='city', state='state', pincode='452001',
            customer_code='CUST-1',
            created_by=self.user
        )

        
        record_stock_movement(
            product_id=self.product.id, quantity=50, transaction_type='IN',
            reference_type='adjustment', reference_id=0, user=self.user,
            remarks='Test setup stock'
        )
        self.product.refresh_from_db()

    def test_invoice_item_decreases_stock_and_logs_transaction(self):
        invoice = self.client.post('/api/invoices/', {
            "customer": self.customer.id,
            "invoice_number": "INV-TEST-1",
            "invoice_date": "2026-07-30"
        }).data

        resp = self.client.post('/api/invoice-items/', {
            "invoice": invoice['id'], "product": self.product.id,
            "quantity": 8, "unit_price": 150, "subtotal": 1200
        })
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 42)  # 50 - 8

        txn = StockTransaction.objects.filter(product=self.product, transaction_type='OUT').first()
        self.assertIsNotNone(txn)
        self.assertEqual(txn.reference_type, 'sale')
        self.assertEqual(txn.closing_stock, 42)

        invoice_updated = self.client.get(f"/api/invoices/{invoice['id']}/").data
        self.assertEqual(invoice_updated['total_amount'], '1200.00')

    def test_insufficient_stock_blocks_request_and_stock_unchanged(self):
        invoice = self.client.post('/api/invoices/', {
            "customer": self.customer.id,
            "invoice_number": "INV-TEST-2",
            "invoice_date": "2026-07-30"
        }).data

        resp = self.client.post('/api/invoice-items/', {
            "invoice": invoice['id'], "product": self.product.id,
            "quantity": 999999, "unit_price": 150, "subtotal": 149999850
        })
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 50)  

        
        txn_count = StockTransaction.objects.filter(
            product=self.product, transaction_type='OUT'
        ).count()
        self.assertEqual(txn_count, 0)

    def test_inactive_product_rejected(self):
        self.product.is_active = False
        self.product.save()

        invoice = self.client.post('/api/invoices/', {
            "customer": self.customer.id,
            "invoice_number": "INV-TEST-3",
            "invoice_date": "2026-07-30"
        }).data

        resp = self.client.post('/api/invoice-items/', {
            "invoice": invoice['id'], "product": self.product.id,
            "quantity": 1, "unit_price": 150, "subtotal": 150
        })
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
