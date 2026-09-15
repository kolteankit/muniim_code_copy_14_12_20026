from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from accounts.models import User
from tenants.models import Business, BusinessMember, MemberRole, IndustryType
from catalog.models import Category, Unit, Product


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