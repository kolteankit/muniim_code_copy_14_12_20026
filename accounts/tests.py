from django.conf import settings
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .models import LoginAttempt, User


class AuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.register_url = '/api/auth/register/'
        self.login_url = '/api/auth/login/'
        self.refresh_url = '/api/auth/refresh/'
        self.logout_url = '/api/auth/logout/'
        self.me_url = '/api/auth/me/'
        self.csrf_url = '/api/auth/csrf/'

    def test_register_creates_user_with_hashed_password(self):
        resp = self.client.post(self.register_url, {
            "name": "Test User",
            "email": "a@test.com",
            "password": "test1234",
            "role": "admin"
        })
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email="a@test.com")
        self.assertNotEqual(user.password, "test1234")  # must be hashed
        self.assertTrue(user.check_password("test1234"))

    def test_login_sets_httponly_access_and_refresh_cookies_and_excludes_tokens_from_body(self):
        User.objects.create_user(email="b@test.com", name="B", password="test1234")
        resp = self.client.post(self.login_url, {"email": "b@test.com", "password": "test1234"})

        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # Ensure tokens are NOT in the JSON response body
        self.assertNotIn('access', resp.data)
        self.assertNotIn('refresh', resp.data)
        self.assertTrue(resp.data.get('success'))
        self.assertEqual(resp.data.get('message'), "Login successful")
        self.assertIn('user', resp.data.get('data', {}))

        # Check access_token cookie
        self.assertIn('access_token', resp.cookies)
        access_cookie = resp.cookies['access_token']
        self.assertTrue(access_cookie['httponly'])
        self.assertEqual(access_cookie['path'], '/')
        self.assertEqual(access_cookie['secure'], not settings.DEBUG)
        self.assertEqual(access_cookie['samesite'], getattr(settings, 'AUTH_COOKIE_SAMESITE', 'Lax'))
        self.assertTrue(len(access_cookie.value) > 0)

        # Check refresh_token cookie
        self.assertIn('refresh_token', resp.cookies)
        refresh_cookie = resp.cookies['refresh_token']
        self.assertTrue(refresh_cookie['httponly'])
        self.assertEqual(refresh_cookie['path'], '/api/auth/')
        self.assertEqual(refresh_cookie['secure'], not settings.DEBUG)
        self.assertEqual(refresh_cookie['samesite'], getattr(settings, 'AUTH_COOKIE_SAMESITE', 'Lax'))
        self.assertTrue(len(refresh_cookie.value) > 0)

        # Verify login attempt was logged
        attempt = LoginAttempt.objects.latest('attempted_at')
        self.assertTrue(attempt.is_success)
        self.assertEqual(attempt.email, "b@test.com")

    def test_protected_endpoint_authenticates_using_access_cookie(self):
        user = User.objects.create_user(email="user@test.com", name="User", password="test1234")
        refresh = RefreshToken.for_user(user)
        access_token = str(refresh.access_token)

        # Supply access token only in cookies (NO Authorization header)
        self.client.cookies['access_token'] = access_token

        resp = self.client.get(self.me_url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data.get('success'))
        self.assertEqual(resp.data['data']['user']['email'], "user@test.com")

    def test_profile_with_active_business_context(self):
        from tenants.models import Business, BusinessMember, MemberRole
        user = User.objects.create_user(email="biz_profile@test.com", name="Biz User", password="test1234")
        biz = Business.objects.create(name="Pharma Corp", owner=user, industry_type="PHARMACY")
        BusinessMember.objects.create(business=biz, user=user, role=MemberRole.OWNER, is_active=True)

        refresh = RefreshToken.for_user(user)
        self.client.cookies['access_token'] = str(refresh.access_token)

        # 1. GET without X-Business-Id
        resp1 = self.client.get(self.me_url)
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)
        self.assertIsNone(resp1.data["data"]["business"])

        # 2. GET with X-Business-Id
        resp2 = self.client.get(self.me_url, HTTP_X_BUSINESS_ID=str(biz.id))
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(resp2.data["data"]["business"])
        self.assertEqual(resp2.data["data"]["business"]["name"], "Pharma Corp")
        self.assertEqual(resp2.data["data"]["business"]["member_role"], "OWNER")

    def test_patch_profile_updates_allowed_fields(self):
        user = User.objects.create_user(email="patch_me@test.com", name="Old Name", phone="1111111111", password="test1234")
        refresh = RefreshToken.for_user(user)
        self.client.cookies['access_token'] = str(refresh.access_token)

        patch_data = {
            "name": "New Name",
            "phone": "9999999999",
            "email": "new_email@test.com",
            "role": "admin",  # Should be ignored / protected
            "is_staff": True,  # Should be ignored / protected
        }
        resp = self.client.patch(self.me_url, patch_data)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["data"]["user"]["name"], "New Name")
        self.assertEqual(resp.data["data"]["user"]["phone"], "9999999999")
        self.assertEqual(resp.data["data"]["user"]["email"], "new_email@test.com")
        self.assertEqual(resp.data["data"]["user"]["role"], "staff")  # Role remains staff!

        user.refresh_from_db()
        self.assertEqual(user.name, "New Name")
        self.assertEqual(user.phone, "9999999999")
        self.assertEqual(user.email, "new_email@test.com")
        self.assertEqual(user.role, "staff")
        self.assertFalse(user.is_staff)

    def test_patch_profile_rejects_duplicate_email(self):
        User.objects.create_user(email="existing@test.com", name="Existing", password="test1234")
        user = User.objects.create_user(email="editor@test.com", name="Editor", password="test1234")
        refresh = RefreshToken.for_user(user)
        self.client.cookies['access_token'] = str(refresh.access_token)

        resp = self.client.patch(self.me_url, {"email": "existing@test.com"})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", resp.data.get("errors", resp.data))

    def test_change_password_flow(self):
        user = User.objects.create_user(email="changepwd@test.com", name="Change Pwd", password="OldPassword123!")
        refresh = RefreshToken.for_user(user)
        self.client.cookies['access_token'] = str(refresh.access_token)
        self.client.cookies['refresh_token'] = str(refresh)

        # 1. Incorrect current password
        resp_fail = self.client.post("/api/auth/change-password/", {
            "current_password": "WrongPassword!",
            "new_password": "NewSecurePassword456!",
            "confirm_password": "NewSecurePassword456!",
        })
        self.assertEqual(resp_fail.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Current password is incorrect", resp_fail.data["message"])

        # 2. Mismatched confirmation password
        resp_mismatch = self.client.post("/api/auth/change-password/", {
            "current_password": "OldPassword123!",
            "new_password": "NewSecurePassword456!",
            "confirm_password": "DifferentPassword456!",
        })
        self.assertEqual(resp_mismatch.status_code, status.HTTP_400_BAD_REQUEST)

        # 3. Successful change password
        resp_ok = self.client.post("/api/auth/change-password/", {
            "current_password": "OldPassword123!",
            "new_password": "NewSecurePassword456!",
            "confirm_password": "NewSecurePassword456!",
        })
        self.assertEqual(resp_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_ok.data["message"], "Password changed successfully.")
        self.assertIn('access_token', resp_ok.cookies)
        self.assertIn('refresh_token', resp_ok.cookies)

        # 4. Old password no longer works for login
        user.refresh_from_db()
        self.assertFalse(user.check_password("OldPassword123!"))
        self.assertTrue(user.check_password("NewSecurePassword456!"))

        # 5. New password works on login endpoint
        login_resp = self.client.post(self.login_url, {
            "email": "changepwd@test.com",
            "password": "NewSecurePassword456!",
        })
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)

    def test_refresh_without_cookie_returns_401(self):
        resp = self.client.post(self.refresh_url, {})
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertFalse(resp.data.get('success'))
        self.assertEqual(resp.data.get('message'), "Refresh token missing.")

    def test_refresh_with_valid_cookie_returns_new_access_token(self):
        user = User.objects.create_user(email="refresh@test.com", name="Refresh", password="test1234")
        refresh = RefreshToken.for_user(user)

        self.client.cookies['refresh_token'] = str(refresh)
        resp = self.client.post(self.refresh_url, {})

        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertNotIn('access', resp.data)
        self.assertNotIn('refresh', resp.data)
        self.assertTrue(resp.data.get('success'))
        self.assertEqual(resp.data.get('message'), "Token refreshed successfully")

        # Verify access_token cookie is updated
        self.assertIn('access_token', resp.cookies)
        self.assertTrue(len(resp.cookies['access_token'].value) > 0)
        self.assertTrue(resp.cookies['access_token']['httponly'])

        # Verify refresh_token cookie is updated
        self.assertIn('refresh_token', resp.cookies)
        self.assertTrue(len(resp.cookies['refresh_token'].value) > 0)
        self.assertTrue(resp.cookies['refresh_token']['httponly'])

    def test_refresh_rotates_and_blacklists_old_refresh_token(self):
        user = User.objects.create_user(email="rotate@test.com", name="Rotate", password="test1234")
        old_refresh = RefreshToken.for_user(user)
        old_refresh_str = str(old_refresh)

        self.client.cookies['refresh_token'] = old_refresh_str
        resp1 = self.client.post(self.refresh_url, {})
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)

        new_refresh_str = resp1.cookies['refresh_token'].value
        self.assertNotEqual(old_refresh_str, new_refresh_str)

        # Attempting to refresh again with the old blacklisted token must fail with 401
        self.client.cookies['refresh_token'] = old_refresh_str
        resp2 = self.client.post(self.refresh_url, {})
        self.assertEqual(resp2.status_code, status.HTTP_401_UNAUTHORIZED)

        # Refreshing with the new token should succeed
        self.client.cookies['refresh_token'] = new_refresh_str
        resp3 = self.client.post(self.refresh_url, {})
        self.assertEqual(resp3.status_code, status.HTTP_200_OK)

    def test_logout_clears_cookies_and_blacklists_refresh_token(self):
        user = User.objects.create_user(email="logout@test.com", name="Logout", password="test1234")
        refresh = RefreshToken.for_user(user)
        refresh_str = str(refresh)
        access_str = str(refresh.access_token)

        self.client.cookies['refresh_token'] = refresh_str
        self.client.cookies['access_token'] = access_str

        resp = self.client.post(self.logout_url, {})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data.get('success'))
        self.assertEqual(resp.data.get('message'), "Logout successful.")

        # Verify cookies are cleared (max-age=0 / expired)
        self.assertIn('access_token', resp.cookies)
        self.assertEqual(resp.cookies['access_token'].value, '')
        self.assertEqual(resp.cookies['access_token']['path'], '/')

        self.assertIn('refresh_token', resp.cookies)
        self.assertEqual(resp.cookies['refresh_token'].value, '')
        self.assertEqual(resp.cookies['refresh_token']['path'], '/api/auth/')

        # Verify blacklisted token cannot be used to refresh
        self.client.cookies['refresh_token'] = refresh_str
        refresh_resp = self.client.post(self.refresh_url, {})
        self.assertEqual(refresh_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_failure_logs_attempt(self):
        User.objects.create_user(email="c@test.com", name="C", password="test1234")
        resp = self.client.post(self.login_url, {"email": "c@test.com", "password": "wrong"})
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
        attempt = LoginAttempt.objects.latest('attempted_at')
        self.assertFalse(attempt.is_success)

    def test_login_lockout_after_max_failed_attempts(self):
        User.objects.create_user(email="lockout@test.com", name="Lockout", password="test1234")
        for _ in range(5):
            self.client.post(self.login_url, {"email": "lockout@test.com", "password": "wrong"})

        # 6th attempt should return 429 Too Many Requests
        resp = self.client.post(self.login_url, {"email": "lockout@test.com", "password": "wrong"})
        self.assertEqual(resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("Too many failed login attempts", resp.data.get('message', ''))

    def test_me_endpoint_requires_auth(self):
        # Client without any cookies or headers
        resp = self.client.get(self.me_url)
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_csrf_endpoint_sets_csrf_cookie(self):
        resp = self.client.get(self.csrf_url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('csrftoken', resp.cookies)

    def test_update_user_profile_success(self):
        user = User.objects.create_user(email="update_me@test.com", name="Original Name", password="testpassword")
        refresh = RefreshToken.for_user(user)
        self.client.cookies['access_token'] = str(refresh.access_token)

        # Update name and phone via PATCH /api/auth/me/
        resp = self.client.patch(self.me_url, {"name": "New Name", "phone": "9876543210"}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data.get("success"))
        self.assertEqual(resp.data["data"]["user"]["name"], "New Name")
        self.assertEqual(resp.data["data"]["user"]["phone"], "9876543210")

        # Verify DB persisted
        user.refresh_from_db()
        self.assertEqual(user.name, "New Name")
        self.assertEqual(user.phone, "9876543210")

    def test_update_user_profile_duplicate_email_fails(self):
        User.objects.create_user(email="existing@test.com", name="Existing", password="testpassword")
        user = User.objects.create_user(email="updater@test.com", name="Updater", password="testpassword")
        refresh = RefreshToken.for_user(user)
        self.client.cookies['access_token'] = str(refresh.access_token)

        resp = self.client.patch(self.me_url, {"email": "existing@test.com"}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(resp.data.get("success"))
