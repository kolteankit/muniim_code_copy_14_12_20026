# Muniim Mini-ERP & Platform Control Center — Exhaustive API Reference Manual

**Document Version:** 2.0.0  
**Generated Date:** October 2026  
**OpenAPI / Swagger Spec:** Available at `http://127.0.0.1:8000/api/docs/` and `/api/schema/`  
**Authentication Standard:** 
- **Platform Admin:** HttpOnly Cookie `muniim_admin_access` or `Authorization: Bearer <admin_token>`
- **Tenant ERP Users:** HttpOnly Cookie `muniim_access` or `Authorization: Bearer <tenant_token>`

---

# SECTION 1: PLATFORM CONTROL CENTER APIS (54 Endpoints)

Base URL: `/api/platform-admin/`

---

## 1. Authentication & Session Security (6 APIs)

### 1.1 Admin Login
`POST /api/platform-admin/auth/login/`
- **Auth:** None (Public)
- **Description:** Authenticates platform admin credentials. Returns session cookie or temporary MFA challenge token.
- **Request Body:**
```json
{
  "email": "owner@muniim.internal",
  "password": "SecurePassword123!"
}
```
- **Response (200 OK - Direct Login):**
```json
{
  "message": "Login successful",
  "admin": {
    "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "email": "owner@muniim.internal",
    "full_name": "Platform Owner",
    "role": "PLATFORM_OWNER",
    "mfa_enabled": false
  }
}
```
- **Response (200 OK - MFA Required):**
```json
{
  "mfa_required": true,
  "mfa_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```
- **Errors:** `401 Unauthorized` (Invalid credentials), `403 Forbidden` (Account locked).

---

### 1.2 MFA Verification
`POST /api/platform-admin/auth/mfa/verify/`
- **Auth:** MFA Challenge Token
- **Description:** Completes two-factor authentication by validating TOTP code. Sets `muniim_admin_access` cookie.
- **Request Body:**
```json
{
  "mfa_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "totp_code": "123456"
}
```
- **Response (200 OK):**
```json
{
  "message": "MFA verification successful",
  "admin": {
    "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "email": "owner@muniim.internal",
    "role": "PLATFORM_OWNER"
  }
}
```
- **Errors:** `400 Bad Request` (Invalid or expired TOTP code).

---

### 1.3 Admin Logout
`POST /api/platform-admin/auth/logout/`
- **Auth:** Platform Admin JWT
- **Description:** Invalidates current session record and clears `muniim_admin_access` cookie.
- **Response (200 OK):**
```json
{
  "message": "Successfully logged out"
}
```

---

### 1.4 Get Current Admin Profile
`GET /api/platform-admin/auth/me/`
- **Auth:** Platform Admin JWT
- **Description:** Returns profile, assigned role, and list of all granular capability permissions.
- **Response (200 OK):**
```json
{
  "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "email": "owner@muniim.internal",
  "full_name": "Platform Owner",
  "role": "PLATFORM_OWNER",
  "permissions": [
    "dashboard.read",
    "business.read",
    "business.suspend",
    "business.delete",
    "rbac.manage"
  ],
  "mfa_enabled": true,
  "last_login_at": "2026-10-02T15:30:00Z"
}
```

---

### 1.5 List Active Admin Sessions
`GET /api/platform-admin/auth/sessions/`
- **Auth:** Platform Admin JWT
- **Description:** Returns all active sessions for current admin operator.
- **Response (200 OK):**
```json
[
  {
    "id": "f81d4fae-7dec-11d0-a765-00a0c91e6bf6",
    "ip_address": "192.168.1.10",
    "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "is_active": true,
    "created_at": "2026-10-02T10:00:00Z",
    "last_active_at": "2026-10-02T15:30:00Z",
    "expires_at": "2026-10-03T10:00:00Z"
  }
]
```

---

### 1.6 Terminate Admin Session
`POST /api/platform-admin/auth/sessions/{session_id}/terminate/`
- **Auth:** Platform Admin JWT
- **Description:** Remotely invalidates a specific active session.
- **Response (200 OK):**
```json
{
  "message": "Session terminated successfully"
}
```

---

## 2. Command Center & Dashboard Overview (3 APIs)

### 2.1 Platform Overview KPI Statistics
`GET /api/platform-admin/overview/stats/`
- **Permission:** `dashboard.read`
- **Response (200 OK):**
```json
{
  "total_businesses": 128,
  "active_businesses": 115,
  "suspended_businesses": 8,
  "archived_businesses": 5,
  "total_users": 450,
  "total_invoices_count": 84200,
  "total_revenue_gmv": 154200500.00,
  "open_critical_alerts": 0,
  "pending_approvals_count": 2
}
```

---

### 2.2 Industry Distribution Breakdown
`GET /api/platform-admin/overview/industry-stats/`
- **Permission:** `dashboard.read`
- **Response (200 OK):**
```json
{
  "PHARMACY": 45,
  "GENERAL_RETAIL": 50,
  "FMCG_GROCERY": 20,
  "APPAREL": 8,
  "ELECTRONICS": 5
}
```

---

### 2.3 Live Global Activity Feed
`GET /api/platform-admin/overview/activity-feed/`
- **Permission:** `dashboard.read`
- **Response (200 OK):**
```json
[
  {
    "id": "uuid-1",
    "action": "INVOICE_GENERATED",
    "business_name": "Apollo Care Pharmacy",
    "actor": "cashier@apollo.com",
    "timestamp": "2026-10-02T15:28:10Z"
  }
]
```

---

## 3. Business & Tenant Management (7 APIs)

### 3.1 List All Businesses
`GET /api/platform-admin/businesses/?status=ACTIVE&industry=PHARMACY&search=Apollo`
- **Permission:** `business.read`
- **Query Params:** `status`, `industry`, `search`, `page`, `page_size`
- **Response (200 OK):** Paginated array of business tenant summaries.

---

### 3.2 Business Detail Inspection
`GET /api/platform-admin/businesses/{business_id}/`
- **Permission:** `business.read`
- **Response (200 OK):** Complete business profile, locations list, subscription details, feature flags, member count, and lifetime GMV.

---

### 3.3 Suspend Business
`POST /api/platform-admin/businesses/{business_id}/suspend/`
- **Permission:** `business.suspend`
- **Request Body:**
```json
{
  "reason": "Payment past due for 3 consecutive billing cycles."
}
```
- **Response (200 OK):**
```json
{
  "message": "Business suspended successfully",
  "status": "SUSPENDED"
}
```

---

### 3.4 Reactivate Business
`POST /api/platform-admin/businesses/{business_id}/activate/`
- **Permission:** `business.activate`
- **Request Body:**
```json
{
  "reason": "Outstanding dues cleared by owner."
}
```
- **Response (200 OK):**
```json
{
  "message": "Business reactivated successfully",
  "status": "ACTIVE"
}
```

---

### 3.5 Archive Business
`POST /api/platform-admin/businesses/{business_id}/archive/`
- **Permission:** `business.archive`
- **Request Body:**
```json
{
  "reason": "Owner requested temporary commercial freeze."
}
```
- **Response (200 OK):** Updated business object with `status: "ARCHIVED"`.

---

### 3.6 Override Feature Flags
`POST /api/platform-admin/businesses/{business_id}/features/`
- **Permission:** `business.features`
- **Request Body:**
```json
{
  "features": {
    "track_batches": true,
    "track_expiry": true,
    "has_prescriptions": false
  },
  "reason": "Enabled advanced inventory tracking per client request."
}
```
- **Errors:** `422 Unprocessable Entity` if attempting to disable `track_batches` while non-zero stock batches exist.

---

### 3.7 Request Permanent Business Deletion (Four-Eyes)
`POST /api/platform-admin/businesses/{business_id}/delete-request/`
- **Permission:** `business.delete`
- **Request Body:**
```json
{
  "reason": "Formal contract termination requested by tenant legal entity."
}
```
- **Response (202 Accepted):**
```json
{
  "message": "Deletion request registered. Pending second admin approval.",
  "approval_id": "c1d2e3f4-a5b6-7890-1234-56789abcdef0",
  "status": "PENDING"
}
```

---

## 4. Global User Directory (5 APIs)

### 4.1 List All Global Users
`GET /api/platform-admin/users/?search=john&is_active=true`
- **Permission:** `user.read`
- **Response (200 OK):** Paginated list of users with linked business count.

---

### 4.2 User Detail Inspection
`GET /api/platform-admin/users/{user_id}/`
- **Permission:** `user.read`
- **Response (200 OK):** User account details, login history, and owned businesses.

---

### 4.3 Get User Store Affiliations
`GET /api/platform-admin/users/{user_id}/memberships/`
- **Permission:** `user.read`
- **Response (200 OK):** List of all `BusinessMember` associations, roles (`OWNER`, `MANAGER`, `STAFF`), and joining dates.

---

### 4.4 Deactivate Global User Account
`POST /api/platform-admin/users/{user_id}/deactivate/`
- **Permission:** `user.deactivate`
- **Request Body:**
```json
{
  "reason": "Security protocol: Compromised credentials reported."
}
```
- **Response (200 OK):** Account `is_active` set to `false`.

---

### 4.5 Reactivate Global User Account
`POST /api/platform-admin/users/{user_id}/activate/`
- **Permission:** `user.activate`
- **Response (200 OK):** Account `is_active` set to `true`.

---

## 5. Platform RBAC & Admin Roles (6 APIs)

### 5.1 List Platform Admins
`GET /api/platform-admin/rbac/admins/`
- **Permission:** `admin.read`
- **Response (200 OK):** List of all platform admin operators and their roles.

---

### 5.2 Invite New Platform Admin
`POST /api/platform-admin/rbac/admins/invite/`
- **Permission:** `admin.invite`
- **Request Body:**
```json
{
  "email": "ops.lead@muniim.internal",
  "full_name": "Operations Lead",
  "role": "OPERATIONS_ADMIN",
  "temporary_password": "TempPassword2026!"
}
```
- **Response (201 Created):** Created admin object.

---

### 5.3 List Predefined Platform Roles
`GET /api/platform-admin/rbac/roles/`
- **Permission:** `rbac.read`
- **Response (200 OK):** List of all 7 platform roles with human-readable titles.

---

### 5.4 Permission Catalog & Matrix
`GET /api/platform-admin/rbac/permissions/`
- **Permission:** `rbac.read`
- **Response (200 OK):** Full 30-item permission catalog and complete role-permission mapping dictionary.

---

### 5.5 Assign Role to Platform Admin
`POST /api/platform-admin/rbac/admins/{admin_id}/assign-role/`
- **Permission:** `rbac.manage`
- **Request Body:**
```json
{
  "role": "SECURITY_ADMIN",
  "reason": "Promoted to Security Operations Lead."
}
```
- **Response (200 OK):** Updated admin details with newly assigned capabilities.

---

### 5.6 Revoke / Demote Admin Role
`POST /api/platform-admin/rbac/admins/{admin_id}/revoke-role/`
- **Permission:** `rbac.manage`
- **Request Body:**
```json
{
  "reason": "Operator left team; demoted to read-only."
}
```
- **Response (200 OK):** Demoted to `READ_ONLY_ADMIN`.

---

## 6. Immutable Audit Logs & Retention (3 APIs)

### 6.1 Query Audit Logs
`GET /api/platform-admin/audit/logs/?category=SECURITY&risk_level=HIGH&page=1`
- **Permission:** `audit.read`
- **Query Params:** `category`, `action`, `risk_level`, `business_id`, `actor_email`, `from_date`, `to_date`
- **Response (200 OK):** Paginated array of audit log entries.

---

### 6.2 Audit State Diff Inspector
`GET /api/platform-admin/audit/logs/{log_id}/`
- **Permission:** `audit.read`
- **Response (200 OK):** Full log detail with parsed `before_state` vs `after_state` JSON diff.

---

### 6.3 Retention Policies & Statutory Schedule
`GET /api/platform-admin/audit/retention-policies/`
- **Permission:** `audit.read`
- **Response (200 OK):**
```json
{
  "tax_and_invoices_retention_days": 2190,
  "audit_logs_retention_days": 2555,
  "session_token_expiry_hours": 24,
  "jurisdiction": "Indian CGST Act & Companies Act 2013"
}
```

---

## 7. Four-Eyes Approvals (5 APIs)

### 7.1 List Approvals Queue & Filtered History
`GET /api/platform-admin/approvals/?status=ALL&q={search}&time_range=7d&page=1&page_size=20`
- **Permission:** `approval.read`
- **Query Parameters:**
  - `status`: `PENDING`, `APPROVED` (matches `EXECUTED`), `REJECTED`, or `ALL` (default if omitted is `PENDING` for queue mode)
  - `q` / `search`: Search request ID, requester email/name, decider email/name, target business/user, or justification
  - `time_range`: `7d` / `30d` / `today` / `90d`
  - `from_date` / `to_date`: ISO date filters
  - `requester`: Filter by requester admin ID or email
  - `action_type`: `BUSINESS_PERMANENT_DELETE`, etc.
  - `page` / `page_size`: Optional pagination
- **Response (200 OK):**
  - `data`: List of approval requests with `target_user`, `governance_status`, `submitted_at`, and decision metadata.
  - `stats`: Real-time aggregated card counters (`pending`, `approved`, `rejected`, `total`).
  - `meta`: Pagination data and totals.

---

### 7.2 Approval Statistics & Command Metrics
`GET /api/platform-admin/approvals/stats/`
- **Permission:** `approval.read`
- **Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "pending": 7,
    "approved": 184,
    "rejected": 10,
    "total": 201
  }
}
```

---

### 7.3 Approval Detail
`GET /api/platform-admin/approvals/{approval_id}/`
- **Permission:** `approval.read`
- **Response (200 OK):** Full proposal payload, requesting admin, target entity, risk level, decision notes, and execution results.

---

### 7.3 Approve Request
`POST /api/platform-admin/approvals/{approval_id}/approve/`
- **Permission:** `approval.decide`
- **Request Body:**
```json
{
  "decision_note": "Reviewed client termination form. Verified and approved."
}
```
- **Response (200 OK):** Status updated to `EXECUTED` with execution results.
- **Errors:** `400 Bad Request` (Requester cannot approve their own request).

---

### 7.4 Reject Request
`POST /api/platform-admin/approvals/{approval_id}/reject/`
- **Permission:** `approval.decide`
- **Request Body:**
```json
{
  "decision_note": "Rejected. Tenant has pending dispute under review."
}
```
- **Response (200 OK):** Status updated to `REJECTED`.

---

## 8. Operations & System Health (6 APIs)

### 8.1 Subsystem Health Probes
`GET /api/platform-admin/operations/health/`
- **Permission:** `operations.read`
- **Response (200 OK):**
```json
{
  "status": "HEALTHY",
  "timestamp": "2026-10-02T15:30:00Z",
  "checks": {
    "database": {"status": "HEALTHY", "latency_ms": 1.4},
    "storage": {"status": "HEALTHY", "writable": true},
    "queue": {"status": "HEALTHY"}
  }
}
```

---

### 8.2 List Incidents
`GET /api/platform-admin/operations/incidents/`
- **Permission:** `operations.read`
- **Response (200 OK):** List of platform incidents with severity and timeline.

---

### 8.3 Create Incident
`POST /api/platform-admin/operations/incidents/create/`
- **Permission:** `operations.manage`
- **Request Body:**
```json
{
  "title": "Degraded SMS Notification Delivery",
  "description": "Third-party SMS gateway latency elevated.",
  "severity": "SEV3",
  "affected_services": ["sms_gateway", "otp_delivery"]
}
```
- **Response (201 Created):** Created `PlatformIncident` record.

---

### 8.4 Post Incident Update
`POST /api/platform-admin/operations/incidents/{incident_id}/update/`
- **Permission:** `operations.manage`
- **Request Body:**
```json
{
  "status": "RESOLVED",
  "message": "Switched to secondary SMS provider route. Latency normal."
}
```
- **Response (200 OK):** Updated incident with appended timeline entry.

---

### 8.5 List Maintenance Windows
`GET /api/platform-admin/operations/maintenance/`
- **Permission:** `operations.read`
- **Response (200 OK):** Active and upcoming scheduled maintenance windows.

---

### 8.6 Schedule Maintenance Window
`POST /api/platform-admin/operations/maintenance/schedule/`
- **Permission:** `operations.manage`
- **Request Body:**
```json
{
  "title": "Quarterly DB Index Optimization",
  "scope": "FULL_PLATFORM",
  "starts_at": "2026-10-15T02:00:00Z",
  "ends_at": "2026-10-15T04:00:00Z",
  "user_message": "Scheduled maintenance. Service will experience brief downtime."
}
```
- **Response (201 Created):** Created `MaintenanceWindow` record.

---

## 9. Alert Center (4 APIs)

### 9.1 List Active Alerts
`GET /api/platform-admin/alerts/?severity=CRITICAL&status=OPEN`
- **Permission:** `alerts.read`
- **Response (200 OK):** List of deduplicated system alerts with occurrence counts.

---

### 9.2 Acknowledge Alert
`POST /api/platform-admin/alerts/{alert_id}/acknowledge/`
- **Permission:** `alerts.manage`
- **Response (200 OK):** Status updated to `ACKNOWLEDGED`.

---

### 9.3 Resolve Alert
`POST /api/platform-admin/alerts/{alert_id}/resolve/`
- **Permission:** `alerts.manage`
- **Response (200 OK):** Status updated to `RESOLVED`.

---

### 9.4 Suppress Recurring Alert
`POST /api/platform-admin/alerts/{alert_id}/suppress/`
- **Permission:** `alerts.manage`
- **Response (200 OK):** Status updated to `SUPPRESSED`.

---

## 10. Data Export Center (4 APIs)

### 10.1 Request Bulk Data Export
`POST /api/platform-admin/exports/request/`
- **Permission:** `exports.request`
- **Request Body:**
```json
{
  "export_type": "BUSINESSES",
  "format": "CSV",
  "purpose": "Quarterly commercial growth audit.",
  "is_sensitive": false
}
```
- **Response (201 Created):** Created export job.

---

### 10.2 List Export Requests
`GET /api/platform-admin/exports/`
- **Permission:** `exports.read`
- **Response (200 OK):** List of data export jobs and statuses.

---

### 10.3 Check Export Progress
`GET /api/platform-admin/exports/{export_id}/status/`
- **Permission:** `exports.read`
- **Response (200 OK):** Current status (`GENERATING`, `READY`, `FAILED`), record count, and file size.

---

### 10.4 Secure Download Export
`GET /api/platform-admin/exports/{export_id}/download/`
- **Permission:** `exports.download`
- **Response (200 OK):** Binary file stream with `Content-Disposition: attachment`.

---

## 11. SaaS Plans & Subscriptions (8 APIs)

### 11.1 List SaaS Plans
`GET /api/platform-admin/plans/`
- **Permission:** `plans.read`
- **Response (200 OK):** List of all commercial plans, prices, limits, and entitlements.

---

### 11.2 Create or Update Plan
`POST /api/platform-admin/plans/save/`
- **Permission:** `plans.manage`
- **Request Body:**
```json
{
  "code": "GROWTH_2026",
  "name": "Growth Pro Tier",
  "billing_interval": "MONTHLY",
  "price_amount": 1999.00,
  "currency": "INR",
  "limits": {
    "max_users": 10,
    "max_locations": 3,
    "max_invoices_per_month": 5000
  },
  "entitlements": {
    "advanced_reports": true,
    "whatsapp_invoicing": true
  }
}
```
- **Response (200 OK / 201 Created):** Saved plan record.

---

### 11.3 List Subscriptions
`GET /api/platform-admin/subscriptions/?status=TRIAL`
- **Permission:** `subscriptions.read`
- **Response (200 OK):** Paginated list of tenant subscriptions and expiration dates.

---

### 11.4 Assign Subscription Plan to Business
`POST /api/platform-admin/subscriptions/assign/`
- **Permission:** `subscriptions.manage`
- **Request Body:**
```json
{
  "business_id": "uuid-here",
  "plan_id": "plan-uuid-here",
  "status": "ACTIVE",
  "duration_months": 12
}
```
- **Response (200 OK):** Updated subscription record.

---

### 11.5 Extend Trial Period
`POST /api/platform-admin/subscriptions/{subscription_id}/extend-trial/`
- **Permission:** `subscriptions.manage`
- **Request Body:**
```json
{
  "extension_days": 14,
  "reason": "Client requested extension for multi-branch onboarding."
}
```
- **Response (200 OK):**
```json
{
  "message": "Trial extended by 14 days",
  "new_trial_ends_at": "2026-10-30T23:59:59Z"
}
```

---

### 11.6 Platform Usage & Commercial Analytics
`GET /api/platform-admin/analytics/usage/`
- **Permission:** `analytics.read`
- **Response (200 OK):** Monthly Active Businesses (MAB), subscription MRR, invoice volume velocity, and trial-to-paid conversion rate.

---

### 11.7 List & Create Promo Coupons
`GET /api/platform-admin/coupons/?is_active=true&search=SAVE`
- **Permission:** `plans.read`
- **Response (200 OK):** List of promo coupons with discount value, usage limits, redemptions, and expiry status.

`POST /api/platform-admin/coupons/`
- **Permission:** `plans.manage`
- **Request Body:**
```json
{
  "code": "FESTIVE25",
  "description": "Diwali Festival 25% Off",
  "discount_type": "PERCENTAGE",
  "discount_value": 25.00,
  "min_order_value": 1000.00,
  "max_discount_amount": 750.00,
  "valid_from": "2026-11-12T00:00:00Z",
  "valid_to": "2026-12-31T23:59:59Z",
  "max_uses": 200,
  "is_active": true,
  "applicable_plan_ids": ["uuid-of-growth-plan"]
}
```
- **Response (201 Created):** Created coupon object.

---

### 11.8 Retrieve, Update & Delete Coupon
`GET /api/platform-admin/coupons/{coupon_id}/`
- **Permission:** `plans.read`
- **Response (200 OK):** Detailed coupon object.

`PATCH /api/platform-admin/coupons/{coupon_id}/`
- **Permission:** `plans.manage`
- **Request Body:** Partial update fields (`discount_value`, `max_uses`, `is_active`, `valid_to`, etc.).
- **Response (200 OK):** Updated coupon object.

`DELETE /api/platform-admin/coupons/{coupon_id}/`
- **Permission:** `plans.manage`
- **Response (200 OK):**
```json
{
  "success": true,
  "message": "Coupon 'FESTIVE25' deleted successfully."
}
```
*(Note: If the coupon has already been redeemed by merchants, it is safely soft-deactivated `is_active=False` rather than hard deleted, preserving audit history).*

---

# SECTION 2: TENANT CORE ERP APIS

Base URL: `/api/`

---

## 12. Accounts & User Auth (`/api/auth/`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/register/` | Register new user account. | None |
| `POST` | `/api/auth/login/` | Authenticate user, set `muniim_access` cookie. | None |
| `POST` | `/api/auth/logout/` | Terminate session and clear cookie. | Tenant User JWT |
| `POST` | `/api/auth/refresh/` | Refresh expired access token using refresh cookie. | Tenant Refresh JWT |
| `GET` | `/api/auth/csrf/` | Retrieve CSRF cookie token. | None |
| `GET` | `/api/auth/me/` | Get authenticated user profile. | Tenant User JWT |
| `POST` | `/api/auth/change-password/` | Change account password. | Tenant User JWT |

---

## 13. Multi-Business Tenants & Branches (`/api/tenants/`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/tenants/my-businesses/` | List all businesses accessible to logged-in user. | Tenant User JWT |
| `GET/PUT`| `/api/tenants/business-profile/` | Inspect and update current business profile. | Tenant User JWT |
| `POST` | `/api/tenants/business-profile/logo/` | Upload business header logo. | Tenant User JWT |
| `POST` | `/api/tenants/business-profile/qr-code/` | Upload business payment UPI QR image. | Tenant User JWT |
| `GET/POST`| `/api/tenants/businesses/` | List and create business tenants. | Tenant User JWT |
| `GET/PUT` | `/api/tenants/businesses/{id}/` | Get/update specific business. | Tenant User JWT |
| `GET/POST`| `/api/tenants/members/` | List and invite staff members. | Tenant User JWT (Owner/Manager) |
| `GET/POST`| `/api/tenants/locations/` | List and create branch stores/warehouses. | Tenant User JWT |
| `GET/PUT` | `/api/tenants/locations/{id}/` | Update store details or toggle default branch. | Tenant User JWT |

---

## 14. Product Catalog (`/api/catalog/`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET/POST`| `/api/catalog/categories/` | List and create product categories. | Tenant User JWT |
| `GET/PUT` | `/api/catalog/categories/{id}/`| Update category details. | Tenant User JWT |
| `GET/POST`| `/api/catalog/units/` | List and create units of measurement. | Tenant User JWT |
| `GET/PUT` | `/api/catalog/units/{id}/` | Update unit details. | Tenant User JWT |
| `GET/POST`| `/api/catalog/products/` | List and create products (supports barcode search).| Tenant User JWT |
| `GET/PUT` | `/api/catalog/products/{id}/` | Update product master data. | Tenant User JWT |
| `DELETE` | `/api/catalog/products/{id}/` | Soft-delete product (clears active stock). | Tenant User JWT |

---

## 15. Inventory & Stock Ledger (`/api/inventory/`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/inventory/stock-in/` | Manual inward stock addition. | Tenant User JWT |
| `POST` | `/api/inventory/stock-out/` | Manual outward stock removal. | Tenant User JWT |
| `GET` | `/api/inventory/current-stock/` | Real-time on-hand stock balance per location. | Tenant User JWT |
| `POST` | `/api/inventory/stock-adjustment/` | Physical audit count variance adjustment. | Tenant User JWT |
| `GET` | `/api/inventory/history/` | Double-entry stock movement audit ledger. | Tenant User JWT |
| `GET` | `/api/inventory/low-stock/` | Filter products falling below `reorder_level`. | Tenant User JWT |
| `GET/POST`| `/api/inventory/batches/` | List and inspect pharmaceutical/expiry batches.| Tenant User JWT |

---

## 16. Partners — Customers & Suppliers (`/api/`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET/POST`| `/api/customers/` | List and register retail/B2B customers. | Tenant User JWT |
| `GET/PUT` | `/api/customers/{id}/` | Update customer contact & GST details. | Tenant User JWT |
| `GET/POST`| `/api/suppliers/` | List and register procurement vendors. | Tenant User JWT |
| `GET/PUT` | `/api/suppliers/{id}/` | Update supplier contact & GST details. | Tenant User JWT |

---

## 17. Purchases & Inward Procurement (`/api/`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET/POST`| `/api/purchases/` | List and create purchase bills (auto-stocks inventory). | Tenant User JWT |
| `GET/PUT` | `/api/purchases/{id}/` | Purchase bill detail and line items. | Tenant User JWT |
| `GET` | `/api/purchases/{id}/pdf/` | Generate downloadable Purchase Order / Bill PDF. | Tenant User JWT |
| `GET/POST`| `/api/purchase-items/` | Query purchase line item items. | Tenant User JWT |

---

## 18. Sales & Invoicing (`/api/`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET/PUT` | `/api/invoice-settings/` | Configure thermal/A4 invoice templates, logo position, prefix. | Tenant User JWT |
| `GET/POST`| `/api/invoices/` | List and create POS sales invoices (depletes stock). | Tenant User JWT |
| `GET/PUT` | `/api/invoices/{id}/` | Invoice detail, tax summary, payment status. | Tenant User JWT |
| `GET` | `/api/invoices/{id}/pdf/` | Generate branded GST invoice PDF with logo & UPI QR. | Tenant User JWT |
| `GET/POST`| `/api/invoice-items/` | Query invoice line items. | Tenant User JWT |

---

## 19. Pharmacy & Clinical Compliance (`/api/pharmacy/`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET/POST`| `/api/pharmacy/medicine-profiles/` | List and create drug profiles (dosage, schedule). | Tenant User JWT |
| `GET/PUT` | `/api/pharmacy/medicine-profiles/{id}/` | Update medicine dosage & schedule type. | Tenant User JWT |
| `GET/POST`| `/api/pharmacy/batches/` | List and filter medicine batches by expiry date. | Tenant User JWT |
| `GET/POST`| `/api/pharmacy/prescriptions/` | Register doctor prescription and patient details. | Tenant User JWT |
| `GET/PUT` | `/api/pharmacy/prescriptions/{id}/` | Prescription detail and prescribed drugs. | Tenant User JWT |

---

## 20. Reports & Analytics (`/api/reports/`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/reports/today-sales/` | Today's total sales volume, bill count, average order value. | Tenant User JWT |
| `GET` | `/api/reports/monthly-sales/` | Monthly revenue trends and tax breakdown. | Tenant User JWT |
| `GET` | `/api/reports/top-selling-products/` | Top 10 revenue generating products. | Tenant User JWT |
| `GET` | `/api/reports/stock-report/` | Valuation of inventory across all store branches. | Tenant User JWT |
| `GET` | `/api/reports/dashboard-summary/` | Executive dashboard KPI summary. | Tenant User JWT |
| `GET` | `/api/reports/recent-invoices/` | Recent billing transactions stream. | Tenant User JWT |

---

## 21. Billing, Subscriptions & Razorpay Payment Gateway (`/api/billing/`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/billing/plans/` | List all 4 subscription packages (`Trial Plan`, `Starter`, `Growth`, `Business`) with limits, entitlements, and duration pricing options. | Public (None) |
| `POST` | `/api/billing/validate-coupon/` | Validate a promo discount coupon against a chosen plan duration before checkout, calculate prorated credit for remaining days (if switching plans), and preview net checkout breakdown. | Tenant User JWT |
| `POST` | `/api/billing/create-order/` | Create a cryptographic Razorpay payment order for paid plan durations with automatic deduction of unused credit when upgrading mid-cycle. | Tenant User JWT + `X-Business-Id` |
| `POST` | `/api/billing/verify-payment/` | Verify HMAC-SHA256 signature from Razorpay Checkout, transition payment to SUCCESS, and activate/extend subscription (starts fresh cycle from today on upgrade). | Tenant User JWT + `X-Business-Id` |
| `GET` | `/api/billing/my-subscription/` | Get active business subscription plan, duration (`duration_display`, `duration_type`, `duration_months`), trial status, remaining days, limits, and feature entitlements. | Tenant User JWT + `X-Business-Id` |

### Mid-Cycle Plan Upgrades & Proration Calculation
When an active paid user switches to a different plan before their current cycle expires:
1. **Unused Days Calculation**:
   $$\text{Daily Rate} = \frac{\text{Amount Paid}}{\text{Total Days}}$$
   $$\text{Prorated Credit} = \text{Remaining Days} \times \text{Daily Rate}$$
2. **Order Price Adjustment**:
   $$\text{Final Payable Amount} = \max(0, \text{New Plan Price} - \text{Coupon Discount} - \text{Prorated Credit})$$
3. **Validity Reset**: The upgraded plan cycle begins fresh on the upgrade date (`current_period_start = today`, `current_period_end = today + duration`).
4. **Same-Plan Renewals**: No credit deduction; additional days are stacked/extended onto the existing `current_period_end`.


