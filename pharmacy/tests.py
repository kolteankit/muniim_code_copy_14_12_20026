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
