from decimal import Decimal
import datetime
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from accounts.models import User
from tenants.models import Business, BusinessMember, Location, MemberRole, IndustryType
from catalog.models import Category, Unit, Product
from pharmacy.models import MedicineProfile, ProductBatch, ScheduleType


class PharmacyTests(TestCase):
    def setUp(self):
        # Pharmacy User & Business
        self.pharmacy_user = User.objects.create_user(email="pharma@test.com", name="Pharmacist", password="password123")
        self.pharma_biz = Business.objects.create(name="Pharma Plus", owner=self.pharmacy_user, industry_type=IndustryType.PHARMACY)
        BusinessMember.objects.create(business=self.pharma_biz, user=self.pharmacy_user, role=MemberRole.OWNER)
        self.pharma_loc = Location.objects.create(business=self.pharma_biz, name="Pharmacy Store", is_default=True)

        # General Retail User & Business
        self.retail_user = User.objects.create_user(email="retail@test.com", name="Retailer", password="password123")
        self.retail_biz = Business.objects.create(name="Retail Plus", owner=self.retail_user, industry_type=IndustryType.GENERAL_RETAIL)
        BusinessMember.objects.create(business=self.retail_biz, user=self.retail_user, role=MemberRole.OWNER)
        self.retail_loc = Location.objects.create(business=self.retail_biz, name="Retail Store", is_default=True)

        self.client_pharma = APIClient()
        self.client_pharma.force_authenticate(user=self.pharmacy_user)

        self.client_retail = APIClient()
        self.client_retail.force_authenticate(user=self.retail_user)

        self.category = Category.objects.create(business=self.pharma_biz, name="Medicines")
        self.unit = Unit.objects.create(business=self.pharma_biz, name="Strip", short_name="STP")
        self.medicine_product = Product.objects.create(
            business=self.pharma_biz,
            name="Paracetamol 650mg",
            sku="PARA-650",
            category=self.category,
            unit=self.unit,
            purchase_price=Decimal("15.00"),
            selling_price=Decimal("30.00"),
        )

    def test_non_pharmacy_business_is_forbidden(self):
        resp = self.client_retail.get(
            "/api/pharmacy/medicines/",
            HTTP_X_BUSINESS_ID=str(self.retail_biz.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("pharmacy", str(resp.data).lower())

    def test_pharmacy_business_can_create_medicine_profile(self):
        resp = self.client_pharma.post(
            "/api/pharmacy/medicines/",
            {
                "product": str(self.medicine_product.id),
                "composition": "Paracetamol 650mg",
                "strength": "650mg",
                "schedule_type": ScheduleType.SCHEDULE_H,
                "dosage_form": "TABLET",
                "requires_prescription": True,
            },
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["composition"], "Paracetamol 650mg")

    def test_pharmacy_batch_creation_and_fefo_tracking(self):
        today = datetime.date.today()
        batch_exp_soon = ProductBatch.objects.create(
            business=self.pharma_biz,
            product=self.medicine_product,
            location=self.pharma_loc,
            batch_number="BATCH-001",
            expiry_date=today + datetime.timedelta(days=30),
            mrp=Decimal("30.00"),
            purchase_price=Decimal("15.00"),
            selling_price=Decimal("25.00"),
            initial_quantity=100,
            current_quantity=100,
        )
        batch_exp_later = ProductBatch.objects.create(
            business=self.pharma_biz,
            product=self.medicine_product,
            location=self.pharma_loc,
            batch_number="BATCH-002",
            expiry_date=today + datetime.timedelta(days=365),
            mrp=Decimal("30.00"),
            purchase_price=Decimal("15.00"),
            selling_price=Decimal("25.00"),
            initial_quantity=100,
            current_quantity=100,
        )

        resp = self.client_pharma.get(
            "/api/pharmacy/batches/",
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # FEFO ordering: earliest expiry first
        results = resp.data["results"]
        self.assertEqual(results[0]["batch_number"], "BATCH-001")
        self.assertEqual(results[1]["batch_number"], "BATCH-002")

    def test_prescription_creation_and_invoice_link(self):
        from sales.models import Invoice
        invoice = Invoice.objects.create(
            business=self.pharma_biz,
            location=self.pharma_loc,
            invoice_date=datetime.date.today(),
            total_amount=Decimal("150.00"),
        )
        resp = self.client_pharma.post(
            "/api/pharmacy/prescriptions/",
            {
                "invoice": str(invoice.id),
                "doctor_name": "Dr. House",
                "doctor_registration_no": "REG-9999",
                "patient_name": "John Doe",
                "patient_phone": "9876543210",
                "patient_age": 45,
                "patient_gender": "Male",
                "prescription_date": "2026-09-15",
                "notes": "Take with warm water",
            },
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(str(resp.data["invoice"]), str(invoice.id))
        self.assertEqual(resp.data["doctor_name"], "Dr. House")

    def test_pharmacy_full_stock_lifecycle_flow_and_pdf_generation(self):
        from partners.models import Supplier, Customer
        from inventory.models import StockBalance
        from inventory.services import record_stock_movement
        from inventory.models import StockMovementType

        # 1. Setup Supplier & Customer
        supplier = Supplier.objects.create(
            business=self.pharma_biz,
            name="Pharma Distributor",
            email="dist@test.com",
            phone="9876543211",
        )
        customer = Customer.objects.create(
            business=self.pharma_biz,
            name="Patient Jane",
            email="jane@test.com",
            phone="9876543212",
        )

        # 2. Step 1: Create Pharmacy Batch and initial stock of 100
        today = datetime.date.today()
        batch_resp = self.client_pharma.post(
            "/api/pharmacy/batches/",
            {
                "product": str(self.medicine_product.id),
                "location": str(self.pharma_loc.id),
                "batch_number": "BATCH-LIFECYCLE-001",
                "expiry_date": str(today + datetime.timedelta(days=180)),
                "purchase_price": "15.00",
                "selling_price": "30.00",
                "mrp": "35.00",
                "initial_quantity": 100,
                "current_quantity": 100,
            },
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(batch_resp.status_code, status.HTTP_201_CREATED)
        batch_id = batch_resp.data["id"]

        # Verify Initial Stock = 100
        balance = StockBalance.objects.get(business=self.pharma_biz, location=self.pharma_loc, product=self.medicine_product)
        self.assertEqual(balance.quantity, 100)

        # 3. Step 2: Purchase 1 = +50 -> Current Stock = 150
        res_pur1 = self.client_pharma.post(
            "/api/purchases/",
            {
                "location": str(self.pharma_loc.id),
                "supplier": str(supplier.id),
                "purchase_date": str(today),
            },
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(res_pur1.status_code, status.HTTP_201_CREATED)
        pur1_id = res_pur1.data["id"]

        res_pitem1 = self.client_pharma.post(
            "/api/purchase-items/",
            {
                "purchase": pur1_id,
                "product": str(self.medicine_product.id),
                "batch": batch_id,
                "quantity": 50,
                "unit_price": "15.00",
            },
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(res_pitem1.status_code, status.HTTP_201_CREATED)

        balance.refresh_from_db()
        self.assertEqual(balance.quantity, 150)

        # 4. Step 3: Purchase 2 = +40 -> Current Stock = 190
        res_pur2 = self.client_pharma.post(
            "/api/purchases/",
            {
                "location": str(self.pharma_loc.id),
                "supplier": str(supplier.id),
                "purchase_date": str(today),
            },
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(res_pur2.status_code, status.HTTP_201_CREATED)
        pur2_id = res_pur2.data["id"]

        res_pitem2 = self.client_pharma.post(
            "/api/purchase-items/",
            {
                "purchase": pur2_id,
                "product": str(self.medicine_product.id),
                "batch": batch_id,
                "quantity": 40,
                "unit_price": "15.00",
            },
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(res_pitem2.status_code, status.HTTP_201_CREATED)

        balance.refresh_from_db()
        self.assertEqual(balance.quantity, 190)

        # 5. Step 4: Invoice Item = 191 -> 400 Insufficient Stock -> Stock remains 190
        res_inv = self.client_pharma.post(
            "/api/invoices/",
            {
                "location": str(self.pharma_loc.id),
                "customer": str(customer.id),
                "invoice_date": str(today),
            },
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)
        inv_id = res_inv.data["id"]

        res_item_fail = self.client_pharma.post(
            "/api/invoice-items/",
            {
                "invoice": inv_id,
                "product": str(self.medicine_product.id),
                "batch": batch_id,
                "quantity": 191,
                "unit_price": "30.00",
            },
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(res_item_fail.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("insufficient stock", str(res_item_fail.data).lower())

        balance.refresh_from_db()
        self.assertEqual(balance.quantity, 190)

        # 6. Step 5: Invoice Item = 190 -> Sale successful -> Current Stock = 0
        res_item_success = self.client_pharma.post(
            "/api/invoice-items/",
            {
                "invoice": inv_id,
                "product": str(self.medicine_product.id),
                "batch": batch_id,
                "quantity": 190,
                "unit_price": "30.00",
            },
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(res_item_success.status_code, status.HTTP_201_CREATED)

        balance.refresh_from_db()
        self.assertEqual(balance.quantity, 0)

        # 7. Step 6: Create Prescription linked to invoice
        res_presc = self.client_pharma.post(
            "/api/pharmacy/prescriptions/",
            {
                "invoice": inv_id,
                "doctor_name": "Dr. House",
                "doctor_registration_no": "REG-12345",
                "patient_name": "Patient Jane",
                "patient_phone": "9876543212",
                "prescription_date": str(today),
            },
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(res_presc.status_code, status.HTTP_201_CREATED)

        # 8. Step 7: Generate Invoice PDF
        res_pdf = self.client_pharma.get(
            f"/api/invoices/{inv_id}/pdf/",
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(res_pdf.status_code, status.HTTP_200_OK)
        self.assertEqual(res_pdf["Content-Type"], "application/pdf")
        self.assertTrue(len(b"".join(res_pdf.streaming_content)) > 0)

    def test_unified_medicine_creation_with_batch(self):
        today = datetime.date.today()
        payload = {
            "name": "Amoxicillin 500mg Capsules",
            "category": str(self.category.id),
            "unit": str(self.unit.id),
            "purchase_price": "45.00",
            "selling_price": "75.00",
            "mrp": "85.00",
            "dosage_form": "CAPSULE",
            "strength": "500mg",
            "composition": "Amoxicillin Trihydrate 500mg",
            "schedule_type": ScheduleType.SCHEDULE_H,
            "requires_prescription": True,
            "batch": {
                "batch_number": "BAT-AMX-2026",
                "manufacture_date": str(today - datetime.timedelta(days=30)),
                "expiry_date": str(today + datetime.timedelta(days=365)),
                "quantity": 100,
            },
        }
        resp = self.client_pharma.post(
            "/api/pharmacy/medicines/",
            payload,
            format="json",
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["product_name"], "Amoxicillin 500mg Capsules")
        self.assertEqual(resp.data["current_stock"], 100)
        self.assertIsNotNone(resp.data["initial_batch_created"])
        self.assertEqual(resp.data["initial_batch_created"]["batch_number"], "BAT-AMX-2026")

    def test_new_batch_inward_for_existing_product(self):
        today = datetime.date.today()
        # Inwarding a new shipment for the existing self.medicine_product
        payload = {
            "product": str(self.medicine_product.id),
            "batch_number": "BATCH-NEW-SHIPMENT-01",
            "manufacture_date": str(today - datetime.timedelta(days=10)),
            "expiry_date": str(today + datetime.timedelta(days=730)),
            "quantity": 250,
        }
        resp = self.client_pharma.post(
            "/api/pharmacy/batches/",
            payload,
            format="json",
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["batch_number"], "BATCH-NEW-SHIPMENT-01")
        self.assertEqual(resp.data["current_quantity"], 250)
        # Verify product total stock updated
        self.medicine_product.refresh_from_db()
        self.assertEqual(self.medicine_product.current_stock, 250)

    def test_batch_date_cross_validation(self):
        today = datetime.date.today()
        # 1. Past expiry date must fail
        resp1 = self.client_pharma.post(
            "/api/pharmacy/batches/",
            {
                "product": str(self.medicine_product.id),
                "batch_number": "BAT-EXP-FAIL",
                "expiry_date": str(today - datetime.timedelta(days=1)),
                "quantity": 10,
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp1.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("expiry_date", str(resp1.data))

        # 2. Future manufacture date must fail
        resp2 = self.client_pharma.post(
            "/api/pharmacy/batches/",
            {
                "product": str(self.medicine_product.id),
                "batch_number": "BAT-MFG-FAIL",
                "manufacture_date": str(today + datetime.timedelta(days=5)),
                "expiry_date": str(today + datetime.timedelta(days=365)),
                "quantity": 10,
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("manufacture_date", str(resp2.data))

        # 3. Manufacture date after or equal to expiry date must fail
        resp3 = self.client_pharma.post(
            "/api/pharmacy/batches/",
            {
                "product": str(self.medicine_product.id),
                "batch_number": "BAT-MFG-EXP-CONFLICT",
                "manufacture_date": str(today),
                "expiry_date": str(today),
                "quantity": 10,
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp3.status_code, status.HTTP_400_BAD_REQUEST)

    def test_batch_expiry_filters_and_summary_endpoint(self):
        today = datetime.date.today()
        # Create an expired batch (using direct ORM to bypass validation for testing reporting)
        ProductBatch.objects.create(
            business=self.pharma_biz,
            product=self.medicine_product,
            location=self.pharma_loc,
            batch_number="BAT-EXPIRED-TEST",
            expiry_date=today - datetime.timedelta(days=10),
            purchase_price=Decimal("15.00"),
            selling_price=Decimal("30.00"),
            initial_quantity=5,
            current_quantity=5,
        )
        # Create a near-expiry batch (15 days)
        ProductBatch.objects.create(
            business=self.pharma_biz,
            product=self.medicine_product,
            location=self.pharma_loc,
            batch_number="BAT-NEAR-EXP-TEST",
            expiry_date=today + datetime.timedelta(days=15),
            purchase_price=Decimal("15.00"),
            selling_price=Decimal("30.00"),
            initial_quantity=10,
            current_quantity=10,
        )

        # 1. Filter ?status=expired
        resp_exp = self.client_pharma.get(
            "/api/pharmacy/batches/?status=expired",
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp_exp.status_code, status.HTTP_200_OK)
        numbers = [b["batch_number"] for b in resp_exp.data["results"]]
        self.assertIn("BAT-EXPIRED-TEST", numbers)
        self.assertNotIn("BAT-NEAR-EXP-TEST", numbers)

        # 2. Filter ?expiring_days=30
        resp_30 = self.client_pharma.get(
            "/api/pharmacy/batches/?expiring_days=30",
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp_30.status_code, status.HTTP_200_OK)
        numbers_30 = [b["batch_number"] for b in resp_30.data["results"]]
        self.assertIn("BAT-NEAR-EXP-TEST", numbers_30)

        # 3. Expiry Summary Endpoint
        resp_summary = self.client_pharma.get(
            "/api/pharmacy/batches/expiry-summary/",
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp_summary.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(resp_summary.data["expired_count"], 1)
        self.assertGreaterEqual(resp_summary.data["expiring_30_days"], 1)

    def test_expired_batch_cannot_be_sold_on_invoice(self):
        from sales.models import Invoice
        today = datetime.date.today()
        # Expired batch
        expired_batch = ProductBatch.objects.create(
            business=self.pharma_biz,
            product=self.medicine_product,
            location=self.pharma_loc,
            batch_number="BAT-CANNOT-SELL",
            expiry_date=today - datetime.timedelta(days=5),
            purchase_price=Decimal("15.00"),
            selling_price=Decimal("30.00"),
            initial_quantity=10,
            current_quantity=10,
        )
        invoice = Invoice.objects.create(
            business=self.pharma_biz,
            location=self.pharma_loc,
            invoice_date=today,
        )
        # Attempt to bill the expired batch
        resp = self.client_pharma.post(
            "/api/invoice-items/",
            {
                "invoice": str(invoice.id),
                "product": str(self.medicine_product.id),
                "batch": str(expired_batch.id),
                "quantity": 1,
                "unit_price": "30.00",
            },
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("expired", str(resp.data).lower())

    def test_expired_stock_write_off_endpoint(self):
        from inventory.models import StockMovement
        today = datetime.date.today()
        batch = ProductBatch.objects.create(
            business=self.pharma_biz,
            product=self.medicine_product,
            location=self.pharma_loc,
            batch_number="BAT-TO-DISPOSE",
            expiry_date=today - datetime.timedelta(days=10),
            purchase_price=Decimal("15.00"),
            selling_price=Decimal("30.00"),
            initial_quantity=20,
            current_quantity=20,
        )
        # Ensure StockBalance exists with initial stock
        from inventory.models import StockBalance
        balance, _ = StockBalance.objects.get_or_create(
            business=self.pharma_biz,
            location=self.pharma_loc,
            product=self.medicine_product,
            defaults={"quantity": 20},
        )
        balance.quantity = 20
        balance.save()

        # Call write-off endpoint
        resp = self.client_pharma.post(
            f"/api/pharmacy/batches/{batch.id}/write-off/",
            {
                "quantity": 15,
                "reason": "Expired stock disposed in compliance with bio-hazard norms",
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["written_off_quantity"], 15)
        self.assertEqual(resp.data["remaining_batch_quantity"], 5)

        batch.refresh_from_db()
        self.assertEqual(batch.current_quantity, 5)

        balance.refresh_from_db()
        self.assertEqual(balance.quantity, 5)

        # Verify audit trail
        mv = StockMovement.objects.filter(source_id=batch.id, source_type="EXPIRED_WRITE_OFF").first()
        self.assertIsNotNone(mv)
        self.assertEqual(mv.quantity, 15)

    def test_days_remaining_in_batch_serializer(self):
        today = datetime.date.today()
        batch = ProductBatch.objects.create(
            business=self.pharma_biz,
            product=self.medicine_product,
            location=self.pharma_loc,
            batch_number="BAT-DAYS-REMAINING",
            expiry_date=today + datetime.timedelta(days=45),
            purchase_price=Decimal("15.00"),
            selling_price=Decimal("30.00"),
            initial_quantity=10,
            current_quantity=10,
        )
        resp = self.client_pharma.get(
            f"/api/pharmacy/batches/{batch.id}/",
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["days_remaining"], 45)


    def test_fefo_suggestions_defaults_to_15_days_and_all_products(self):
        today = datetime.date.today()
        # Medicine 2
        med2 = Product.objects.create(
            business=self.pharma_biz,
            name="Ibuprofen 400mg",
            sku="IBU-400",
            category=self.category,
            unit=self.unit,
            purchase_price=Decimal("20.00"),
            selling_price=Decimal("40.00"),
        )
        # Batch 1: Expiring in 5 days (Med 1)
        b1 = ProductBatch.objects.create(
            business=self.pharma_biz,
            product=self.medicine_product,
            location=self.pharma_loc,
            batch_number="BAT-EXP-05-DAYS",
            expiry_date=today + datetime.timedelta(days=5),
            purchase_price=Decimal("15.00"),
            selling_price=Decimal("30.00"),
            initial_quantity=10,
            current_quantity=10,
        )
        # Batch 2: Expiring in 12 days (Med 2)
        b2 = ProductBatch.objects.create(
            business=self.pharma_biz,
            product=med2,
            location=self.pharma_loc,
            batch_number="BAT-EXP-12-DAYS",
            expiry_date=today + datetime.timedelta(days=12),
            purchase_price=Decimal("20.00"),
            selling_price=Decimal("40.00"),
            initial_quantity=25,
            current_quantity=25,
        )
        # Batch 3: Expiring in 40 days (Med 1 - outside 15-day window)
        b3 = ProductBatch.objects.create(
            business=self.pharma_biz,
            product=self.medicine_product,
            location=self.pharma_loc,
            batch_number="BAT-EXP-40-DAYS",
            expiry_date=today + datetime.timedelta(days=40),
            purchase_price=Decimal("15.00"),
            selling_price=Decimal("30.00"),
            initial_quantity=50,
            current_quantity=50,
        )

        # 1. Hit FEFO suggestions without any product_id -> Default 15-day window across all products
        resp = self.client_pharma.get(
            "/api/pharmacy/batches/fefo-suggestions/",
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        batch_numbers = [item["batch_number"] for item in resp.data]
        self.assertEqual(batch_numbers, ["BAT-EXP-05-DAYS", "BAT-EXP-12-DAYS"])

        # 2. Query with custom ?days=60 -> Includes the 40-day batch
        resp_60 = self.client_pharma.get(
            "/api/pharmacy/batches/fefo-suggestions/?days=60",
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp_60.status_code, status.HTTP_200_OK)
        numbers_60 = [item["batch_number"] for item in resp_60.data]
        self.assertIn("BAT-EXP-40-DAYS", numbers_60)

        # 3. Query with optional ?product_id= filter
        resp_prod = self.client_pharma.get(
            f"/api/pharmacy/batches/fefo-suggestions/?product_id={med2.id}",
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp_prod.status_code, status.HTTP_200_OK)
        numbers_prod = [item["batch_number"] for item in resp_prod.data]
        self.assertEqual(numbers_prod, ["BAT-EXP-12-DAYS"])

        # 4. Query with optional ?product_id= for self.medicine_product returns both 5-day and 40-day batches
        resp_med1 = self.client_pharma.get(
            f"/api/pharmacy/batches/fefo-suggestions/?product_id={self.medicine_product.id}",
            HTTP_X_BUSINESS_ID=str(self.pharma_biz.id),
        )
        self.assertEqual(resp_med1.status_code, status.HTTP_200_OK)
        numbers_med1 = [item["batch_number"] for item in resp_med1.data]
        self.assertEqual(numbers_med1, ["BAT-EXP-05-DAYS", "BAT-EXP-40-DAYS"])
