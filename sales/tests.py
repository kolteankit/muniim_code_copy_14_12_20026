from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from accounts.models import User
from tenants.models import Business, BusinessMember, Location, MemberRole, IndustryType
from catalog.models import Category, Unit, Product
from partners.models import Customer
from sales.models import Invoice, InvoiceItem, SaleStatus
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




