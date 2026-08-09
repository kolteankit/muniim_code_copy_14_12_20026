from decimal import Decimal

from django.test import TestCase

from accounts.models import User
from catalog.models import Category, Product, Unit
from partners.models import Customer
from sales.models import Invoice
from sales.services import (
    InvoiceItemService,
    InvoiceService
)


class SalesStockTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="sales@test.com",
            name="Sales Tester",
            password="test1234"
        )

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
            selling_price=Decimal("700.00"),
            current_stock=20
        )

        self.customer = Customer.objects.create(
            name="Test Customer",
            email="customer@test.com",
            phone="9876543210",
            address="Test Address"
        )

        self.invoice = Invoice.objects.create(
            invoice_number="INV-001",
            customer=self.customer,
            invoice_date="2026-08-10"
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