from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status
from accounts.models import User


class CatalogTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email='cat@test.com', name='Cat', password='test1234')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_create_category(self):
        resp = self.client.post('/api/catalog/categories/', {"name": "Groceries"})
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

    # def test_duplicate_category_name_rejected(self):
    #     self.client.post('/api/catalog/categories/', {"name": "Groceries"})
    #     resp = self.client.post('/api/catalog/categories/', {"name": "Groceries"})
    #     self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_duplicate_category_name_rejected(self):
        first = self.client.post(
            '/api/catalog/categories/',
            {"name": "Groceries"}
        )
        

        second = self.client.post(
            '/api/catalog/categories/',
            {"name": "Groceries"}
        )

        

        
        self.assertEqual(
            second.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_soft_delete_removes_from_list(self):
        create = self.client.post('/api/catalog/categories/', {"name": "Toys"})
        cat_id = create.data['id']
        self.client.delete(f'/api/catalog/categories/{cat_id}/')
        listing = self.client.get('/api/catalog/categories/')
        names = [c['name'] for c in listing.data['results']]
        self.assertNotIn('Toys', names)

    def test_product_current_stock_defaults_to_zero_and_is_readonly(self):
        cat = self.client.post(
            '/api/catalog/categories/',
            {"name": "Electronics"}
        ).data

        unit = self.client.post(
            '/api/catalog/units/',
            {"name": "Piece", "symbol": "PCS"}
        ).data

        resp = self.client.post('/api/catalog/products/', {
            "name": "Phone",
            "sku": "PH-001",
            "category": cat['id'],
            "unit": unit['id'],
            "purchase_price": 100,
            "selling_price": 150,
            "current_stock": 999
        })

        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['current_stock'], 0)