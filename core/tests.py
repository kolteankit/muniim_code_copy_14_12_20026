from decimal import Decimal
from datetime import date
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from accounts.models import User
from catalog.models import Category, Unit, Product
from partners.models import Customer, Supplier
from purchases.models import Purchase, PurchaseItem
from sales.models import Invoice, InvoiceItem
from inventory.models import StockTransaction
from inventory.services import record_stock_movement


class MultiUserDataIsolationTests(TestCase):
    """
    Comprehensive multi-user isolation test suite.
    Verifies that User A and User B operate with 100% data isolation across:
    1. Catalog (Category, Unit, Product)
    2. Partners (Customer, Supplier)
    3. Inventory (Current Stock, Low Stock, Stock History, Stock In/Out, Stock Adjustment)
    4. Purchases (Purchase, PurchaseItem, PDF)
    5. Sales (Invoice, InvoiceItem, PDF)
    6. Reports & Dashboard (Dashboard Summary, Today Sales, Monthly Sales, Top Selling, Stock Report, Recent Invoices)
    7. Foreign Key Ownership Validation & Anti-ID-Enumeration
    """

    def setUp(self):
        # Create two distinct users
        self.user_a = User.objects.create_user(
            email="user_a@example.com",
            name="User Alpha",
            password="password123"
        )
        self.user_b = User.objects.create_user(
            email="user_b@example.com",
            name="User Beta",
            password="password123"
        )

        # Clients authenticated as User A and User B
        self.client_a = APIClient()
        self.client_a.force_authenticate(user=self.user_a)

        self.client_b = APIClient()
        self.client_b.force_authenticate(user=self.user_b)

        # Base catalog for User A
        self.cat_a = Category.objects.create(name="A-Category", created_by=self.user_a)
        self.unit_a = Unit.objects.create(name="A-Piece", symbol="APCS", created_by=self.user_a)
        self.prod_a1 = Product.objects.create(
            name="A-Laptop",
            sku="SKU-A1",
            category=self.cat_a,
            unit=self.unit_a,
            purchase_price=Decimal("500.00"),
            selling_price=Decimal("750.00"),
            current_stock=20,
            reorder_level=5,
            created_by=self.user_a
        )
        self.prod_a2 = Product.objects.create(
            name="A-Mouse",
            sku="SKU-A2",
            category=self.cat_a,
            unit=self.unit_a,
            purchase_price=Decimal("20.00"),
            selling_price=Decimal("40.00"),
            current_stock=3,
            reorder_level=10,  # Low stock
            created_by=self.user_a
        )

        # Base catalog for User B
        self.cat_b = Category.objects.create(name="B-Category", created_by=self.user_b)
        self.unit_b = Unit.objects.create(name="B-Piece", symbol="BPCS", created_by=self.user_b)
        self.prod_b1 = Product.objects.create(
            name="B-Phone",
            sku="SKU-B1",
            category=self.cat_b,
            unit=self.unit_b,
            purchase_price=Decimal("300.00"),
            selling_price=Decimal("450.00"),
            current_stock=15,
            reorder_level=2,
            created_by=self.user_b
        )

        # Partners for User A
        self.cust_a = Customer.objects.create(
            name="A-Customer",
            email="cust_a@example.com",
            phone="1111111111",
            gst_number="11AAAAA1111A1Z1",
            address="Addr A",
            city="City A",
            state="State A",
            pincode="111111",
            customer_code="CUST-A1",
            created_by=self.user_a
        )
        self.supp_a = Supplier.objects.create(
            name="A-Supplier",
            email="supp_a@example.com",
            phone="2222222222",
            gst_number="22AAAAA2222A1Z2",
            address="Addr A",
            city="City A",
            state="State A",
            pincode="111111",
            supplier_code="SUPP-A1",
            created_by=self.user_a
        )

        # Partners for User B
        self.cust_b = Customer.objects.create(
            name="B-Customer",
            email="cust_b@example.com",
            phone="3333333333",
            gst_number="33BBBBB3333B1Z3",
            address="Addr B",
            city="City B",
            state="State B",
            pincode="222222",
            customer_code="CUST-B1",
            created_by=self.user_b
        )
        self.supp_b = Supplier.objects.create(
            name="B-Supplier",
            email="supp_b@example.com",
            phone="4444444444",
            gst_number="44BBBBB4444B1Z4",
            address="Addr B",
            city="City B",
            state="State B",
            pincode="222222",
            supplier_code="SUPP-B1",
            created_by=self.user_b
        )

    # ==========================================
    # 1. CATALOG ISOLATION TESTS
    # ==========================================

    def test_catalog_list_isolation(self):
        # User A list
        res_a = self.client_a.get("/api/catalog/products/")
        self.assertEqual(res_a.status_code, status.HTTP_200_OK)
        ids_a = [p["id"] for p in res_a.data["results"]]
        self.assertIn(self.prod_a1.id, ids_a)
        self.assertIn(self.prod_a2.id, ids_a)
        self.assertNotIn(self.prod_b1.id, ids_a)

        # User B list
        res_b = self.client_b.get("/api/catalog/products/")
        self.assertEqual(res_b.status_code, status.HTTP_200_OK)
        ids_b = [p["id"] for p in res_b.data["results"]]
        self.assertIn(self.prod_b1.id, ids_b)
        self.assertNotIn(self.prod_a1.id, ids_b)

    def test_catalog_retrieve_cross_user_returns_404(self):
        # User B tries to retrieve User A's product, category, unit
        res_prod = self.client_b.get(f"/api/catalog/products/{self.prod_a1.id}/")
        self.assertEqual(res_prod.status_code, status.HTTP_404_NOT_FOUND)

        res_cat = self.client_b.get(f"/api/catalog/categories/{self.cat_a.id}/")
        self.assertEqual(res_cat.status_code, status.HTTP_404_NOT_FOUND)

        res_unit = self.client_b.get(f"/api/catalog/units/{self.unit_a.id}/")
        self.assertEqual(res_unit.status_code, status.HTTP_404_NOT_FOUND)

    def test_catalog_update_and_delete_cross_user_returns_404(self):
        # User B tries to modify User A's product
        res_put = self.client_b.put(f"/api/catalog/products/{self.prod_a1.id}/", {
            "name": "Hacked Product",
            "sku": "HACK-01",
            "category": self.cat_b.id,
            "unit": self.unit_b.id,
            "purchase_price": 10,
            "selling_price": 20
        })
        self.assertEqual(res_put.status_code, status.HTTP_404_NOT_FOUND)

        res_patch = self.client_b.patch(f"/api/catalog/products/{self.prod_a1.id}/", {
            "name": "Hacked Product"
        })
        self.assertEqual(res_patch.status_code, status.HTTP_404_NOT_FOUND)

        res_del = self.client_b.delete(f"/api/catalog/products/{self.prod_a1.id}/")
        self.assertEqual(res_del.status_code, status.HTTP_404_NOT_FOUND)

    def test_catalog_foreign_key_ownership_validation(self):
        # User B tries to create product referencing User A's category
        res1 = self.client_b.post("/api/catalog/products/", {
            "name": "Cross Product",
            "sku": "CROSS-01",
            "category": self.cat_a.id,  # User A's category
            "unit": self.unit_b.id,
            "purchase_price": 100,
            "selling_price": 150
        })
        self.assertEqual(res1.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("category", str(res1.data))

        # User B tries to create product referencing User A's unit
        res2 = self.client_b.post("/api/catalog/products/", {
            "name": "Cross Product 2",
            "sku": "CROSS-02",
            "category": self.cat_b.id,
            "unit": self.unit_a.id,  # User A's unit
            "purchase_price": 100,
            "selling_price": 150
        })
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("unit", str(res2.data))

    # ==========================================
    # 2. PARTNERS ISOLATION TESTS
    # ==========================================

    def test_customer_and_supplier_list_and_search_isolation(self):
        # Customer List
        res_a = self.client_a.get("/api/customers/")
        self.assertEqual(res_a.status_code, status.HTTP_200_OK)
        cust_ids_a = [c["id"] for c in res_a.data["results"]]
        self.assertIn(self.cust_a.id, cust_ids_a)
        self.assertNotIn(self.cust_b.id, cust_ids_a)

        # Supplier Search User B for User A's supplier code
        res_search = self.client_b.get("/api/suppliers/?search=SUPP-A1")
        self.assertEqual(res_search.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_search.data["results"]), 0)

    def test_partner_detail_cross_user_returns_404(self):
        # User B attempts GET, PUT, PATCH, DELETE on User A's customer
        res_get = self.client_b.get(f"/api/customers/{self.cust_a.id}/")
        self.assertEqual(res_get.status_code, status.HTTP_404_NOT_FOUND)

        res_put = self.client_b.put(f"/api/customers/{self.cust_a.id}/", {
            "name": "Hacked Customer",
            "email": "hacked@example.com",
            "phone": "9999999999",
            "gst_number": "99AAAAA9999A1Z9",
            "address": "Hacked",
            "city": "Hacked",
            "state": "Hacked",
            "pincode": "999999",
            "customer_code": "HACK-C1"
        })
        self.assertEqual(res_put.status_code, status.HTTP_404_NOT_FOUND)

        res_patch = self.client_b.patch(f"/api/customers/{self.cust_a.id}/", {
            "name": "Hacked Customer"
        })
        self.assertEqual(res_patch.status_code, status.HTTP_404_NOT_FOUND)

        res_del = self.client_b.delete(f"/api/customers/{self.cust_a.id}/")
        self.assertEqual(res_del.status_code, status.HTTP_404_NOT_FOUND)

        # Same for Supplier
        res_supp_get = self.client_b.get(f"/api/suppliers/{self.supp_a.id}/")
        self.assertEqual(res_supp_get.status_code, status.HTTP_404_NOT_FOUND)

        res_supp_del = self.client_b.delete(f"/api/suppliers/{self.supp_a.id}/")
        self.assertEqual(res_supp_del.status_code, status.HTTP_404_NOT_FOUND)

    # ==========================================
    # 3. INVENTORY ISOLATION TESTS
    # ==========================================

    def test_current_stock_and_low_stock_isolation(self):
        # Current Stock
        res_curr_a = self.client_a.get("/api/inventory/current-stock/")
        self.assertEqual(res_curr_a.status_code, status.HTTP_200_OK)
        curr_ids_a = [p["id"] for p in res_curr_a.data["data"]]
        self.assertIn(self.prod_a1.id, curr_ids_a)
        self.assertNotIn(self.prod_b1.id, curr_ids_a)

        res_curr_b = self.client_b.get("/api/inventory/current-stock/")
        curr_ids_b = [p["id"] for p in res_curr_b.data["data"]]
        self.assertIn(self.prod_b1.id, curr_ids_b)
        self.assertNotIn(self.prod_a1.id, curr_ids_b)

        # Low Stock (prod_a2 is low stock, prod_b1 is not)
        res_low_a = self.client_a.get("/api/inventory/low-stock/")
        self.assertEqual(res_low_a.status_code, status.HTTP_200_OK)
        low_ids_a = [p["id"] for p in res_low_a.data["results"]]
        self.assertIn(self.prod_a2.id, low_ids_a)
        self.assertNotIn(self.prod_b1.id, low_ids_a)

    def test_stock_in_out_and_adjustment_cross_user_rejection(self):
        # User B attempts stock-in on User A's product
        res_in = self.client_b.post("/api/inventory/stock-in/", {
            "product_id": self.prod_a1.id,
            "quantity": 10
        })
        self.assertEqual(res_in.status_code, status.HTTP_400_BAD_REQUEST)

        # User B attempts stock-out on User A's product
        res_out = self.client_b.post("/api/inventory/stock-out/", {
            "product_id": self.prod_a1.id,
            "quantity": 5
        })
        self.assertEqual(res_out.status_code, status.HTTP_400_BAD_REQUEST)

        # User B attempts stock-adjustment on User A's product
        res_adj = self.client_b.post("/api/inventory/stock-adjustment/", {
            "product_id": self.prod_a1.id,
            "new_stock": 100
        })
        self.assertIn(res_adj.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_404_NOT_FOUND])

        # Verify User A's product stock remained untouched
        self.prod_a1.refresh_from_db()
        self.assertEqual(self.prod_a1.current_stock, 20)

    def test_stock_history_isolation(self):
        # Create a transaction for User A and one for User B
        record_stock_movement(
            product_id=self.prod_a1.id,
            quantity=5,
            transaction_type="IN",
            reference_type="adjustment",
            reference_id=0,
            user=self.user_a,
            remarks="User A restock"
        )
        record_stock_movement(
            product_id=self.prod_b1.id,
            quantity=3,
            transaction_type="IN",
            reference_type="adjustment",
            reference_id=0,
            user=self.user_b,
            remarks="User B restock"
        )

        res_hist_a = self.client_a.get("/api/inventory/history/")
        self.assertEqual(res_hist_a.status_code, status.HTTP_200_OK)
        prod_names_a = [t["product_name"] for t in res_hist_a.data["results"]]
        self.assertIn("A-Laptop", prod_names_a)
        self.assertNotIn("B-Phone", prod_names_a)

        # User B querying history with User A's product_id returns empty
        res_hist_b = self.client_b.get(f"/api/inventory/history/?product_id={self.prod_a1.id}")
        self.assertEqual(res_hist_b.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_hist_b.data["results"]), 0)

    # ==========================================
    # 4. PURCHASES ISOLATION TESTS
    # ==========================================

    def test_purchase_and_purchase_items_isolation(self):
        # Create purchase for User A via API
        res_create_a = self.client_a.post("/api/purchases/", {
            "supplier": self.supp_a.id,
            "purchase_number": "PO-A-100",
            "purchase_date": str(date.today()),
            "remarks": "Order A"
        })
        self.assertEqual(res_create_a.status_code, status.HTTP_201_CREATED)
        po_a_id = res_create_a.data["id"]

        # Add item to User A's purchase
        res_item_a = self.client_a.post("/api/purchase-items/", {
            "purchase": po_a_id,
            "product": self.prod_a1.id,
            "quantity": 10,
            "unit_price": Decimal("500.00"),
            "subtotal": Decimal("5000.00")
        })
        self.assertEqual(res_item_a.status_code, status.HTTP_201_CREATED)
        po_item_a_id = res_item_a.data["id"]

        # User B list purchases -> does NOT contain PO-A-100
        res_list_b = self.client_b.get("/api/purchases/")
        po_ids_b = [p["id"] for p in res_list_b.data["results"]]
        self.assertNotIn(po_a_id, po_ids_b)

        # User B detail purchase -> 404
        res_detail_b = self.client_b.get(f"/api/purchases/{po_a_id}/")
        self.assertEqual(res_detail_b.status_code, status.HTTP_404_NOT_FOUND)

        # User B purchase PDF -> 404
        res_pdf_b = self.client_b.get(f"/api/purchases/{po_a_id}/pdf/")
        self.assertEqual(res_pdf_b.status_code, status.HTTP_404_NOT_FOUND)

        # User B list purchase items -> does NOT contain item
        res_items_b = self.client_b.get(f"/api/purchase-items/?purchase_id={po_a_id}")
        self.assertEqual(len(res_items_b.data["results"]), 0)

        # User B detail purchase item -> 404
        res_item_detail_b = self.client_b.get(f"/api/purchase-items/{po_item_a_id}/")
        self.assertEqual(res_item_detail_b.status_code, status.HTTP_404_NOT_FOUND)

    def test_purchase_fk_cross_user_rejection(self):
        # User B tries to create purchase with User A's supplier
        res1 = self.client_b.post("/api/purchases/", {
            "supplier": self.supp_a.id,
            "purchase_number": "PO-B-CROSS",
            "purchase_date": str(date.today())
        })
        self.assertEqual(res1.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("supplier", str(res1.data))

        # Create valid purchase for User B
        res_po_b = self.client_b.post("/api/purchases/", {
            "supplier": self.supp_b.id,
            "purchase_number": "PO-B-VALID",
            "purchase_date": str(date.today())
        })
        po_b_id = res_po_b.data["id"]

        # User B tries to add item referencing User A's product
        res2 = self.client_b.post("/api/purchase-items/", {
            "purchase": po_b_id,
            "product": self.prod_a1.id,  # User A's product
            "quantity": 5,
            "unit_price": Decimal("500.00"),
            "subtotal": Decimal("2500.00")
        })
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("product", str(res2.data))

        # User B tries to add item referencing User A's purchase
        res3 = self.client_b.post("/api/purchase-items/", {
            "purchase": 99999,  # Non-existent or other user
            "product": self.prod_b1.id,
            "quantity": 5,
            "unit_price": Decimal("300.00"),
            "subtotal": Decimal("1500.00")
        })
        self.assertEqual(res3.status_code, status.HTTP_400_BAD_REQUEST)

    # ==========================================
    # 5. SALES ISOLATION TESTS
    # ==========================================

    def test_invoice_and_invoice_items_isolation(self):
        # Create invoice for User A
        res_inv_a = self.client_a.post("/api/invoices/", {
            "customer": self.cust_a.id,
            "invoice_number": "INV-A-100",
            "invoice_date": str(date.today()),
            "remarks": "Sale A"
        })
        self.assertEqual(res_inv_a.status_code, status.HTTP_201_CREATED)
        inv_a_id = res_inv_a.data["id"]

        # Add invoice item for User A
        res_item_a = self.client_a.post("/api/invoice-items/", {
            "invoice": inv_a_id,
            "product": self.prod_a1.id,
            "quantity": 2,
            "unit_price": Decimal("750.00"),
            "subtotal": Decimal("1500.00")
        })
        self.assertEqual(res_item_a.status_code, status.HTTP_201_CREATED)
        inv_item_a_id = res_item_a.data["id"]

        # User B list invoices -> does NOT contain INV-A-100
        res_list_b = self.client_b.get("/api/invoices/")
        inv_ids_b = [i["id"] for i in res_list_b.data["results"]]
        self.assertNotIn(inv_a_id, inv_ids_b)

        # User B retrieve invoice -> 404
        res_get_b = self.client_b.get(f"/api/invoices/{inv_a_id}/")
        self.assertEqual(res_get_b.status_code, status.HTTP_404_NOT_FOUND)

        # User B invoice PDF -> 404
        res_pdf_b = self.client_b.get(f"/api/invoices/{inv_a_id}/pdf/")
        self.assertEqual(res_pdf_b.status_code, status.HTTP_404_NOT_FOUND)

        # User B retrieve invoice item -> 404
        res_item_get_b = self.client_b.get(f"/api/invoice-items/{inv_item_a_id}/")
        self.assertEqual(res_item_get_b.status_code, status.HTTP_404_NOT_FOUND)

    def test_invoice_fk_cross_user_rejection(self):
        # User B tries to create invoice with User A's customer
        res1 = self.client_b.post("/api/invoices/", {
            "customer": self.cust_a.id,
            "invoice_number": "INV-B-CROSS",
            "invoice_date": str(date.today())
        })
        self.assertEqual(res1.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("customer", str(res1.data))

        # Create valid invoice for User B
        res_inv_b = self.client_b.post("/api/invoices/", {
            "customer": self.cust_b.id,
            "invoice_number": "INV-B-VALID",
            "invoice_date": str(date.today())
        })
        inv_b_id = res_inv_b.data["id"]

        # User B tries to add item referencing User A's product
        res2 = self.client_b.post("/api/invoice-items/", {
            "invoice": inv_b_id,
            "product": self.prod_a1.id,  # User A's product
            "quantity": 1,
            "unit_price": Decimal("750.00"),
            "subtotal": Decimal("750.00")
        })
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("product", str(res2.data))

    # ==========================================
    # 6. REPORTS & DASHBOARD ISOLATION TESTS
    # ==========================================

    def test_reports_and_dashboard_summary_isolation(self):
        # Setup specific sales data:
        # User A: 2 invoices, total $1200
        inv_a1 = Invoice.objects.create(
            invoice_number="INV-RPT-A1",
            customer=self.cust_a,
            invoice_date=date.today(),
            total_amount=Decimal("1000.00"),
            created_by=self.user_a
        )
        InvoiceItem.objects.create(
            invoice=inv_a1,
            product=self.prod_a1,
            quantity=2,
            unit_price=Decimal("500.00"),
            subtotal=Decimal("1000.00"),
            created_by=self.user_a
        )

        inv_a2 = Invoice.objects.create(
            invoice_number="INV-RPT-A2",
            customer=self.cust_a,
            invoice_date=date.today(),
            total_amount=Decimal("200.00"),
            created_by=self.user_a
        )
        InvoiceItem.objects.create(
            invoice=inv_a2,
            product=self.prod_a2,
            quantity=5,
            unit_price=Decimal("40.00"),
            subtotal=Decimal("200.00"),
            created_by=self.user_a
        )

        # User B: 1 invoice, total $450
        inv_b1 = Invoice.objects.create(
            invoice_number="INV-RPT-B1",
            customer=self.cust_b,
            invoice_date=date.today(),
            total_amount=Decimal("450.00"),
            created_by=self.user_b
        )
        InvoiceItem.objects.create(
            invoice=inv_b1,
            product=self.prod_b1,
            quantity=1,
            unit_price=Decimal("450.00"),
            subtotal=Decimal("450.00"),
            created_by=self.user_b
        )

        # Test Dashboard Summary
        dash_a = self.client_a.get("/api/reports/dashboard-summary/")
        self.assertEqual(dash_a.status_code, status.HTTP_200_OK)
        self.assertEqual(dash_a.data["total_sales"], Decimal("1200.00"))
        self.assertEqual(dash_a.data["total_invoices"], 2)
        self.assertEqual(dash_a.data["total_products"], 2)
        self.assertEqual(dash_a.data["low_stock_products"], 1)  # prod_a2 is low stock

        dash_b = self.client_b.get("/api/reports/dashboard-summary/")
        self.assertEqual(dash_b.status_code, status.HTTP_200_OK)
        self.assertEqual(dash_b.data["total_sales"], Decimal("450.00"))
        self.assertEqual(dash_b.data["total_invoices"], 1)
        self.assertEqual(dash_b.data["total_products"], 1)
        self.assertEqual(dash_b.data["low_stock_products"], 0)

        # Test Today's Sales Report
        today_a = self.client_a.get("/api/reports/today-sales/")
        self.assertEqual(today_a.status_code, status.HTTP_200_OK)
        self.assertEqual(today_a.data["total_sales"], Decimal("1200.00"))
        self.assertEqual(today_a.data["total_invoices"], 2)

        today_b = self.client_b.get("/api/reports/today-sales/")
        self.assertEqual(today_b.status_code, status.HTTP_200_OK)
        self.assertEqual(today_b.data["total_sales"], Decimal("450.00"))
        self.assertEqual(today_b.data["total_invoices"], 1)

        # Test Top Selling Products Report
        top_a = self.client_a.get("/api/reports/top-selling-products/")
        self.assertEqual(top_a.status_code, status.HTTP_200_OK)
        prod_names_a = [p["product__name"] for p in top_a.data["products"]]
        self.assertIn("A-Mouse", prod_names_a)
        self.assertNotIn("B-Phone", prod_names_a)

        # Test Stock Report
        stock_a = self.client_a.get("/api/reports/stock-report/")
        self.assertEqual(stock_a.status_code, status.HTTP_200_OK)
        self.assertEqual(stock_a.data["total_products"], 2)

        stock_b = self.client_b.get("/api/reports/stock-report/")
        self.assertEqual(stock_b.status_code, status.HTTP_200_OK)
        self.assertEqual(stock_b.data["total_products"], 1)

        # Test Recent Invoices Report
        recent_a = self.client_a.get("/api/reports/recent-invoices/")
        self.assertEqual(recent_a.status_code, status.HTTP_200_OK)
        inv_nums_a = [i["invoice_number"] for i in recent_a.data["invoices"]]
        self.assertIn("INV-RPT-A1", inv_nums_a)
        self.assertNotIn("INV-RPT-B1", inv_nums_a)
