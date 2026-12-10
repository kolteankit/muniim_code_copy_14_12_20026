from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from accounts.models import User
from tenants.models import Business, BusinessMember, Location, MemberRole, IndustryType
from catalog.models import Category, Unit, Product
from partners.models import Customer
from sales.models import DiscountType, Invoice, InvoiceItem, InvoiceTax, SaleStatus, Tax
from sales.services import InvoiceService, InvoiceItemService
from inventory.models import StockBalance, StockMovementType
from inventory.services import record_stock_movement
from pharmacy.models import Prescription


class SalesMultiTenantTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="sale@test.com", name="Salesman", password="password123")
        self.biz = Business.objects.create(name="Sales Biz", owner=self.user, industry_type=IndustryType.GENERAL_RETAIL)
        BusinessMember.objects.create(business=self.biz, user=self.user, role=MemberRole.OWNER)
        self.location = Location.objects.create(business=self.biz, name="Main Store", is_default=True)

        self.category = Category.objects.create(business=self.biz, name="Electronics")
        self.unit = Unit.objects.create(business=self.biz, name="Piece", short_name="PCS")
        self.product = Product.objects.create(
            business=self.biz,
            name="Laptop",
            sku="LAP-001",
            category=self.category,
            unit=self.unit,
            purchase_price=Decimal("500.00"),
            selling_price=Decimal("700.00"),
        )
        self.customer = Customer.objects.create(
            business=self.biz,
            name="Alpha Customer",
            email="cust@test.com",
            phone="1234567890",
            address="Street 1",
            city="City",
            state="State",
            pincode="123456",
        )

        # Seed initial stock
        record_stock_movement(
            business_id=self.biz.id,
            location_id=self.location.id,
            product_id=self.product.id,
            quantity=50,
            movement_type=StockMovementType.PURCHASE_IN,
            user=self.user,
        )

        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_create_invoice_and_item_decreases_stock(self):
        # Create invoice
        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-11",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)
        inv_id = res_inv.data["id"]

        # Add invoice item
        res_item = self.client.post(
            "/api/invoice-items/",
            {
                "invoice": inv_id,
                "product": str(self.product.id),
                "quantity": 10,
                "unit_price": "700.00",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_item.status_code, status.HTTP_201_CREATED)

        balance = StockBalance.objects.get(
            business=self.biz,
            location=self.location,
            product=self.product,
        )
        self.assertEqual(balance.quantity, 40)

    def test_insufficient_stock_rejection(self):
        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-11",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        inv_id = res_inv.data["id"]

        res_item = self.client.post(
            "/api/invoice-items/",
            {
                "invoice": inv_id,
                "product": str(self.product.id),
                "quantity": 999,
                "unit_price": "700.00",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_item.status_code, status.HTTP_400_BAD_REQUEST)
        balance = StockBalance.objects.get(business=self.biz, location=self.location, product=self.product)
        self.assertEqual(balance.quantity, 50)

    def test_create_invoice_with_metadata_and_batch(self):
        import datetime
        from inventory.models import Batch

        today = datetime.date.today()
        batch = Batch.objects.create(
            business=self.biz,
            location=self.location,
            product=self.product,
            batch_number="BAT-LAP-001",
            expiry_date=today + datetime.timedelta(days=365),
            purchase_price=Decimal("500.00"),
            selling_price=Decimal("700.00"),
            initial_quantity=20,
            current_quantity=20,
        )

        # Create invoice with metadata
        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-15",
                "metadata": {"sales_channel": "POS", "terminal_id": "T01"},
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_inv.data["metadata"]["sales_channel"], "POS")
        inv_id = res_inv.data["id"]

        # Add invoice item with batch
        res_item = self.client.post(
            "/api/invoice-items/",
            {
                "invoice": inv_id,
                "product": str(self.product.id),
                "batch": str(batch.id),
                "quantity": 5,
                "unit_price": "700.00",
                "metadata": {"discount_reason": "Loyalty customer"},
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_item.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_item.data["batch_number"], "BAT-LAP-001")
        self.assertEqual(res_item.data["metadata"]["discount_reason"], "Loyalty customer")

        batch.refresh_from_db()
        self.assertEqual(batch.current_quantity, 15)

    def test_download_invoice_pdf_accept_header(self):
        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-15",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)
        inv_id = res_inv.data["id"]

        # Request PDF with Accept: application/pdf (like Swagger or browser does)
        res_pdf = self.client.get(
            f"/api/invoices/{inv_id}/pdf/",
            HTTP_ACCEPT="application/pdf",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_pdf.status_code, status.HTTP_200_OK)
        self.assertEqual(res_pdf["Content-Type"], "application/pdf")

    def test_invoice_retrieve_and_list_includes_items_preview(self):
        # 1. Create invoice
        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-18",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)
        inv_id = res_inv.data["id"]

        # 2. Add two invoice items
        res_item1 = self.client.post(
            "/api/invoice-items/",
            {
                "invoice": inv_id,
                "product": str(self.product.id),
                "quantity": 5,
                "unit_price": "700.00",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_item1.status_code, status.HTTP_201_CREATED)
        item1_id = res_item1.data["id"]

        prod2 = Product.objects.create(
            business=self.biz,
            name="Mouse",
            sku="MOU-001",
            category=self.category,
            unit=self.unit,
            purchase_price=Decimal("20.00"),
            selling_price=Decimal("35.00"),
        )
        record_stock_movement(
            business_id=self.biz.id,
            location_id=self.location.id,
            product_id=prod2.id,
            quantity=50,
            movement_type=StockMovementType.PURCHASE_IN,
            user=self.user,
        )

        res_item2 = self.client.post(
            "/api/invoice-items/",
            {
                "invoice": inv_id,
                "product": str(prod2.id),
                "quantity": 2,
                "unit_price": "35.00",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_item2.status_code, status.HTTP_201_CREATED)

        # 3. Retrieve invoice detail and verify items with product details are present for preview
        detail_resp = self.client.get(
            f"/api/invoices/{inv_id}/",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertIn("items", detail_resp.data)
        self.assertEqual(len(detail_resp.data["items"]), 2)

        product_names = [item["product_name"] for item in detail_resp.data["items"]]
        self.assertIn("Laptop", product_names)
        self.assertIn("Mouse", product_names)

        # 4. List invoices and verify items are included in list
        list_resp = self.client.get(
            "/api/invoices/",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        matching_invoice = next(inv for inv in list_resp.data["results"] if inv["id"] == inv_id)
        self.assertIn("items", matching_invoice)
        self.assertEqual(len(matching_invoice["items"]), 2)

        # 5. Soft-delete item1 and verify items list only returns active items
        del_item_resp = self.client.delete(
            f"/api/invoice-items/{item1_id}/",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(del_item_resp.status_code, status.HTTP_204_NO_CONTENT)

        detail_after_resp = self.client.get(
            f"/api/invoices/{inv_id}/",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(len(detail_after_resp.data["items"]), 1)
        self.assertEqual(detail_after_resp.data["items"][0]["product_name"], "Mouse")

    def test_delete_invoice_reverses_stock_and_marks_cancelled(self):
        # 1. Create an invoice
        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-23",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)
        inv_id = res_inv.data["id"]

        # 2. Add item for 15 units (stock starts at 50, becomes 35)
        res_item = self.client.post(
            "/api/invoice-items/",
            {
                "invoice": inv_id,
                "product": str(self.product.id),
                "quantity": 15,
                "unit_price": "700.00",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_item.status_code, status.HTTP_201_CREATED)

        balance = StockBalance.objects.get(location=self.location, product=self.product)
        self.assertEqual(balance.quantity, 35)

        # 3. API Delete is blocked with 403 Forbidden
        del_resp = self.client.delete(
            f"/api/invoices/{inv_id}/",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(del_resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("cannot be deleted", del_resp.data.get("message", ""))

        # 4. Underlying service delete still performs audit reversals
        invoice = Invoice.objects.get(id=inv_id)
        InvoiceService.delete_invoice(invoice, user=self.user)

        # 5. Verify stock reversed back to 50
        balance.refresh_from_db()
        self.assertEqual(balance.quantity, 50)

        # 6. Verify invoice is soft-deleted and status is CANCELLED
        invoice.refresh_from_db()
        self.assertFalse(invoice.is_active)
        self.assertEqual(invoice.sale_status, SaleStatus.CANCELLED)

        # 7. Verify all items of this invoice are soft-deleted
        for item in invoice.items.all():
            self.assertFalse(item.is_active)

        # 8. Verify GET on deleted invoice returns 404
        get_resp = self.client.get(
            f"/api/invoices/{inv_id}/",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(get_resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_delete_invoice_with_soft_deleted_product_succeeds_gracefully(self):
        # 1. Create a product and seed stock
        prod = Product.objects.create(
            business=self.biz,
            name="Temporary Product",
            sku="TEMP-001",
            category=self.category,
            unit=self.unit,
            purchase_price=Decimal("10.00"),
            selling_price=Decimal("20.00"),
        )
        record_stock_movement(
            business_id=self.biz.id,
            location_id=self.location.id,
            product_id=prod.id,
            quantity=10,
            movement_type=StockMovementType.PURCHASE_IN,
            user=self.user,
        )

        # 2. Create invoice with this product
        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-23",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        inv_id = res_inv.data["id"]

        self.client.post(
            "/api/invoice-items/",
            {
                "invoice": inv_id,
                "product": str(prod.id),
                "quantity": 4,
                "unit_price": "20.00",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )

        # 3. Soft-delete the product
        prod.soft_delete(user=self.user)
        self.assertFalse(prod.is_active)

        # 4. Deleting the invoice via service should succeed gracefully (not throw 500)
        invoice = Invoice.objects.get(id=inv_id)
        InvoiceService.delete_invoice(invoice, user=self.user)

        invoice.refresh_from_db()
        self.assertFalse(invoice.is_active)
        self.assertEqual(invoice.sale_status, SaleStatus.CANCELLED)

    def test_delete_invoice_unlinks_prescription(self):
        # 1. Create invoice
        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-23",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        inv_id = res_inv.data["id"]

        # 2. Create prescription linked to this invoice
        presc = Prescription.objects.create(
            business=self.biz,
            invoice_id=inv_id,
            doctor_name="Dr. Smith",
            patient_name="John Doe",
            prescription_date="2026-09-23",
        )
        self.assertEqual(str(presc.invoice_id), inv_id)

        # 3. Delete invoice via service
        invoice = Invoice.objects.get(id=inv_id)
        InvoiceService.delete_invoice(invoice, user=self.user)

        # 4. Verify prescription invoice FK is now None
        presc.refresh_from_db()
        self.assertIsNone(presc.invoice)

    def test_invoice_settings_get_and_patch(self):
        # 1. GET settings initializes default settings
        res_get = self.client.get(
            "/api/invoice-settings/",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_get.status_code, status.HTTP_200_OK)
        self.assertEqual(res_get.data["data"]["invoice_prefix"], "INV")
        self.assertTrue(res_get.data["data"]["show_logo"])

        # 2. PATCH settings (e.g. change prefix and footer message)
        res_patch = self.client.patch(
            "/api/invoice-settings/",
            {
                "invoice_prefix": "ALPHA-INV",
                "footer_message": "Custom footer note.",
                "logo_position": "CENTER",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(res_patch.data["data"]["invoice_prefix"], "ALPHA-INV")
        self.assertEqual(res_patch.data["data"]["logo_position"], "CENTER")

        # 3. Subsequent invoice uses configured prefix
        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-24",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)
        self.assertTrue(res_inv.data["invoice_number"].startswith("ALPHA-INV-"))

    def test_invoice_with_custom_logo_and_pdf_download(self):
        import io
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile

        img_buffer = io.BytesIO()
        image = Image.new("RGB", (100, 100), color="green")
        image.save(img_buffer, format="PNG")
        img_buffer.seek(0)
        uploaded_logo = SimpleUploadedFile("custom_logo.png", img_buffer.read(), content_type="image/png")

        # 1. Create invoice with custom logo
        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-24",
                "logo_source": "CUSTOM",
                "custom_logo": uploaded_logo,
            },
            format="multipart",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)
        inv_id = res_inv.data["id"]
        self.assertEqual(res_inv.data["logo_source"], "CUSTOM")
        self.assertTrue(bool(res_inv.data["effective_logo_url"]))

        # 2. Add line item
        self.client.post(
            "/api/invoice-items/",
            {
                "invoice": inv_id,
                "product": str(self.product.id),
                "quantity": 2,
                "unit_price": "700.00",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )

        # 3. Download PDF and ensure 200 OK with binary application/pdf
        res_pdf = self.client.get(
            f"/api/invoices/{inv_id}/pdf/",
            HTTP_ACCEPT="application/pdf",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_pdf.status_code, status.HTTP_200_OK)
        self.assertEqual(res_pdf["Content-Type"], "application/pdf")
        self.assertTrue(len(res_pdf.getvalue()) > 100)

    def test_business_cloudinary_logo_is_rendered_without_stretching(self):
        import io
        from unittest.mock import patch

        from PIL import Image
        from django.test import override_settings
        from reportlab.lib.utils import ImageReader
        from sales.services import _fit_logo_dimensions

        logo_buffer = io.BytesIO()
        Image.new("RGB", (500, 200), color="green").save(logo_buffer, format="PNG")
        logo_content = logo_buffer.getvalue()
        logo_url = (
            "https://res.cloudinary.com/x4tkba5n/image/upload/v1790582119/"
            "businesses/9a4336cf-64f9-472d-8296-220bd100e521/logo.png"
        )
        self.biz.logo_url = logo_url
        self.biz.save(update_fields=["logo_url"])

        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-24",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)

        with override_settings(CLD_CLOUD_NAME="x4tkba5n"), patch("sales.services.requests.get") as mock_get:
            mock_response = mock_get.return_value
            mock_response.status_code = 200
            mock_response.iter_content.return_value = [logo_content]

            res_pdf = self.client.get(
                f"/api/invoices/{res_inv.data['id']}/pdf/",
                HTTP_ACCEPT="application/pdf",
                HTTP_X_BUSINESS_ID=str(self.biz.id),
            )

        self.assertEqual(res_pdf.status_code, status.HTTP_200_OK)
        pdf_content = res_pdf.getvalue()
        self.assertTrue(pdf_content.startswith(b"%PDF-"))
        self.assertIn(b"%%EOF", pdf_content[-20:])
        self.assertIn(b"/Subtype /Image", pdf_content)
        mock_get.assert_called_once_with(logo_url, timeout=10, allow_redirects=False, stream=True)

        fitted_width, fitted_height = _fit_logo_dimensions(ImageReader(io.BytesIO(logo_content)), 90, 55)
        self.assertAlmostEqual(fitted_width / fitted_height, 2.5)

    def test_invoice_pdf_survives_cloudinary_logo_fetch_failure(self):
        from unittest.mock import patch

        from django.test import override_settings

        self.biz.logo_url = (
            "https://res.cloudinary.com/x4tkba5n/image/upload/v1790582119/"
            "businesses/9a4336cf-64f9-472d-8296-220bd100e521/logo.png"
        )
        self.biz.save(update_fields=["logo_url"])

        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-24",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)

        with override_settings(CLD_CLOUD_NAME="x4tkba5n"), patch(
            "sales.services.requests.get", side_effect=OSError("Cloudinary unavailable")
        ):
            res_pdf = self.client.get(
                f"/api/invoices/{res_inv.data['id']}/pdf/",
                HTTP_ACCEPT="application/pdf",
                HTTP_X_BUSINESS_ID=str(self.biz.id),
            )

        self.assertEqual(res_pdf.status_code, status.HTTP_200_OK)
        pdf_content = res_pdf.getvalue()
        self.assertTrue(pdf_content.startswith(b"%PDF-"))
        self.assertNotIn(b"/Subtype /Image", pdf_content)

    def test_business_cloudinary_qr_code_is_rendered_in_invoice_pdf(self):
        import io
        from unittest.mock import patch
        from PIL import Image
        from django.test import override_settings

        qr_buffer = io.BytesIO()
        Image.new("RGB", (200, 200), color="black").save(qr_buffer, format="PNG")
        qr_content = qr_buffer.getvalue()
        qr_url = (
            "https://res.cloudinary.com/x4tkba5n/image/upload/v1790582119/"
            "businesses/9a4336cf-64f9-472d-8296-220bd100e521/qr_code.png"
        )
        self.biz.qr_code_url = qr_url
        self.biz.save(update_fields=["qr_code_url"])

        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-24",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)

        with override_settings(CLD_CLOUD_NAME="x4tkba5n"), patch("sales.services.requests.get") as mock_get:
            mock_response = mock_get.return_value
            mock_response.status_code = 200
            mock_response.iter_content.return_value = [qr_content]

            res_pdf = self.client.get(
                f"/api/invoices/{res_inv.data['id']}/pdf/",
                HTTP_ACCEPT="application/pdf",
                HTTP_X_BUSINESS_ID=str(self.biz.id),
            )

        self.assertEqual(res_pdf.status_code, status.HTTP_200_OK)
        pdf_content = res_pdf.getvalue()
        self.assertTrue(pdf_content.startswith(b"%PDF-"))
        self.assertIn(b"%%EOF", pdf_content[-20:])
        self.assertIn(b"/Subtype /Image", pdf_content)
        mock_get.assert_called_once_with(qr_url, timeout=10, allow_redirects=False, stream=True)

    def test_invoice_pdf_survives_qr_code_fetch_failure(self):
        from unittest.mock import patch
        from django.test import override_settings

        self.biz.qr_code_url = (
            "https://res.cloudinary.com/x4tkba5n/image/upload/v1790582119/"
            "businesses/9a4336cf-64f9-472d-8296-220bd100e521/qr_code.png"
        )
        self.biz.save(update_fields=["qr_code_url"])

        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-24",
            },
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)

        with override_settings(CLD_CLOUD_NAME="x4tkba5n"), patch(
            "sales.services.requests.get", side_effect=OSError("Cloudinary unavailable")
        ):
            res_pdf = self.client.get(
                f"/api/invoices/{res_inv.data['id']}/pdf/",
                HTTP_ACCEPT="application/pdf",
                HTTP_X_BUSINESS_ID=str(self.biz.id),
            )

        self.assertEqual(res_pdf.status_code, status.HTTP_200_OK)
        pdf_content = res_pdf.getvalue()
        self.assertTrue(pdf_content.startswith(b"%PDF-"))
        self.assertNotIn(b"/Subtype /Image", pdf_content)

    def test_atomic_invoice_creation_with_nested_items_success(self):
        # Create invoice with nested items in a single atomic request
        res = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-30",
                "items": [
                    {
                        "product": str(self.product.id),
                        "quantity": 5,
                        "unit_price": "700.00",
                        "discount_amount": "50.00",
                        "tax_amount": "20.00",
                    }
                ],
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["total_amount"], "3470.00")
        self.assertEqual(len(res.data["items"]), 1)
        self.assertEqual(res.data["items"][0]["product_name"], "Laptop")

        # Verify stock deducted (50 - 5 = 45)
        balance = StockBalance.objects.get(business=self.biz, location=self.location, product=self.product)
        self.assertEqual(balance.quantity, 45)

    def test_atomic_invoice_creation_rollback_on_insufficient_stock_prevents_zero_invoice(self):
        initial_invoice_count = Invoice.objects.filter(business=self.biz).count()

        # Attempt to create invoice with quantity 999 (available is 50)
        res = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-30",
                "items": [
                    {
                        "product": str(self.product.id),
                        "quantity": 999,
                        "unit_price": "700.00",
                    }
                ],
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(res.data["success"])
        self.assertIn("Insufficient stock", res.data["message"])

        # Verify that NO empty invoice with 0.00 was created in the database
        new_invoice_count = Invoice.objects.filter(business=self.biz).count()
        self.assertEqual(new_invoice_count, initial_invoice_count)

    def test_empty_invoice_deletion_allowed_but_populated_invoice_blocked(self):
        # 1. Create an empty invoice (e.g. from an aborted flow)
        res_empty = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-30",
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_empty.status_code, status.HTTP_201_CREATED)
        empty_id = res_empty.data["id"]

        # Deleting empty invoice succeeds with 200 OK
        res_del_empty = self.client.delete(f"/api/invoices/{empty_id}/", HTTP_X_BUSINESS_ID=str(self.biz.id))
        self.assertEqual(res_del_empty.status_code, status.HTTP_200_OK)
        self.assertFalse(Invoice.objects.filter(id=empty_id, is_active=True).exists())

        # 2. Create an invoice with items
        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-09-30",
                "items": [
                    {
                        "product": str(self.product.id),
                        "quantity": 2,
                        "unit_price": "700.00",
                    }
                ],
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)
        inv_id = res_inv.data["id"]

        # Deleting populated invoice is blocked with 403 Forbidden
        res_del_inv = self.client.delete(f"/api/invoices/{inv_id}/", HTTP_X_BUSINESS_ID=str(self.biz.id))
        self.assertEqual(res_del_inv.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Invoice.objects.filter(id=inv_id, is_active=True).exists())

    @staticmethod
    def _extract_pdf_text_bytes(pdf_bytes):
        import base64
        import re
        import zlib

        parts = [pdf_bytes]
        for match in re.finditer(rb"stream\r?\n(.*?)endstream", pdf_bytes, re.DOTALL):
            raw_stream = match.group(1).strip()
            for candidate in (
                raw_stream,
                base64.a85decode(raw_stream[:-2] if raw_stream.endswith(b"~>") else raw_stream),
            ):
                try:
                    parts.append(zlib.decompress(candidate))
                    break
                except zlib.error:
                    continue
        return b"\n".join(parts).decode("latin1", errors="ignore")

    def test_tax_master_crud_permissions_and_isolation(self):
        # 1. Owner creates multiple taxes including different rates for same tax name
        res_cgst = self.client.post(
            "/api/taxes/",
            {"name": "CGST", "rate": "2.50", "description": "Central GST 2.5%"},
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_cgst.status_code, status.HTTP_201_CREATED)
        cgst_id = res_cgst.data["id"]

        res_cgst_high = self.client.post(
            "/api/taxes/",
            {"name": "CGST", "rate": "9.00"},
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_cgst_high.status_code, status.HTTP_201_CREATED)

        # 2. Duplicate (case-insensitive name + same rate) rejected
        res_dup = self.client.post(
            "/api/taxes/",
            {"name": "cgst", "rate": "2.50"},
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_dup.status_code, status.HTTP_400_BAD_REQUEST)

        # 3. Invalid percentage rejected
        res_bad = self.client.post(
            "/api/taxes/",
            {"name": "IGST", "rate": "105.00"},
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_bad.status_code, status.HTTP_400_BAD_REQUEST)

        # 4. Staff member can read taxes but cannot create/edit/delete
        staff_user = User.objects.create_user(email="staff@test.com", name="Staff", password="password123")
        BusinessMember.objects.create(business=self.biz, user=staff_user, role=MemberRole.STAFF)
        staff_client = APIClient()
        staff_client.force_authenticate(user=staff_user)

        res_staff_list = staff_client.get("/api/taxes/?search=cgst", HTTP_X_BUSINESS_ID=str(self.biz.id))
        self.assertEqual(res_staff_list.status_code, status.HTTP_200_OK)
        self.assertEqual(res_staff_list.data["count"], 2)

        res_staff_post = staff_client.post(
            "/api/taxes/",
            {"name": "SGST", "rate": "2.50"},
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_staff_post.status_code, status.HTTP_403_FORBIDDEN)

        # 5. Another tenant cannot access Biz A's taxes
        other_user = User.objects.create_user(email="other@test.com", name="Other", password="password123")
        other_biz = Business.objects.create(name="Other Biz", owner=other_user, industry_type=IndustryType.GENERAL_RETAIL)
        BusinessMember.objects.create(business=other_biz, user=other_user, role=MemberRole.OWNER)
        other_client = APIClient()
        other_client.force_authenticate(user=other_user)

        res_other = other_client.get(f"/api/taxes/{cgst_id}/", HTTP_X_BUSINESS_ID=str(other_biz.id))
        self.assertEqual(res_other.status_code, status.HTTP_404_NOT_FOUND)

        # 6. Owner updates and soft-deletes tax
        res_patch = self.client.patch(
            f"/api/taxes/{cgst_id}/",
            {"rate": "3.00"},
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(res_patch.data["rate"], "3.00")

        res_del = self.client.delete(f"/api/taxes/{cgst_id}/", HTTP_X_BUSINESS_ID=str(self.biz.id))
        self.assertEqual(res_del.status_code, status.HTTP_200_OK)
        self.assertFalse(Tax.objects.get(id=cgst_id).is_active)

    def test_invoice_percentage_discount_and_saved_taxes_snapshot(self):
        cgst = Tax.objects.create(business=self.biz, name="CGST", rate=Decimal("2.50"))
        sgst = Tax.objects.create(business=self.biz, name="SGST", rate=Decimal("2.50"))

        res = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-10-01",
                "discount_type": DiscountType.PERCENTAGE,
                "discount_value": "10.00",
                "taxes": [
                    {"tax": str(cgst.id)},
                    {"tax": str(sgst.id)},
                ],
                "items": [
                    {
                        "product": str(self.product.id),
                        "quantity": 4,
                        "unit_price": "25.00",
                    }
                ],
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        inv_id = res.data["id"]

        self.assertEqual(res.data["subtotal"], "100.00")
        self.assertEqual(res.data["discount_type"], "PERCENTAGE")
        self.assertEqual(res.data["discount_value"], "10.00")
        self.assertEqual(res.data["discount_amount"], "10.00")
        self.assertEqual(res.data["taxable_amount"], "90.00")
        self.assertEqual(res.data["tax_amount"], "4.50")
        self.assertEqual(res.data["total_amount"], "94.50")
        self.assertEqual(len(res.data["taxes"]), 2)
        self.assertEqual(res.data["taxes"][0]["name"], "CGST")
        self.assertEqual(res.data["taxes"][0]["rate"], "2.50")
        self.assertEqual(res.data["taxes"][0]["amount"], "2.25")
        self.assertEqual(res.data["taxes"][1]["name"], "SGST")
        self.assertEqual(res.data["taxes"][1]["rate"], "2.50")
        self.assertEqual(res.data["taxes"][1]["amount"], "2.25")

        # Editing or deleting preset Tax must not alter existing invoice snapshot
        cgst.rate = Decimal("9.00")
        cgst.save(update_fields=["rate"])
        sgst.is_active = False
        sgst.save(update_fields=["is_active"])

        res_get = self.client.get(f"/api/invoices/{inv_id}/", HTTP_X_BUSINESS_ID=str(self.biz.id))
        self.assertEqual(res_get.status_code, status.HTTP_200_OK)
        self.assertEqual(res_get.data["tax_amount"], "4.50")
        self.assertEqual(res_get.data["taxes"][0]["rate"], "2.50")

    def test_invoice_flat_discount_custom_taxes_and_two_step_recalculation(self):
        # 1. Create header with flat discount and custom inline taxes before adding items
        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-10-02",
                "discount_type": DiscountType.FLAT,
                "discount_value": "20.00",
                "taxes": [
                    {"name": "IGST", "rate": "3.00"},
                    {"name": "CESS", "rate": "1.50"},
                ],
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)
        inv_id = res_inv.data["id"]
        self.assertEqual(res_inv.data["subtotal"], "0.00")
        self.assertEqual(res_inv.data["total_amount"], "0.00")
        self.assertEqual(len(res_inv.data["taxes"]), 2)

        # 2. Add first item (4 * 30 = 120; -20 = 100 taxable; 3% + 1.5% = 4.50; total = 104.50)
        res_item1 = self.client.post(
            "/api/invoice-items/",
            {
                "invoice": inv_id,
                "product": str(self.product.id),
                "quantity": 4,
                "unit_price": "30.00",
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_item1.status_code, status.HTTP_201_CREATED)

        res_get = self.client.get(f"/api/invoices/{inv_id}/", HTTP_X_BUSINESS_ID=str(self.biz.id))
        self.assertEqual(res_get.data["subtotal"], "120.00")
        self.assertEqual(res_get.data["discount_amount"], "20.00")
        self.assertEqual(res_get.data["taxable_amount"], "100.00")
        self.assertEqual(res_get.data["tax_amount"], "4.50")
        self.assertEqual(res_get.data["total_amount"], "104.50")

        # 3. Add second item (2 * 50 = 100 -> subtotal 220, taxable 200, tax 9.00, total 209.00)
        res_item2 = self.client.post(
            "/api/invoice-items/",
            {
                "invoice": inv_id,
                "product": str(self.product.id),
                "quantity": 2,
                "unit_price": "50.00",
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_item2.status_code, status.HTTP_201_CREATED)
        item2_id = res_item2.data["id"]

        res_get2 = self.client.get(f"/api/invoices/{inv_id}/", HTTP_X_BUSINESS_ID=str(self.biz.id))
        self.assertEqual(res_get2.data["subtotal"], "220.00")
        self.assertEqual(res_get2.data["tax_amount"], "9.00")
        self.assertEqual(res_get2.data["total_amount"], "209.00")

        # 4. Delete second item -> recalculates back to 104.50
        res_del_item = self.client.delete(
            f"/api/invoice-items/{item2_id}/",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_del_item.status_code, status.HTTP_204_NO_CONTENT)

        res_get3 = self.client.get(f"/api/invoices/{inv_id}/", HTTP_X_BUSINESS_ID=str(self.biz.id))
        self.assertEqual(res_get3.data["subtotal"], "120.00")
        self.assertEqual(res_get3.data["tax_amount"], "4.50")
        self.assertEqual(res_get3.data["total_amount"], "104.50")

    def test_invoice_patch_updates_discount_and_replaces_or_clears_taxes(self):
        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-10-03",
                "taxes": [{"name": "IGST", "rate": "5.00"}],
                "items": [
                    {
                        "product": str(self.product.id),
                        "quantity": 2,
                        "unit_price": "100.00",
                    }
                ],
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)
        inv_id = res_inv.data["id"]
        self.assertEqual(res_inv.data["total_amount"], "210.00")

        # Update discount + switch IGST 5% -> CGST 2.5% + SGST 2.5%
        res_patch = self.client.patch(
            f"/api/invoices/{inv_id}/",
            {
                "discount_type": DiscountType.PERCENTAGE,
                "discount_value": "25.00",
                "taxes": [
                    {"name": "CGST", "rate": "2.50"},
                    {"name": "SGST", "rate": "2.50"},
                ],
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(res_patch.data["discount_amount"], "50.00")
        self.assertEqual(res_patch.data["taxable_amount"], "150.00")
        self.assertEqual(res_patch.data["tax_amount"], "7.50")
        self.assertEqual(res_patch.data["total_amount"], "157.50")
        self.assertEqual([t["name"] for t in res_patch.data["taxes"]], ["CGST", "SGST"])

        # Clear all taxes
        res_clear = self.client.patch(
            f"/api/invoices/{inv_id}/",
            {"taxes": []},
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_clear.status_code, status.HTTP_200_OK)
        self.assertEqual(res_clear.data["taxes"], [])
        self.assertEqual(res_clear.data["tax_amount"], "0.00")
        self.assertEqual(res_clear.data["total_amount"], "150.00")

    def test_invoice_discount_and_tax_validations(self):
        # Percentage discount > 100
        res_pct = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-10-04",
                "discount_type": DiscountType.PERCENTAGE,
                "discount_value": "101.00",
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_pct.status_code, status.HTTP_400_BAD_REQUEST)

        # Flat discount > items subtotal
        res_flat = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-10-04",
                "discount_type": DiscountType.FLAT,
                "discount_value": "150.00",
                "items": [
                    {
                        "product": str(self.product.id),
                        "quantity": 1,
                        "unit_price": "100.00",
                    }
                ],
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_flat.status_code, status.HTTP_400_BAD_REQUEST)

        # Duplicate tax names on same invoice
        res_dup_tax = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-10-04",
                "taxes": [
                    {"name": "CGST", "rate": "2.50"},
                    {"name": "cgst", "rate": "3.00"},
                ],
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_dup_tax.status_code, status.HTTP_400_BAD_REQUEST)

        # Missing tax name/rate when no saved tax selected
        res_missing = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-10-04",
                "taxes": [{"name": "CGST"}],
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_missing.status_code, status.HTTP_400_BAD_REQUEST)

        # Cross-tenant saved tax rejected
        other_user = User.objects.create_user(email="taxowner@test.com", name="Tax Owner", password="password123")
        other_biz = Business.objects.create(name="Tax Biz", owner=other_user, industry_type=IndustryType.GENERAL_RETAIL)
        other_tax = Tax.objects.create(business=other_biz, name="VAT", rate=Decimal("5.00"))
        res_cross = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-10-04",
                "taxes": [{"tax": str(other_tax.id)}],
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_cross.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invoice_pdf_renders_clean_table_and_selected_taxes(self):
        res_inv = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-10-05",
                "discount_type": DiscountType.PERCENTAGE,
                "discount_value": "10.00",
                "taxes": [
                    {"name": "CGST", "rate": "2.50"},
                    {"name": "SGST", "rate": "2.50"},
                ],
                "items": [
                    {
                        "product": str(self.product.id),
                        "quantity": 4,
                        "unit_price": "20.00",
                    }
                ],
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)
        inv_id = res_inv.data["id"]

        res_pdf = self.client.get(
            f"/api/invoices/{inv_id}/pdf/",
            HTTP_ACCEPT="application/pdf",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_pdf.status_code, status.HTTP_200_OK)
        pdf_bytes = res_pdf.getvalue()
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))

        pdf_text = self._extract_pdf_text_bytes(pdf_bytes)
        self.assertIn("Product / Description", pdf_text)
        self.assertIn("Qty", pdf_text)
        self.assertIn("Price", pdf_text)
        self.assertIn("Total", pdf_text)
        # Item table no longer has Discount or Tax columns
        self.assertNotIn("(Discount) Tj", pdf_text)
        self.assertNotIn("(Tax) Tj", pdf_text)
        # Summary shows bill-level discount and each selected tax instead of generic Tax:
        self.assertIn("Subtotal:", pdf_text)
        self.assertIn("80.00", pdf_text)
        self.assertIn("Discount \\(10%\\):", pdf_text)
        self.assertIn("-8.00", pdf_text)
        self.assertIn("CGST \\(2.5%\\):", pdf_text)
        self.assertIn("SGST \\(2.5%\\):", pdf_text)
        self.assertIn("+1.80", pdf_text)
        self.assertNotIn("(Tax:) Tj", pdf_text)
        self.assertIn("Grand Total:", pdf_text)
        self.assertIn("75.60", pdf_text)

        # Also verify FLAT discount + IGST formatting on PDF
        res_inv_flat = self.client.post(
            "/api/invoices/",
            {
                "location": str(self.location.id),
                "customer": str(self.customer.id),
                "invoice_date": "2026-10-06",
                "discount_type": DiscountType.FLAT,
                "discount_value": "10.00",
                "taxes": [{"name": "IGST", "rate": "3.00"}],
                "items": [
                    {
                        "product": str(self.product.id),
                        "quantity": 1,
                        "unit_price": "110.00",
                    }
                ],
            },
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_inv_flat.status_code, status.HTTP_201_CREATED)
        res_pdf_flat = self.client.get(
            f"/api/invoices/{res_inv_flat.data['id']}/pdf/",
            HTTP_ACCEPT="application/pdf",
            HTTP_X_BUSINESS_ID=str(self.biz.id),
        )
        self.assertEqual(res_pdf_flat.status_code, status.HTTP_200_OK)
        flat_pdf_text = self._extract_pdf_text_bytes(res_pdf_flat.getvalue())
        self.assertIn("(Discount:) Tj", flat_pdf_text)
        self.assertIn("-10.00", flat_pdf_text)
        self.assertIn("IGST \\(3%\\):", flat_pdf_text)
        self.assertIn("+3.00", flat_pdf_text)
        self.assertIn("103.00", flat_pdf_text)




