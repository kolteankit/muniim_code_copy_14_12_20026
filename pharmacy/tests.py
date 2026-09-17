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

        # Record opening stock movement
        record_stock_movement(
            business_id=self.pharma_biz.id,
            location_id=self.pharma_loc.id,
            product_id=self.medicine_product.id,
            quantity=100,
            movement_type=StockMovementType.ADJUSTMENT_IN,
            batch_id=batch_id,
            user=self.pharmacy_user,
        )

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

