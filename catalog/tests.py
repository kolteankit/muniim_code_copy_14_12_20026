from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from accounts.models import User
from tenants.models import Business, BusinessMember, MemberRole, IndustryType, Location
from catalog.models import Category, Unit, Product
from inventory.models import StockBalance


class CatalogMultiTenantTests(TestCase):
    def setUp(self):
        # Users
        self.user_a = User.objects.create_user(email="user_a@test.com", name="User A", password="password123")
        self.user_b = User.objects.create_user(email="user_b@test.com", name="User B", password="password123")

        # Businesses
        self.biz_a = Business.objects.create(name="Biz A", owner=self.user_a, industry_type=IndustryType.GENERAL_RETAIL)
        BusinessMember.objects.create(business=self.biz_a, user=self.user_a, role=MemberRole.OWNER)

        self.biz_b = Business.objects.create(name="Biz B", owner=self.user_b, industry_type=IndustryType.GENERAL_RETAIL)
        BusinessMember.objects.create(business=self.biz_b, user=self.user_b, role=MemberRole.OWNER)

        # Clients
        self.client_a = APIClient()
        self.client_a.force_authenticate(user=self.user_a)

        self.client_b = APIClient()
        self.client_b.force_authenticate(user=self.user_b)

    def test_create_category_with_business_header(self):
        resp = self.client_a.post(
            "/api/catalog/categories/",
            {"name": "Electronics"},
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["name"], "Electronics")

    def test_duplicate_category_name_in_same_business_rejected(self):
        self.client_a.post(
            "/api/catalog/categories/",
            {"name": "Groceries"},
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        second = self.client_a.post(
            "/api/catalog/categories/",
            {"name": "Groceries"},
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)

    def test_same_category_name_in_different_business_allowed(self):
        res_a = self.client_a.post(
            "/api/catalog/categories/",
            {"name": "Groceries"},
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_a.status_code, status.HTTP_201_CREATED)

        res_b = self.client_b.post(
            "/api/catalog/categories/",
            {"name": "Groceries"},
            HTTP_X_BUSINESS_ID=str(self.biz_b.id),
        )
        self.assertEqual(res_b.status_code, status.HTTP_201_CREATED)

    def test_product_creation_and_isolation(self):
        cat_a = Category.objects.create(business=self.biz_a, name="Hardware")
        unit_a = Unit.objects.create(business=self.biz_a, name="Piece", short_name="PCS")

        resp = self.client_a.post(
            "/api/catalog/products/",
            {
                "name": "Hammer",
                "sku": "HAM-001",
                "category": str(cat_a.id),
                "unit": str(unit_a.id),
                "purchase_price": "50.00",
                "selling_price": "75.00",
                "reorder_level": 5,
            },
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        prod_id = resp.data["id"]

        # Biz B listing should not contain HAM-001
        res_b = self.client_b.get("/api/catalog/products/", HTTP_X_BUSINESS_ID=str(self.biz_b.id))
        self.assertEqual(res_b.status_code, status.HTTP_200_OK)
        ids = [p["id"] for p in res_b.data["results"]]
        self.assertNotIn(prod_id, ids)

        # Biz B trying to access Biz A product directly -> 404
        res_detail_b = self.client_b.get(f"/api/catalog/products/{prod_id}/", HTTP_X_BUSINESS_ID=str(self.biz_b.id))
        self.assertEqual(res_detail_b.status_code, status.HTTP_404_NOT_FOUND)

    def test_cross_tenant_foreign_key_validation(self):
        cat_a = Category.objects.create(business=self.biz_a, name="Tools")
        unit_b = Unit.objects.create(business=self.biz_b, name="Box", short_name="BOX")

        # Biz B tries to use Biz A's category
        resp = self.client_b.post(
            "/api/catalog/products/",
            {
                "name": "Wrench",
                "sku": "WRN-001",
                "category": str(cat_a.id),
                "unit": str(unit_b.id),
                "purchase_price": "20.00",
                "selling_price": "30.00",
            },
            HTTP_X_BUSINESS_ID=str(self.biz_b.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("category", str(resp.data).lower())

    def test_product_dynamic_attributes_for_different_industries(self):
        cat_apparel = Category.objects.create(business=self.biz_a, name="Apparel")
        unit_pcs = Unit.objects.create(business=self.biz_a, name="Piece", short_name="PCS")

        # 1. Create Apparel product with size, color, fit attributes
        apparel_payload = {
            "name": "Men Slim Fit Jeans",
            "sku": "JNS-SLIM-01",
            "category": str(cat_apparel.id),
            "unit": str(unit_pcs.id),
            "purchase_price": "800.00",
            "selling_price": "1499.00",
            "attributes": {
                "size": "32",
                "color": "Dark Blue",
                "fit": "Slim",
                "gender": "Men",
            },
        }
        resp = self.client_a.post(
            "/api/catalog/products/",
            apparel_payload,
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["attributes"]["size"], "32")
        self.assertEqual(resp.data["attributes"]["color"], "Dark Blue")

        prod_id = resp.data["id"]

        # 2. Update attributes
        resp_patch = self.client_a.patch(
            f"/api/catalog/products/{prod_id}/",
            {"attributes": {"size": "32", "color": "Dark Blue", "fit": "Slim", "gender": "Men", "season": "Summer 2026"}},
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(resp_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_patch.data["attributes"]["season"], "Summer 2026")

    def test_product_current_stock_read_only_and_multi_location(self):
        cat = Category.objects.create(business=self.biz_a, name="Beverages")
        unit = Unit.objects.create(business=self.biz_a, name="Bottle", short_name="BTL")
        loc1 = Location.objects.create(business=self.biz_a, name="Store Front")
        loc2 = Location.objects.create(business=self.biz_a, name="Warehouse")

        # 1. Create product via API - current_stock is read-only and initially 0
        create_resp = self.client_a.post(
            "/api/catalog/products/",
            {
                "name": "Orange Juice",
                "sku": "OJ-001",
                "category": str(cat.id),
                "unit": str(unit.id),
                "purchase_price": "20.00",
                "selling_price": "35.00",
                "reorder_level": 10,
                "current_stock": 999,  # Should be ignored
                "is_low_stock": False,  # Should be ignored
            },
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        prod_id = create_resp.data["id"]
        self.assertEqual(create_resp.data["current_stock"], 0)
        self.assertEqual(create_resp.data["is_low_stock"], True)
        self.assertEqual(create_resp.data["stock_status"], "OUT_OF_STOCK")

        # 2. Add stock balances across two locations (total = 50, reorder = 10)
        prod = Product.objects.get(id=prod_id)
        StockBalance.objects.create(business=self.biz_a, location=loc1, product=prod, quantity=15)
        StockBalance.objects.create(business=self.biz_a, location=loc2, product=prod, quantity=35)

        # 3. Model property returns total stock and alert status
        self.assertEqual(prod.current_stock, 50)
        self.assertEqual(prod.is_low_stock, False)
        self.assertEqual(prod.stock_status, "IN_STOCK")

        # 4. Detail API returns aggregate current_stock and alerts
        detail_resp = self.client_a.get(f"/api/catalog/products/{prod_id}/", HTTP_X_BUSINESS_ID=str(self.biz_a.id))
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_resp.data["current_stock"], 50)
        self.assertEqual(detail_resp.data["is_low_stock"], False)
        self.assertEqual(detail_resp.data["stock_status"], "IN_STOCK")

        # 5. List API without location returns aggregate current_stock
        list_resp = self.client_a.get("/api/catalog/products/", HTTP_X_BUSINESS_ID=str(self.biz_a.id))
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        item = next(p for p in list_resp.data["results"] if p["id"] == prod_id)
        self.assertEqual(item["current_stock"], 50)
        self.assertEqual(item["is_low_stock"], False)

        # 6. List API filtered by location returns location-specific current_stock
        loc1_resp = self.client_a.get(
            f"/api/catalog/products/?location_id={loc1.id}",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(loc1_resp.status_code, status.HTTP_200_OK)
        loc1_item = next(p for p in loc1_resp.data["results"] if p["id"] == prod_id)
        self.assertEqual(loc1_item["current_stock"], 15)

        loc2_resp = self.client_a.get(
            f"/api/catalog/products/?location_id={loc2.id}",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(loc2_resp.status_code, status.HTTP_200_OK)
        loc2_item = next(p for p in loc2_resp.data["results"] if p["id"] == prod_id)
        self.assertEqual(loc2_item["current_stock"], 35)

        # 7. Create a second product that has low stock (stock = 3, reorder = 10)
        low_prod = Product.objects.create(
            business=self.biz_a,
            category=cat,
            unit=unit,
            name="Apple Juice",
            sku="AJ-001",
            purchase_price="25.00",
            selling_price="40.00",
            reorder_level=10,
        )
        StockBalance.objects.create(business=self.biz_a, location=loc1, product=low_prod, quantity=3)
        self.assertEqual(low_prod.is_low_stock, True)
        self.assertEqual(low_prod.stock_status, "LOW_STOCK")

        # 8. Test is_low_stock=true query filter
        low_filter_resp = self.client_a.get("/api/catalog/products/?is_low_stock=true", HTTP_X_BUSINESS_ID=str(self.biz_a.id))
        self.assertEqual(low_filter_resp.status_code, status.HTTP_200_OK)
        low_ids = [p["id"] for p in low_filter_resp.data["results"]]
        self.assertIn(str(low_prod.id), low_ids)
        self.assertNotIn(str(prod.id), low_ids)

        # 9. Test is_low_stock=false query filter
        ok_filter_resp = self.client_a.get("/api/catalog/products/?is_low_stock=false", HTTP_X_BUSINESS_ID=str(self.biz_a.id))
        self.assertEqual(ok_filter_resp.status_code, status.HTTP_200_OK)
        ok_ids = [p["id"] for p in ok_filter_resp.data["results"]]
        self.assertIn(str(prod.id), ok_ids)
        self.assertNotIn(str(low_prod.id), ok_ids)

        # 10. Updating product cannot overwrite current_stock or alert flags
        patch_resp = self.client_a.patch(
            f"/api/catalog/products/{prod_id}/",
            {"current_stock": 1000, "is_low_stock": True, "name": "Orange Juice Premium"},
            format="json",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["name"], "Orange Juice Premium")
        self.assertEqual(patch_resp.data["current_stock"], 50)
        self.assertEqual(patch_resp.data["is_low_stock"], False)

    def test_product_deletion_clears_current_stock_and_inventory(self):
        from inventory.models import Batch, StockBalance
        loc = Location.objects.create(business=self.biz_a, name="Main Warehouse", is_default=True)
        cat = Category.objects.create(business=self.biz_a, name="Beverages")
        unit = Unit.objects.create(business=self.biz_a, name="Bottle", short_name="BTL")

        # 1. Create product via API
        create_resp = self.client_a.post(
            "/api/catalog/products/",
            {
                "category": str(cat.id),
                "unit": str(unit.id),
                "name": "Mango Shake",
                "sku": "MNG-001",
                "purchase_price": "30.00",
                "selling_price": "60.00",
                "reorder_level": 10,
            },
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        prod_id = create_resp.data["id"]
        prod = Product.objects.get(id=prod_id)

        # 2. Add stock and batch
        import datetime
        StockBalance.objects.create(business=self.biz_a, location=loc, product=prod, quantity=50)
        batch = Batch.objects.create(
            business=self.biz_a,
            location=loc,
            product=prod,
            batch_number="B-MNG-1",
            expiry_date=datetime.date.today() + datetime.timedelta(days=90),
            purchase_price="30.00",
            selling_price="60.00",
            initial_quantity=50,
            current_quantity=50,
        )

        # 3. Verify stock is reflected in product and current-stock API
        prod.refresh_from_db()
        self.assertEqual(prod.current_stock, 50)
        self.assertEqual(prod.stock_status, "IN_STOCK")

        stock_resp = self.client_a.get(
            "/api/inventory/current-stock/",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(stock_resp.status_code, status.HTTP_200_OK)
        stock_prod_ids = [str(item["product"]) for item in stock_resp.data["results"]]
        self.assertIn(str(prod.id), stock_prod_ids)

        batch_resp = self.client_a.get(
            "/api/inventory/batches/",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(batch_resp.status_code, status.HTTP_200_OK)
        batch_ids = [str(b["id"]) for b in batch_resp.data["results"]]
        self.assertIn(str(batch.id), batch_ids)

        # 4. Delete product via API
        del_resp = self.client_a.delete(
            f"/api/catalog/products/{prod.id}/",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)

        # 5. Verify product model state after deletion
        prod.refresh_from_db()
        self.assertFalse(prod.is_active)
        self.assertEqual(prod.current_stock, 0)
        self.assertFalse(prod.is_low_stock)
        self.assertEqual(prod.stock_status, "OUT_OF_STOCK")

        # 6. Verify StockBalance and Batch are deactivated and zeroed
        for sb in StockBalance.objects.filter(product=prod):
            self.assertFalse(sb.is_active)
            self.assertEqual(sb.quantity, 0)

        for b in Batch.objects.filter(product=prod):
            self.assertFalse(b.is_active)
            self.assertEqual(b.current_quantity, 0)

        # 7. Verify inventory current-stock API no longer lists deleted product
        stock_after_resp = self.client_a.get(
            "/api/inventory/current-stock/",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        stock_after_ids = [str(item["product"]) for item in stock_after_resp.data["results"]]
        self.assertNotIn(str(prod.id), stock_after_ids)

        # 8. Verify low-stock API does not include deleted product
        low_resp = self.client_a.get(
            "/api/inventory/low-stock/",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        low_prod_ids = [str(item["product"]) for item in low_resp.data["results"]]
        self.assertNotIn(str(prod.id), low_prod_ids)

        # 9. Verify batch API does not include batches of deleted product
        batch_after_resp = self.client_a.get(
            "/api/inventory/batches/",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        batch_after_ids = [str(b["id"]) for b in batch_after_resp.data["results"]]
        self.assertNotIn(str(batch.id), batch_after_ids)
