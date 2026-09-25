# Authentication (`/auth/me`) & Profile APIs Guide

Comprehensive guide explaining the differences, schemas, business context resolution (`business=null`), and step-by-step Postman testing procedures.

---

## 1. Executive Summary & Code Comparison

### Single Canonical User Endpoint: `/api/auth/me/`
In [`accounts/urls.py`](file:///c:/Users/PC/mini_erp/accounts/urls.py):

```python
urlpatterns = [
    ...
    path('me/', MeView.as_view(), name='me'),
    ...
]
```

The redundant `/api/auth/profile/` alias has been removed to avoid duplicate Swagger docs and eliminate confusion between **User Profile** (`/api/auth/me/`) and **Business Profile** (`/api/tenants/business-profile/`).

---

### What are all the related Profile & Auth APIs?

| Endpoint | Method | Class | Purpose | Header Required |
|---|---|---|---|---|
| `/api/auth/me/` | `GET` | `MeView` | Fetch user info + active business context | `X-Business-Id` *(Optional for user, required for business context)* |
| `/api/auth/me/` | `PATCH` | `MeView` | Update user personal profile (`name`, `phone`, `email`) | `X-Business-Id` *(Optional)* |
| `/api/tenants/business-profile/` | `GET` | `BusinessProfileAPIView` | Fetch full Organization/Business profile (GSTIN, Address, Legal Name, Logo) | `X-Business-Id` *(Mandatory)* |
| `/api/tenants/business-profile/` | `PATCH` | `BusinessProfileAPIView` | Update Organization/Business profile *(Owner only)* | `X-Business-Id` *(Mandatory)* |
| `/api/tenants/business-profile/logo/` | `POST`/`DELETE` | `BusinessLogoAPIView` | Upload or delete business logo image *(Owner only)* | `X-Business-Id` *(Mandatory)* |

---

## 2. Why is `business` returned as `null`?

When you call `GET /api/auth/me/` or `GET /api/auth/profile/`, the response payload is built by `get_user_profile_payload` in [`accounts/views.py`](file:///c:/Users/PC/mini_erp/accounts/views.py#L295-L325):

```python
def get_user_profile_payload(user, business_id=None):
    business_data = None
    if business_id:
        membership = BusinessMember.objects.filter(
            business_id=business_id,
            user=user,
            is_active=True,
        ).select_related("business").first()

        if membership and membership.business and membership.business.is_active:
            biz = membership.business
            ...
            business_data = { ... }

    return {
        "user": UserSerializer(user).data,
        "business": business_data,
    }
```

The `business_id` is extracted by [`CurrentBusinessResolver`](file:///c:/Users/PC/mini_erp/core/middleware.py) from the **`X-Business-Id` HTTP Header**.

### Root Causes for `business: null`:
1. **Missing `X-Business-Id` header (Most Common)**:
   - Mini ERP is a **multi-tenant system**. A single user can be a member of multiple businesses (e.g., Pharmacy 1, Store 2).
   - If you send a request without the `X-Business-Id` header, the backend has no way of knowing which business context you are currently working in. Therefore, it returns `user` information with `"business": null`.
2. **No business created or joined yet**:
   - If the user has just registered and hasn't created a business (`POST /api/tenants/businesses/`) or been added as a member by someone else.
3. **Invalid `X-Business-Id` or Non-Member**:
   - If the UUID passed in `X-Business-Id` does not match an active business, or the authenticated user is NOT an active member of that business.
4. **Inactive Business**:
   - The business has `is_active = False`.

---

## 3. Detailed API Specifications & Schemas

### A. User Profile API: `GET /api/auth/me/` (or `/api/auth/profile/`)
- **URL**: `http://127.0.0.1:8000/api/auth/me/`
- **Method**: `GET`
- **Auth**: Requires authenticated session (HttpOnly `access_token` cookie OR `Authorization: Bearer <token>`)
- **Headers**:
  - `X-Business-Id`: `<business_uuid>` *(Optional: Include to receive business details)*

#### Response (Without `X-Business-Id` Header):
```json
{
  "success": true,
  "message": "Profile retrieved successfully",
  "data": {
    "user": {
      "id": "e6a12b84-4876-4d2c-8061-0f79ebfe8d55",
      "name": "Alex Johnson",
      "email": "alex@example.com",
      "phone": "9876543210",
      "role": "staff",
      "is_active": true,
      "created_at": "2026-09-25T10:00:00Z"
    },
    "business": null
  }
}
```

#### Response (WITH Valid `X-Business-Id` Header):
```json
{
  "success": true,
  "message": "Profile retrieved successfully",
  "data": {
    "user": {
      "id": "e6a12b84-4876-4d2c-8061-0f79ebfe8d55",
      "name": "Alex Johnson",
      "email": "alex@example.com",
      "phone": "9876543210",
      "role": "staff",
      "is_active": true,
      "created_at": "2026-09-25T10:00:00Z"
    },
    "business": {
      "id": "b3e0c033-9df1-4ff2-8db4-f089e623b320",
      "name": "City Medicos Pharmacy",
      "industry_type": "PHARMACY",
      "member_role": "OWNER",
      "phone": "+91 9876543210",
      "email": "contact@citymedicos.com",
      "gstin": "27AAPFU0939F1ZV",
      "city": "Mumbai",
      "state": "Maharashtra",
      "logo_url": "/media/businesses/b3e0c033-9df1-4ff2-8db4-f089e623b320/logo.png"
    }
  }
}
```

---

### B. User Profile Update: `PATCH /api/auth/me/` (or `/api/auth/profile/`)
- **URL**: `http://127.0.0.1:8000/api/auth/me/`
- **Method**: `PATCH`
- **Headers**:
  - `Content-Type`: `application/json`
  - `X-Business-Id`: `<business_uuid>` *(Optional)*
- **Request Body**:
```json
{
  "name": "Alexander Johnson",
  "phone": "9988776655",
  "email": "alex.new@example.com"
}
```
*Note: Fields are optional (partial update). Protected fields like `role`, `is_active`, `id` cannot be modified here.*

---

### C. Business Profile API: `GET /api/tenants/business-profile/`
- **URL**: `http://127.0.0.1:8000/api/tenants/business-profile/`
- **Method**: `GET`
- **Headers**:
  - `X-Business-Id`: `<business_uuid>` *(Required)*
- **Response**:
```json
{
  "success": true,
  "message": "Business profile retrieved successfully",
  "data": {
    "id": "b3e0c033-9df1-4ff2-8db4-f089e623b320",
    "name": "City Medicos Pharmacy",
    "industry_type": "PHARMACY",
    "features": {
      "track_batches": true,
      "track_expiry": true,
      "has_prescriptions": true,
      "has_variants": false,
      "track_serials": false
    },
    "phone": "+91 9876543210",
    "email": "contact@citymedicos.com",
    "website": "https://citymedicos.com",
    "address_line1": "Shop 4, Market Complex",
    "address_line2": "Opposite Civil Hospital",
    "city": "Mumbai",
    "state": "Maharashtra",
    "pincode": "400001",
    "gstin": "27AAPFU0939F1ZV",
    "logo_url": "/media/businesses/b3e0c033-9df1-4ff2-8db4-f089e623b320/logo.png",
    "currency": "INR",
    "timezone": "Asia/Kolkata",
    "is_active": true,
    "created_at": "2026-09-25T10:05:00Z",
    "updated_at": "2026-09-25T10:15:00Z"
  }
}
```

---

## 4. Complete Step-by-Step Postman Testing Guide

Follow this sequence in Postman to test everything without encountering errors:

### Step 1: Register a New User
- **Method**: `POST`
- **URL**: `http://127.0.0.1:8000/api/auth/register/`
- **Headers**:
  - `Content-Type`: `application/json`
- **Body** (raw JSON):
```json
{
  "name": "Demo Doctor",
  "email": "doctor@pharmacy.com",
  "password": "Password@123"
}
```
- **Expected Status**: `201 Created`

---

### Step 2: Login
- **Method**: `POST`
- **URL**: `http://127.0.0.1:8000/api/auth/login/`
- **Headers**:
  - `Content-Type`: `application/json`
- **Body** (raw JSON):
```json
{
  "email": "doctor@pharmacy.com",
  "password": "Password@123"
}
```
- **Expected Status**: `200 OK`
- **Behind the scenes**: Django sets HttpOnly `access_token` and `refresh_token` cookies. Postman automatically stores these cookies in its Cookie Jar for `127.0.0.1` / `localhost`.

---

### Step 3: Test `auth/me` WITHOUT Header (See `business: null`)
- **Method**: `GET`
- **URL**: `http://127.0.0.1:8000/api/auth/me/`
- **Headers**: None required
- **Expected Result**:
  - Status: `200 OK`
  - `"business": null` (Because no `X-Business-Id` header was passed and no business is selected).

---

### Step 4: Create a Business
- **Method**: `POST`
- **URL**: `http://127.0.0.1:8000/api/tenants/businesses/`
- **Headers**:
  - `Content-Type`: `application/json`
- **Body** (raw JSON):
```json
{
  "name": "Apex Pharmacy",
  "industry_type": "PHARMACY",
  "phone": "9876543210",
  "email": "info@apexpharmacy.com",
  "city": "Mumbai",
  "state": "Maharashtra",
  "pincode": "400001",
  "gstin": "27AABCA1234F1Z5"
}
```
- **Expected Status**: `201 Created`
- **Action**: Copy the `id` from the response (e.g., `"id": "c71a3962-d927-4bf7-9e45-7ba9d38096f4"`).

---

### Step 5: (Alternative) List My Businesses
If you already created businesses, fetch their IDs:
- **Method**: `GET`
- **URL**: `http://127.0.0.1:8000/api/tenants/my-businesses/`
- **Expected Status**: `200 OK` -> returns a list of businesses you belong to. Copy the `id`.

---

### Step 6: Test `auth/me` and `auth/profile` WITH `X-Business-Id` Header
- **Method**: `GET`
- **URL**: `http://127.0.0.1:8000/api/auth/me/` (or `http://127.0.0.1:8000/api/auth/profile/`)
- **Headers**:
  - `X-Business-Id`: `c71a3962-d927-4bf7-9e45-7ba9d38096f4` *(Paste your UUID)*
- **Expected Status**: `200 OK`
- **Expected Result**: `"business"` is now populated with business name, role (`OWNER`), gstin, city, state, etc.!

---

### Step 7: Update User Profile
- **Method**: `PATCH`
- **URL**: `http://127.0.0.1:8000/api/auth/me/`
- **Headers**:
  - `Content-Type`: `application/json`
  - `X-Business-Id`: `<your-business-uuid>`
- **Body** (raw JSON):
```json
{
  "name": "Dr. Demo Senior",
  "phone": "9998887776"
}
```
- **Expected Status**: `200 OK`

---

### Step 8: Update Business Profile
- **Method**: `PATCH`
- **URL**: `http://127.0.0.1:8000/api/tenants/business-profile/`
- **Headers**:
  - `Content-Type`: `application/json`
  - `X-Business-Id`: `<your-business-uuid>`
- **Body** (raw JSON):
```json
{
  "address_line1": "Building 5, Medical Enclave",
  "website": "https://apexpharmacy.com"
}
```
- **Expected Status**: `200 OK`

---

## 5. Postman Environment Variable Tip

To make testing seamless:
1. In Postman, create an Environment (e.g., `Mini ERP Local`).
2. Add variables:
   - `base_url`: `http://127.0.0.1:8000`
   - `business_id`: `<your-business-uuid>`
3. In your requests, set:
   - URL: `{{base_url}}/api/auth/me/`
   - Header: `X-Business-Id`: `{{business_id}}`
4. Postman automatically manages the `access_token` HttpOnly cookie across requests.
