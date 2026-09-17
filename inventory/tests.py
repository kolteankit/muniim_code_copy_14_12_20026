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

    def test_universal_batch_creation_and_stock_flow(self):
        import datetime
        from inventory.models import Batch

        today = datetime.date.today()
        # Non-pharmacy FMCG business can create a batch via API
        fmcg_biz = Business.objects.create(name="Fresh Grocery", owner=self.user, industry_type=IndustryType.FMCG_GROCERY)
        BusinessMember.objects.create(business=fmcg_biz, user=self.user, role=MemberRole.OWNER)
        fmcg_loc = Location.objects.create(business=fmcg_biz, name="Grocery Store", is_default=True)
        cat = Category.objects.create(business=fmcg_biz, name="Dairy")
        unit = Unit.objects.create(business=fmcg_biz, name="Packet", short_name="PKT")
        milk = Product.objects.create(
            business=fmcg_biz,
            name="Organic Whole Milk 1L",
            sku="MILK-001",
            category=cat,
            unit=unit,
            purchase_price=Decimal("40.00"),
            selling_price=Decimal("60.00"),
        )

        # 1. Create batch via API
        resp = self.client.post(
            "/api/inventory/batches/",
            {
                "product": str(milk.id),
                "location": str(fmcg_loc.id),
                "batch_number": "BATCH-MILK-101",
                "expiry_date": str(today + datetime.timedelta(days=7)),
                "purchase_price": "40.00",
                "selling_price": "60.00",
                "mrp": "60.00",
                "initial_quantity": 50,
                "current_quantity": 50,
            },
            HTTP_X_BUSINESS_ID=str(fmcg_biz.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        batch_id = resp.data["id"]

        # Verify initial batch creation immediately syncs with StockBalance
        balance = StockBalance.objects.get(business=fmcg_biz, location=fmcg_loc, product=milk)
        self.assertEqual(balance.quantity, 50)

        # 2. Stock In with batch
        resp_stock_in = self.client.post(
            "/api/inventory/stock-in/",
            {
                "location_id": str(fmcg_loc.id),
                "product_id": str(milk.id),
                "batch_id": batch_id,
                "quantity": 20,
                "remarks": "Received fresh batch",
            },
            HTTP_X_BUSINESS_ID=str(fmcg_biz.id),
        )
        self.assertEqual(resp_stock_in.status_code, status.HTTP_200_OK)

        batch = Batch.objects.get(id=batch_id)
        self.assertEqual(batch.current_quantity, 70)
        balance.refresh_from_db()
        self.assertEqual(balance.quantity, 70)

        # 3. Stock Out with batch
        resp_stock_out = self.client.post(
            "/api/inventory/stock-out/",
            {
                "location_id": str(fmcg_loc.id),
                "product_id": str(milk.id),
                "batch_id": batch_id,
                "quantity": 15,
                "remarks": "Sold fresh batch",
            },
            HTTP_X_BUSINESS_ID=str(fmcg_biz.id),
        )
        self.assertEqual(resp_stock_out.status_code, status.HTTP_200_OK)

        batch.refresh_from_db()
        self.assertEqual(batch.current_quantity, 55)
        balance.refresh_from_db()
        self.assertEqual(balance.quantity, 55)

    def test_batch_initial_stock_synchronizes_with_stock_balance_and_sales(self):
        import datetime
        from inventory.models import Batch, StockBalance
        from partners.models import Customer, Supplier
        from purchases.models import Purchase
        from sales.models import Invoice

        today = datetime.date.today()
        pharma_biz = Business.objects.create(name="Care Pharmacy", owner=self.user, industry_type=IndustryType.PHARMACY)
        BusinessMember.objects.create(business=pharma_biz, user=self.user, role=MemberRole.OWNER)
        pharma_loc = Location.objects.create(business=pharma_biz, name="Main Dispensary", is_default=True)
        cat = Category.objects.create(business=pharma_biz, name="Antibiotics")
        unit = Unit.objects.create(business=pharma_biz, name="Strips", short_name="STP")
        med = Product.objects.create(
            business=pharma_biz,
            name="Amoxicillin 500mg",
            sku="AMX-500",
            category=cat,
            unit=unit,
            purchase_price=Decimal("45.00"),
            selling_price=Decimal("75.00"),
        )
        supplier = Supplier.objects.create(
            business=pharma_biz,
            name="MediSuppliers Ltd",
            phone="9998887776",
        )
        customer = Customer.objects.create(
            business=pharma_biz,
            name="Patient Jane",
            phone="9876543210",
        )

        # 1. Create batch via pharmacy API with initial_quantity: 100
        resp_batch = self.client.post(
            "/api/pharmacy/batches/",
            {
                "product": str(med.id),
                "location": str(pharma_loc.id),
                "batch_number": "AMX-B2601",
                "expiry_date": str(today + datetime.timedelta(days=180)),
                "purchase_price": "45.00",
                "selling_price": "75.00",
                "mrp": "85.00",
                "initial_quantity": 100,
            },
            HTTP_X_BUSINESS_ID=str(pharma_biz.id),
        )
        self.assertEqual(resp_batch.status_code, status.HTTP_201_CREATED)
        batch_id = resp_batch.data["id"]

        # Verify batch and StockBalance are immediately synced to 100
        batch = Batch.objects.get(id=batch_id)
        self.assertEqual(batch.current_quantity, 100)
        balance = StockBalance.objects.get(business=pharma_biz, location=pharma_loc, product=med)
        self.assertEqual(balance.quantity, 100)

        # 2. Purchase 25 more units into this batch
        purchase = Purchase.objects.create(
            business=pharma_biz,
            location=pharma_loc,
            supplier=supplier,
            purchase_date=today,
            status="RECEIVED",
        )
        resp_purch_item = self.client.post(
            "/api/purchase-items/",
            {
                "purchase": str(purchase.id),
                "product": str(med.id),
                "batch": str(batch.id),
                "quantity": 25,
                "unit_price": "45.00",
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(pharma_biz.id),
        )
        self.assertEqual(resp_purch_item.status_code, status.HTTP_201_CREATED)

        # Stock is now 100 + 25 = 125
        batch.refresh_from_db()
        balance.refresh_from_db()
        self.assertEqual(batch.current_quantity, 125)
        self.assertEqual(balance.quantity, 125)

        # 3. Create customer invoice and sell 120 units against this batch
        invoice = Invoice.objects.create(
            business=pharma_biz,
            location=pharma_loc,
            customer=customer,
            invoice_date=today,
            payment_status="PAID",
        )
        resp_inv_item = self.client.post(
            "/api/invoice-items/",
            {
                "invoice": str(invoice.id),
                "product": str(med.id),
                "batch": str(batch.id),
                "quantity": 120,
                "unit_price": "75.00",
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(pharma_biz.id),
        )
        self.assertEqual(resp_inv_item.status_code, status.HTTP_201_CREATED)

        # Stock is now 125 - 120 = 5
        batch.refresh_from_db()
        balance.refresh_from_db()
        self.assertEqual(batch.current_quantity, 5)
        self.assertEqual(balance.quantity, 5)