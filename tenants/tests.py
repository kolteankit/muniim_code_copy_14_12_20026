import uuid
from unittest.mock import patch
from django.test import TestCase, SimpleTestCase, RequestFactory
from django.http import HttpResponse
from rest_framework.test import APIClient
from rest_framework import status

from accounts.models import User
from tenants.models import Business, BusinessMember, Location, MemberRole, IndustryType, LocationType
from core.middleware import CurrentBusinessResolver


class TenantFoundationTests(TestCase):
    """
    Unit and integration tests for Multi-Tenant Foundation.
    Tests Business, BusinessMember, Location, Permissions, and CurrentBusinessResolver middleware.
    """

    def setUp(self):
        # Create test users
        self.owner_a = User.objects.create_user(
            email="owner_a@example.com",
            name="Owner Alpha",
            password="password123",
        )
        self.staff_a = User.objects.create_user(
            email="staff_a@example.com",
            name="Staff Alpha",
            password="password123",
        )
        self.owner_b = User.objects.create_user(
            email="owner_b@example.com",
            name="Owner Beta",
            password="password123",
        )
        self.outsider = User.objects.create_user(
            email="outsider@example.com",
            name="Outsider",
            password="password123",
        )

        # Authenticated clients
        self.client_owner_a = APIClient()
        self.client_owner_a.force_authenticate(user=self.owner_a)

        self.client_staff_a = APIClient()
        self.client_staff_a.force_authenticate(user=self.staff_a)

        self.client_owner_b = APIClient()
        self.client_owner_b.force_authenticate(user=self.owner_b)

        self.client_outsider = APIClient()
        self.client_outsider.force_authenticate(user=self.outsider)

        # Create base business A
        self.biz_a = Business.objects.create(
            name="Alpha Retail",
            industry_type=IndustryType.GENERAL_RETAIL,
            owner=self.owner_a,
            city="Metropolis",
            state="State A",
        )
        self.member_owner_a = BusinessMember.objects.create(
            business=self.biz_a,
            user=self.owner_a,
            role=MemberRole.OWNER,
            is_active=True,
        )
        self.member_staff_a = BusinessMember.objects.create(
            business=self.biz_a,
            user=self.staff_a,
            role=MemberRole.STAFF,
            is_active=True,
        )
        self.loc_a1 = Location.objects.create(
            business=self.biz_a,
            name="Alpha Store 1",
            type=LocationType.STORE,
            is_default=True,
            is_active=True,
        )

        # Create base business B
        self.biz_b = Business.objects.create(
            name="Beta Pharma",
            industry_type=IndustryType.PHARMACY,
            owner=self.owner_b,
            city="Gotham",
            state="State B",
        )
        self.member_owner_b = BusinessMember.objects.create(
            business=self.biz_b,
            user=self.owner_b,
            role=MemberRole.OWNER,
            is_active=True,
        )
        self.loc_b1 = Location.objects.create(
            business=self.biz_b,
            name="Beta Pharmacy 1",
            type=LocationType.STORE,
            is_default=True,
            is_active=True,
        )

    # =========================================================================
    # 1. BUSINESS MODEL & API TESTS
    # =========================================================================

    def test_authenticated_user_can_create_business(self):
        payload = {
            "name": "New Alpha Subsidiary",
            "industry_type": "GENERAL_RETAIL",
            "phone": "9876543210",
            "email": "info@newalpha.com",
            "city": "Mumbai",
            "state": "Maharashtra",
            "currency": "INR",
            "timezone": "Asia/Kolkata",
        }
        res = self.client_owner_a.post("/api/tenants/businesses/", payload)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["name"], "New Alpha Subsidiary")
        self.assertEqual(res.data["owner_email"], self.owner_a.email)

        # Verify owner and membership creation
        biz = Business.objects.get(id=res.data["id"])
        self.assertEqual(biz.owner, self.owner_a)
        membership = BusinessMember.objects.filter(business=biz, user=self.owner_a).first()
        self.assertIsNotNone(membership)
        self.assertEqual(membership.role, MemberRole.OWNER)

        # Verify automatic default location creation
        default_loc = Location.objects.filter(business=biz, is_default=True).first()
        self.assertIsNotNone(default_loc)
        self.assertEqual(default_loc.name, "Main Store")

    def test_business_list_isolation(self):
        # Owner A should see biz_a, but not biz_b
        res_a = self.client_owner_a.get("/api/tenants/businesses/")
        self.assertEqual(res_a.status_code, status.HTTP_200_OK)
        biz_ids_a = [b["id"] for b in res_a.data["results"]]
        self.assertIn(str(self.biz_a.id), biz_ids_a)
        self.assertNotIn(str(self.biz_b.id), biz_ids_a)

        # Staff A should see biz_a, but not biz_b
        res_staff = self.client_staff_a.get("/api/tenants/businesses/")
        self.assertEqual(res_staff.status_code, status.HTTP_200_OK)
        biz_ids_staff = [b["id"] for b in res_staff.data["results"]]
        self.assertIn(str(self.biz_a.id), biz_ids_staff)
        self.assertNotIn(str(self.biz_b.id), biz_ids_staff)

        # Outsider should see nothing
        res_out = self.client_outsider.get("/api/tenants/businesses/")
        self.assertEqual(res_out.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_out.data["results"]), 0)

    def test_unauthorized_user_cannot_retrieve_cross_tenant_business(self):
        # Owner B attempts to GET Biz A
        res = self.client_owner_b.get(f"/api/tenants/businesses/{self.biz_a.id}/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_only_owner_can_update_or_delete_business(self):
        # Staff A tries to update Biz A -> 403 Forbidden
        res_patch_staff = self.client_staff_a.patch(
            f"/api/tenants/businesses/{self.biz_a.id}/",
            {"name": "Hacked by Staff"},
        )
        self.assertEqual(res_patch_staff.status_code, status.HTTP_403_FORBIDDEN)

        # Owner A updates Biz A -> 200 OK
        res_patch_owner = self.client_owner_a.patch(
            f"/api/tenants/businesses/{self.biz_a.id}/",
            {"name": "Alpha Enterprises"},
        )
        self.assertEqual(res_patch_owner.status_code, status.HTTP_200_OK)
        self.biz_a.refresh_from_db()
        self.assertEqual(self.biz_a.name, "Alpha Enterprises")

        # Staff A tries to delete Biz A -> 403 Forbidden
        res_del_staff = self.client_staff_a.delete(f"/api/tenants/businesses/{self.biz_a.id}/")
        self.assertEqual(res_del_staff.status_code, status.HTTP_403_FORBIDDEN)

        # Owner A also cannot delete Biz A -> 403 Forbidden
        res_del_owner = self.client_owner_a.delete(f"/api/tenants/businesses/{self.biz_a.id}/")
        self.assertEqual(res_del_owner.status_code, status.HTTP_403_FORBIDDEN)
        self.biz_a.refresh_from_db()
        self.assertTrue(self.biz_a.is_active)

    def test_industry_type_cannot_be_updated_via_put_or_patch(self):
        # 1. Owner attempts to PATCH industry_type -> 400 Bad Request
        res_patch_fail = self.client_owner_a.patch(
            f"/api/tenants/businesses/{self.biz_a.id}/",
            {"industry_type": IndustryType.PHARMACY},
        )
        self.assertEqual(res_patch_fail.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("industry_type", res_patch_fail.data.get("errors", res_patch_fail.data))
        self.biz_a.refresh_from_db()
        self.assertEqual(self.biz_a.industry_type, IndustryType.GENERAL_RETAIL)

        # 2. Owner PATCHes other fields (name, phone, city) -> 200 OK
        res_patch_ok = self.client_owner_a.patch(
            f"/api/tenants/businesses/{self.biz_a.id}/",
            {"name": "Updated Retail Name", "phone": "9998887776", "city": "Jaipur"},
        )
        self.assertEqual(res_patch_ok.status_code, status.HTTP_200_OK)
        self.biz_a.refresh_from_db()
        self.assertEqual(self.biz_a.name, "Updated Retail Name")
        self.assertEqual(self.biz_a.phone, "9998887776")
        self.assertEqual(self.biz_a.city, "Jaipur")
        self.assertEqual(self.biz_a.industry_type, IndustryType.GENERAL_RETAIL)

        # 3. Owner attempts to PUT with a different industry_type -> 400 Bad Request
        res_put_fail = self.client_owner_a.put(
            f"/api/tenants/businesses/{self.biz_a.id}/",
            {
                "name": "Changed Again",
                "industry_type": IndustryType.APPAREL,
                "phone": "9998887776",
                "city": "Jaipur",
            },
        )
        self.assertEqual(res_put_fail.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("industry_type", res_put_fail.data.get("errors", res_put_fail.data))
        self.biz_a.refresh_from_db()
        self.assertEqual(self.biz_a.industry_type, IndustryType.GENERAL_RETAIL)

        # 4. Owner PUTs with matching industry_type and updated fields -> 200 OK
        res_put_ok = self.client_owner_a.put(
            f"/api/tenants/businesses/{self.biz_a.id}/",
            {
                "name": "Final Retail Store",
                "industry_type": IndustryType.GENERAL_RETAIL,
                "phone": "1112223334",
                "city": "Mumbai",
            },
        )
        self.assertEqual(res_put_ok.status_code, status.HTTP_200_OK)
        self.biz_a.refresh_from_db()
        self.assertEqual(self.biz_a.name, "Final Retail Store")
        self.assertEqual(self.biz_a.phone, "1112223334")
        self.assertEqual(self.biz_a.city, "Mumbai")
        self.assertEqual(self.biz_a.industry_type, IndustryType.GENERAL_RETAIL)

    def test_create_business_without_logo_and_qr_succeeds(self):
        res = self.client_owner_a.post(
            "/api/tenants/businesses/",
            {
                "name": "Text Only Business",
                "industry_type": IndustryType.PHARMACY,
                "phone": "9876543210",
                "city": "Delhi",
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(res.data["logo_url"])
        self.assertIsNone(res.data["qr_code_url"])

    @patch("cloudinary.uploader.upload")
    def test_create_business_with_optional_logo_and_qr_uploads_to_cloudinary(self, mock_upload):
        import io
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile

        def side_effect_upload(file_obj, **kwargs):
            public_id = kwargs.get("public_id", "asset")
            return {
                "secure_url": f"https://res.cloudinary.com/test_cloud/image/upload/v123/{public_id}.png",
                "public_id": public_id,
            }

        mock_upload.side_effect = side_effect_upload

        # Dummy images
        buf_logo = io.BytesIO()
        Image.new("RGB", (100, 100), color="blue").save(buf_logo, format="PNG")
        buf_logo.seek(0)
        file_logo = SimpleUploadedFile("logo.png", buf_logo.read(), content_type="image/png")

        buf_qr = io.BytesIO()
        Image.new("RGB", (100, 100), color="black").save(buf_qr, format="PNG")
        buf_qr.seek(0)
        file_qr = SimpleUploadedFile("qr.png", buf_qr.read(), content_type="image/png")

        res = self.client_owner_a.post(
            "/api/tenants/businesses/",
            {
                "name": "Branded Store",
                "industry_type": IndustryType.GENERAL_RETAIL,
                "logo": file_logo,
                "qr_code": file_qr,
            },
            format="multipart",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["logo_url"], "https://res.cloudinary.com/test_cloud/image/upload/v123/logo.png")
        self.assertEqual(res.data["qr_code_url"], "https://res.cloudinary.com/test_cloud/image/upload/v123/qr_code.png")
        self.assertEqual(mock_upload.call_count, 2)

    def test_business_deletion_and_deactivation_cascades_to_locations(self):
        # 1. Verify locations exist for biz_a
        self.assertGreater(self.biz_a.locations.count(), 0)

        # 2. Soft-deactivating business deactivates all connected locations
        self.biz_a.is_active = False
        self.biz_a.save()
        self.assertEqual(self.biz_a.locations.filter(is_active=True).count(), 0)

        # 3. Hard-deleting business cascades and completely removes all connected locations
        biz_id = self.biz_a.id
        self.biz_a.delete()
        self.assertEqual(Location.objects.filter(business_id=biz_id).count(), 0)

    # =========================================================================
    # 2. BUSINESS MEMBER TESTS
    # =========================================================================

    def test_user_can_belong_to_multiple_businesses(self):
        # Add staff_a as a member of biz_b as well
        BusinessMember.objects.create(
            business=self.biz_b,
            user=self.staff_a,
            role=MemberRole.MANAGER,
            is_active=True,
        )

        res = self.client_staff_a.get("/api/tenants/businesses/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        biz_ids = [b["id"] for b in res.data["results"]]
        self.assertIn(str(self.biz_a.id), biz_ids)
        self.assertIn(str(self.biz_b.id), biz_ids)

    def test_duplicate_membership_is_rejected(self):
        # Attempt to add staff_a to biz_a again
        res = self.client_owner_a.post(
            "/api/tenants/members/",
            {
                "user": self.staff_a.id,
                "role": "STAFF",
            },
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_owner_can_manage_membership(self):
        # Owner A invites outsider
        res_add = self.client_owner_a.post(
            "/api/tenants/members/",
            {
                "user": self.outsider.id,
                "role": "MANAGER",
            },
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_add.status_code, status.HTTP_201_CREATED)
        member_id = res_add.data["id"]

        # Owner A changes outsider's role to STAFF
        res_patch = self.client_owner_a.patch(
            f"/api/tenants/members/{member_id}/",
            {"role": "STAFF"},
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(res_patch.data["role"], "STAFF")

        # Owner A deactivates member
        res_deact = self.client_owner_a.patch(
            f"/api/tenants/members/{member_id}/",
            {"is_active": False},
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_deact.status_code, status.HTTP_200_OK)
        self.assertFalse(res_deact.data["is_active"])

        # Owner A deletes member
        res_del = self.client_owner_a.delete(
            f"/api/tenants/members/{member_id}/",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_del.status_code, status.HTTP_204_NO_CONTENT)

    def test_staff_cannot_manage_membership(self):
        # Staff A tries to invite outsider to biz_a -> 403 Forbidden
        res = self.client_staff_a.post(
            "/api/tenants/members/",
            {
                "user": self.outsider.id,
                "role": "STAFF",
            },
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        # Staff A tries to remove Owner A -> 403 Forbidden
        res_del = self.client_staff_a.delete(
            f"/api/tenants/members/{self.member_owner_a.id}/",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_del.status_code, status.HTTP_403_FORBIDDEN)

    def test_inactive_member_cannot_access_business(self):
        # Deactivate staff_a
        self.member_staff_a.is_active = False
        self.member_staff_a.save()

        res = self.client_staff_a.get(
            "/api/tenants/locations/",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    # =========================================================================
    # 3. LOCATION TESTS
    # =========================================================================

    def test_location_crud_and_isolation(self):
        # Member A can view Biz A locations
        res_list = self.client_staff_a.get(
            "/api/tenants/locations/",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_list.status_code, status.HTTP_200_OK)
        loc_ids = [loc["id"] for loc in res_list.data["results"]]
        self.assertIn(str(self.loc_a1.id), loc_ids)
        self.assertNotIn(str(self.loc_b1.id), loc_ids)

        # Owner B cannot access Biz A location
        res_get_cross = self.client_owner_b.get(
            f"/api/tenants/locations/{self.loc_a1.id}/",
            HTTP_X_BUSINESS_ID=str(self.biz_b.id),
        )
        self.assertEqual(res_get_cross.status_code, status.HTTP_404_NOT_FOUND)

        # Owner A can create new location in Biz A
        res_create = self.client_owner_a.post(
            "/api/tenants/locations/",
            {
                "name": "Alpha Central Warehouse",
                "type": "WAREHOUSE",
                "city": "Metropolis",
                "state": "State A",
                "is_default": False,
            },
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_create.status_code, status.HTTP_201_CREATED)
        new_loc_id = res_create.data["id"]

        # Owner A updates new location to default -> previous default is unset
        res_patch = self.client_owner_a.patch(
            f"/api/tenants/locations/{new_loc_id}/",
            {"is_default": True},
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_patch.status_code, status.HTTP_200_OK)
        self.assertTrue(res_patch.data["is_default"])

        self.loc_a1.refresh_from_db()
        self.assertFalse(self.loc_a1.is_default)

    def test_cross_tenant_location_creation_rejected(self):
        # Non-member (Outsider) tries to create location inside Biz A
        res = self.client_outsider.post(
            "/api/tenants/locations/",
            {
                "name": "Hacked Warehouse",
                "type": "WAREHOUSE",
            },
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    # =========================================================================
    # 4. CAPABILITY & FEATURE FLAG MATRIX TESTS
    # =========================================================================

    def test_business_industry_presets_and_feature_flags(self):
        # 1. Pharmacy has prescriptions and batches enabled
        self.assertTrue(self.biz_b.has_feature("track_batches"))
        self.assertTrue(self.biz_b.has_feature("has_prescriptions"))
        self.assertTrue(self.biz_b.is_pharmacy)

        # 2. General Retail has no prescriptions
        self.assertFalse(self.biz_a.has_feature("has_prescriptions"))
        self.assertFalse(self.biz_a.is_pharmacy)

        # 3. Create Apparel business via API
        resp_apparel = self.client_owner_a.post(
            "/api/tenants/businesses/",
            {
                "name": "Fashion Studio",
                "industry_type": "APPAREL",
            },
            format="json",
        )
        self.assertEqual(resp_apparel.status_code, status.HTTP_201_CREATED)
        apparel_biz = Business.objects.get(id=resp_apparel.data["id"])
        self.assertTrue(apparel_biz.has_feature("has_variants"))
        self.assertFalse(apparel_biz.has_feature("has_prescriptions"))

        # 4. Create Electronics business with customized features
        resp_elec = self.client_owner_a.post(
            "/api/tenants/businesses/",
            {
                "name": "Gadget World",
                "industry_type": "ELECTRONICS",
                "features": {
                    "track_serials": True,
                    "track_batches": True,
                    "has_prescriptions": False,
                },
            },
            format="json",
        )
        self.assertEqual(resp_elec.status_code, status.HTTP_201_CREATED)
        elec_biz = Business.objects.get(id=resp_elec.data["id"])
        self.assertTrue(elec_biz.has_feature("track_serials"))
        self.assertTrue(elec_biz.has_feature("track_batches"))

    # =========================================================================
    # 5. BUSINESS PROFILE & LOGO MANAGEMENT TESTS
    # =========================================================================

    def test_get_and_patch_business_profile(self):
        # 1. Member can GET business profile
        res_get = self.client_staff_a.get(
            "/api/tenants/business-profile/",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_get.status_code, status.HTTP_200_OK)
        self.assertEqual(res_get.data["data"]["name"], "Alpha Retail")

        # 2. Staff cannot PATCH business profile
        res_patch_staff = self.client_staff_a.patch(
            "/api/tenants/business-profile/",
            {"name": "Staff Changed Name"},
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_patch_staff.status_code, status.HTTP_403_FORBIDDEN)

        # 3. Owner can PATCH business profile
        res_patch_owner = self.client_owner_a.patch(
            "/api/tenants/business-profile/",
            {
                "name": "Alpha Superstore",
                "website": "https://alpha.example.com",
                "gstin": "27AABCU9603R1ZM",
            },
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_patch_owner.status_code, status.HTTP_200_OK)
        self.assertEqual(res_patch_owner.data["data"]["name"], "Alpha Superstore")
        self.assertEqual(res_patch_owner.data["data"]["website"], "https://alpha.example.com")
        self.assertEqual(res_patch_owner.data["data"]["gstin"], "27AABCU9603R1ZM")

    @patch("cloudinary.uploader.destroy")
    @patch("cloudinary.uploader.upload")
    def test_upload_and_delete_business_logo(self, mock_upload, mock_destroy):
        import io
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile

        mock_cloudinary_url = f"https://res.cloudinary.com/test_cloud/image/upload/v12345/businesses/{self.biz_a.id}/logo.png"
        mock_upload.return_value = {
            "secure_url": mock_cloudinary_url,
            "public_id": f"businesses/{self.biz_a.id}/logo",
        }
        mock_destroy.return_value = {"result": "ok"}

        # Create dummy image in memory
        img_buffer = io.BytesIO()
        image = Image.new("RGB", (120, 80), color="red")
        image.save(img_buffer, format="PNG")
        img_buffer.seek(0)
        uploaded_file = SimpleUploadedFile("test_logo.png", img_buffer.read(), content_type="image/png")

        # 1. Staff cannot upload logo
        res_staff = self.client_staff_a.post(
            "/api/tenants/business-profile/logo/",
            {"logo": uploaded_file},
            format="multipart",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_staff.status_code, status.HTTP_403_FORBIDDEN)

        # 2. Owner uploads logo
        img_buffer.seek(0)
        uploaded_file2 = SimpleUploadedFile("test_logo2.png", img_buffer.read(), content_type="image/png")
        res_owner = self.client_owner_a.post(
            "/api/tenants/business-profile/logo/",
            {"logo": uploaded_file2},
            format="multipart",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_owner.status_code, status.HTTP_200_OK)
        self.assertEqual(res_owner.data["data"]["logo_url"], mock_cloudinary_url)
        mock_upload.assert_called_once()
        self.assertEqual(mock_upload.call_args[1]["folder"], f"businesses/{self.biz_a.id}")
        self.assertEqual(mock_upload.call_args[1]["public_id"], "logo")
        self.assertTrue(mock_upload.call_args[1]["overwrite"])

        self.biz_a.refresh_from_db()
        self.assertEqual(self.biz_a.logo_url, mock_cloudinary_url)
        self.assertFalse(bool(self.biz_a.logo))  # Stored in Cloudinary, logo field is None

        # 3. GET profile returns Cloudinary logo_url
        res_profile = self.client_owner_a.get(
            "/api/tenants/business-profile/",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_profile.status_code, status.HTTP_200_OK)
        self.assertEqual(res_profile.data["data"]["logo_url"], mock_cloudinary_url)

        # 4. Owner removes logo
        res_del = self.client_owner_a.delete(
            "/api/tenants/business-profile/logo/",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_del.status_code, status.HTTP_200_OK)
        mock_destroy.assert_called_once_with(f"businesses/{self.biz_a.id}/logo", resource_type="image")

        self.biz_a.refresh_from_db()
        self.assertIsNone(self.biz_a.logo_url)
        self.assertFalse(bool(self.biz_a.logo))

    @patch("cloudinary.uploader.upload")
    def test_cloudinary_upload_failure_preserves_existing_logo(self, mock_upload):
        import io
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile

        initial_url = "https://res.cloudinary.com/test_cloud/image/upload/v111/businesses/initial.png"
        self.biz_a.logo_url = initial_url
        self.biz_a.save(update_fields=["logo_url"])

        mock_upload.side_effect = Exception("Cloudinary connection failed")

        img_buffer = io.BytesIO()
        image = Image.new("RGB", (100, 100), color="blue")
        image.save(img_buffer, format="PNG")
        img_buffer.seek(0)
        uploaded_file = SimpleUploadedFile("fail_logo.png", img_buffer.read(), content_type="image/png")

        res = self.client_owner_a.post(
            "/api/tenants/business-profile/logo/",
            {"logo": uploaded_file},
            format="multipart",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertFalse(res.data["success"])
        self.assertIn("Failed to upload business logo", res.data["message"])

        # Existing logo remains intact
        self.biz_a.refresh_from_db()
        self.assertEqual(self.biz_a.logo_url, initial_url)

    @patch("cloudinary.uploader.destroy")
    @patch("cloudinary.uploader.upload")
    def test_upload_and_delete_business_qr_code(self, mock_upload, mock_destroy):
        import io
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile

        mock_cloudinary_url = f"https://res.cloudinary.com/test_cloud/image/upload/v12345/businesses/{self.biz_a.id}/qr_code.png"
        mock_upload.return_value = {
            "secure_url": mock_cloudinary_url,
            "public_id": f"businesses/{self.biz_a.id}/qr_code",
        }
        mock_destroy.return_value = {"result": "ok"}

        # Create dummy QR image in memory
        img_buffer = io.BytesIO()
        image = Image.new("RGB", (150, 150), color="black")
        image.save(img_buffer, format="PNG")
        img_buffer.seek(0)
        uploaded_file = SimpleUploadedFile("test_qr.png", img_buffer.read(), content_type="image/png")

        # 1. Staff cannot upload QR code
        res_staff = self.client_staff_a.post(
            "/api/tenants/business-profile/qr-code/",
            {"qr_code": uploaded_file},
            format="multipart",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_staff.status_code, status.HTTP_403_FORBIDDEN)

        # 2. Owner uploads QR code
        img_buffer.seek(0)
        uploaded_file2 = SimpleUploadedFile("test_qr2.png", img_buffer.read(), content_type="image/png")
        res_owner = self.client_owner_a.post(
            "/api/tenants/business-profile/qr-code/",
            {"qr_code": uploaded_file2},
            format="multipart",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_owner.status_code, status.HTTP_200_OK)
        self.assertEqual(res_owner.data["data"]["qr_code_url"], mock_cloudinary_url)
        mock_upload.assert_called_once()
        self.assertEqual(mock_upload.call_args[1]["folder"], f"businesses/{self.biz_a.id}")
        self.assertEqual(mock_upload.call_args[1]["public_id"], "qr_code")
        self.assertTrue(mock_upload.call_args[1]["overwrite"])

        self.biz_a.refresh_from_db()
        self.assertEqual(self.biz_a.qr_code_url, mock_cloudinary_url)
        self.assertFalse(bool(self.biz_a.qr_code))

        # 3. GET profile returns Cloudinary qr_code_url
        res_profile = self.client_owner_a.get(
            "/api/tenants/business-profile/",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_profile.status_code, status.HTTP_200_OK)
        self.assertEqual(res_profile.data["data"]["qr_code_url"], mock_cloudinary_url)

        # 4. GET /api/auth/me/ returns qr_code_url in active business context
        res_me = self.client_owner_a.get(
            "/api/auth/me/",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_me.status_code, status.HTTP_200_OK)
        self.assertEqual(res_me.data["data"]["business"]["qr_code_url"], mock_cloudinary_url)

        # 5. Owner removes QR code
        res_del = self.client_owner_a.delete(
            "/api/tenants/business-profile/qr-code/",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res_del.status_code, status.HTTP_200_OK)
        mock_destroy.assert_called_once_with(f"businesses/{self.biz_a.id}/qr_code", resource_type="image")

        self.biz_a.refresh_from_db()
        self.assertIsNone(self.biz_a.qr_code_url)
        self.assertFalse(bool(self.biz_a.qr_code))

    @patch("cloudinary.uploader.upload")
    def test_cloudinary_upload_failure_preserves_existing_qr_code(self, mock_upload):
        import io
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile

        initial_url = "https://res.cloudinary.com/test_cloud/image/upload/v111/businesses/initial_qr.png"
        self.biz_a.qr_code_url = initial_url
        self.biz_a.save(update_fields=["qr_code_url"])

        mock_upload.side_effect = Exception("Cloudinary connection failed")

        img_buffer = io.BytesIO()
        image = Image.new("RGB", (100, 100), color="blue")
        image.save(img_buffer, format="PNG")
        img_buffer.seek(0)
        uploaded_file = SimpleUploadedFile("fail_qr.png", img_buffer.read(), content_type="image/png")

        res = self.client_owner_a.post(
            "/api/tenants/business-profile/qr-code/",
            {"qr_code": uploaded_file},
            format="multipart",
            HTTP_X_BUSINESS_ID=str(self.biz_a.id),
        )
        self.assertEqual(res.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertFalse(res.data["success"])
        self.assertIn("Failed to upload business QR code", res.data["message"])

        # Existing QR remains intact
        self.biz_a.refresh_from_db()
        self.assertEqual(self.biz_a.qr_code_url, initial_url)


class CurrentBusinessResolverUnitTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.dummy_response = HttpResponse("OK", status=200)

    def test_no_x_business_id_header(self):
        request = self.factory.get("/api/test/")
        middleware = CurrentBusinessResolver(lambda req: self.dummy_response)
        response = middleware(request)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(request.business_id)

    def test_valid_x_business_id_header(self):
        test_uuid = uuid.uuid4()
        request = self.factory.get("/api/test/", HTTP_X_BUSINESS_ID=str(test_uuid))
        middleware = CurrentBusinessResolver(lambda req: self.dummy_response)
        response = middleware(request)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(request.business_id, str(test_uuid))

    def test_invalid_uuid_format_returns_400(self):
        request = self.factory.get("/api/test/", HTTP_X_BUSINESS_ID="invalid-uuid-12345")
        middleware = CurrentBusinessResolver(lambda req: self.dummy_response)
        response = middleware(request)
        self.assertEqual(response.status_code, 400)
