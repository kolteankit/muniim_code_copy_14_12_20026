from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status
from .models import User, LoginAttempt


class AuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.register_url = '/api/auth/register/'
        self.login_url = '/api/auth/login/'

    def test_register_creates_user_with_hashed_password(self):
        resp = self.client.post(self.register_url, {
            "name": "Test User", "email": "a@test.com", "password": "test1234", "role": "admin"
        })
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email="a@test.com")
        self.assertNotEqual(user.password, "test1234")  # must be hashed
        self.assertTrue(user.check_password("test1234"))

    def test_login_success_logs_attempt(self):
        User.objects.create_user(email="b@test.com", name="B", password="test1234")
        resp = self.client.post(self.login_url, {"email": "b@test.com", "password": "test1234"})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('access', resp.data)
        attempt = LoginAttempt.objects.latest('attempted_at')
        self.assertTrue(attempt.is_success)

    def test_login_failure_logs_attempt(self):
        User.objects.create_user(email="c@test.com", name="C", password="test1234")
        resp = self.client.post(self.login_url, {"email": "c@test.com", "password": "wrong"})
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
        attempt = LoginAttempt.objects.latest('attempted_at')
        self.assertFalse(attempt.is_success)

    def test_me_endpoint_requires_auth(self):
        resp = self.client.get('/api/auth/me/')
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)