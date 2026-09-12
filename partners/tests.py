from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from accounts.models import User
from tenants.models import Business, BusinessMember, MemberRole, IndustryType
from partners.models import Customer, Supplier


class PartnersMultiTenantTests(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(email="user_a@test.com", name="User A", password="password123")
        self.user_b = User.objects.create_user(email="user_b@test.com", name="User B", password="password123")

        self.biz_a = Business.objects.create(name="Biz A", owner=self.user_a, industry_type=IndustryType.GENERAL_RETAIL)
        BusinessMember.objects.create(business=self.biz_a, user=self.user_a, role=MemberRole.OWNER)

        self.biz_b = Business.objects.create(name="Biz B", owner=self.user_b, industry_type=IndustryType.GENERAL_RETAIL)
        BusinessMember.objects.create(business=self.biz_b, user=self.user_b, role=MemberRole.OWNER)

        self.client_a = APIClient()
        self.client_a.force_authenticate(user=self.user_a)

        self.client_b = APIClient()
        self.client_b.force_authenticate(user=self.user_b)

    def test_create_customer_and_auto_code_generation(self):
        resp = self.client_a.post(
            "/api/customers/",
            {
                "name": "Acme Corp",
                "email": "acme@example.com",
                "phone": "9876543210",
                "address": "123 Main St",
                "city": "Metropolis",
                "state": "State A",
                "pincode": "123456",
            },
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp.data["customer_code"].startswith("CUST-"))

    def test_customer_isolation(self):
        cust_a = Customer.objects.create(
            business=self.biz_a,
            name="Alpha Customer",
            email="cust_a@example.com",
            phone="1111111111",
            address="Addr",
            city="City",
            state="State",
            pincode="111111",
            customer_code="CUST-A1",
        )

        # Biz B list -> should not have Alpha Customer
        res_list_b = self.client_b.get("/api/customers/", HTTP_X_BUSINESS_ID=str(self.biz_b.id))
        self.assertEqual(res_list_b.status_code, status.HTTP_200_OK)
        ids = [c["id"] for c in res_list_b.data["results"]]
        self.assertNotIn(str(cust_a.id), ids)

        # Biz B detail -> 404
        res_get_b = self.client_b.get(f"/api/customers/{cust_a.id}/", HTTP_X_BUSINESS_ID=str(self.biz_b.id))
        self.assertEqual(res_get_b.status_code, status.HTTP_404_NOT_FOUND)

    def test_supplier_isolation(self):
        supp_a = Supplier.objects.create(
            business=self.biz_a,
            name="Alpha Supplier",
            email="supp_a@example.com",
            phone="2222222222",
            address="Addr",
            city="City",
            state="State",
            pincode="111111",
            supplier_code="SUPP-A1",
        )

        res_b = self.client_b.get(f"/api/suppliers/{supp_a.id}/", HTTP_X_BUSINESS_ID=str(self.biz_b.id))
        self.assertEqual(res_b.status_code, status.HTTP_404_NOT_FOUND)
