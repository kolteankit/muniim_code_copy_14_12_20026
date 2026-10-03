# MUNIIM Platform Admin Panel — Frontend Functionality & Integration Guide

> **Target Audience:** Frontend Engineers (React / Next.js / Vue)  
> **Base URL:** `/api/platform-admin/`  
> **Total Functional Modules:** 11 Modules (54 APIs)  
> **Repository Directory:** `muniim-backened/platform_admin/`  
> **API Docs / Swagger:** `/api/docs/` (Interactive Swagger UI)

---

## 1. System Overview & Architecture for Frontend

The **Platform Control Center (Super Admin)** is a dedicated administrative application used by internal operations, finance, security, and support teams to govern the entire Muniim SaaS platform across all tenant stores.

### Key Architectural Differences from the Tenant Store App

| Feature | Merchant / Store POS App | Platform Super Admin App |
| :--- | :--- | :--- |
| **Base URL** | `/api/` (`/api/sales/`, `/api/inventory/`, etc.) | `/api/platform-admin/` |
| **Tenant Header** | **Requires** `X-Business-Id: <UUID>` | **NO `X-Business-Id` required** (platform-wide access) |
| **User Identity** | Store Users (`accounts.User` + `BusinessMember`) | Platform Admins (`platform_admin.PlatformAdmin`) |
| **Authentication** | Access Cookie (`muniim_access_token`) | Dedicated Admin Cookie (`muniim_admin_access`) |
| **Permissions** | Store Role (`OWNER`, `MANAGER`, `CASHIER`) | Platform RBAC (7 roles, 30+ capabilities) |

---

## 2. API Communication & Security Protocol

### 2.1 Request Headers & Cookie Handling
All requests from the Frontend Admin application must include credentials to send and receive HttpOnly cookies:

* **Fetch API:** `{ credentials: 'include' }`
* **Axios:** `{ withCredentials: true }`
* **Authorization Header Fallback:** If cookies are blocked (cross-domain or mobile environments), send the JWT via `Authorization: Bearer <access_token>`.

### 2.2 Standard API Response Envelopes

#### ✅ Success Response Format
```json
{
  "success": true,
  "message": "Operation completed successfully.",
  "data": { ... },
  "meta": {
    "total_records": 120,
    "total_pages": 6,
    "current_page": 1,
    "page_size": 20
  }
}
```

#### ❌ Error Response Format
```json
{
  "success": false,
  "message": "Human-readable explanation of error.",
  "errors": {
    "field_name": ["Specific validation error message."]
  }
}
```

---

## 3. RBAC & Route/Button Protection Guide

The Super Admin panel supports **7 distinct platform roles**. When an admin logs in or calls `/api/platform-admin/auth/me/`, the backend returns their role and an array of permission strings in `admin.permissions`.

### 3.1 The 7 Roles & Their Personas

1. **`PLATFORM_OWNER`**: Unrestricted full access to every module, feature flag, deletion, and role assignment.
2. **`SECURITY_ADMIN`**: Auth security, admin user invites, RBAC changes, session termination, audit logs, and Four-Eyes approval reviews.
3. **`OPERATIONS_ADMIN`**: Infrastructure health probes, incident commander, maintenance scheduling, alert center, store suspension/activation.
4. **`SUPPORT_ADMIN`**: Read-only store inspection, user directory search, active alerts, and audit trail investigation.
5. **`FINANCE_ADMIN`**: SaaS pricing plans, business subscriptions, trial extensions, and financial metrics.
6. **`ANALYTICS_ADMIN`**: Platform GMV, invoice trends, industry vertical breakdown, data exports.
7. **`READ_ONLY_ADMIN`**: Read-only observation across dashboard, stores, users, alerts, and system health.

### 3.2 Frontend Permission Helper (React/TypeScript Example)
```typescript
export function hasPermission(admin: AdminProfile | null, requiredPerm: string): boolean {
  if (!admin) return false;
  if (admin.role === 'PLATFORM_OWNER') return true;
  return admin.permissions.includes(requiredPerm);
}

// Example usage in component:
{hasPermission(currentAdmin, 'business.suspend') && (
  <Button variant="danger" onClick={handleSuspendStore}>
    Suspend Business
  </Button>
)}
```

---

## 4. Module-by-Module UI Screen Specifications

---

### Module 1: Authentication & Session Security

#### 🖥️ UI Screens & Components
1. **Admin Login Page (`/login`)**: Email and Password form.
2. **MFA Verification Modal / Screen (`/login/mfa`)**: 6-digit TOTP input with auto-submit on 6th digit.
3. **Active Sessions Table (Settings -> Security)**: Device, browser, IP address, login time, and "Revoke Session" button.
4. **Navbar Profile Dropdown**: Shows name, email badge, assigned role, and Logout button.

#### 📡 Endpoints & Payloads

##### 1. Admin Login
* **`POST /api/platform-admin/auth/login/`**
* **Request:**
  ```json
  {
    "email": "owner@muniim.internal",
    "password": "SecurePassword123!"
  }
  ```
* **Response (Direct Login - when MFA is disabled):**
  ```json
  {
    "success": true,
    "message": "Login successful.",
    "admin": {
      "id": "uuid",
      "email": "owner@muniim.internal",
      "full_name": "Platform Owner",
      "role": "PLATFORM_OWNER",
      "mfa_enabled": false,
      "permissions": ["dashboard.read", "business.read", "..."]
    },
    "tokens": {
      "access": "eyJhbGciOi...",
      "refresh": "eyJhbGciOi..."
    }
  }
  ```
  *(Also sets HttpOnly cookie `muniim_admin_access`)*

* **Response (MFA Challenge Required - when MFA is enabled):**
  ```json
  {
    "success": true,
    "mfa_required": true,
    "challenge_token": "eyJhbGciOi... (valid for 5 mins)",
    "message": "Enter your 6-digit authenticator code."
  }
  ```
  *(Frontend redirects to the 6-digit OTP entry screen)*

##### 2. Verify MFA Code
* **`POST /api/platform-admin/auth/mfa/verify/`**
* **Request:**
  ```json
  {
    "challenge_token": "eyJhbGciOi...",
    "totp_code": "482910"
  }
  ```
* **Response:** Returns admin profile, tokens, and sets cookie upon successful verification.

##### 3. Current Admin Profile & Permissions
* **`GET /api/platform-admin/auth/me/`**
* **Response:**
  ```json
  {
    "success": true,
    "admin": {
      "id": "b182fb0b-...",
      "email": "security@muniim.internal",
      "full_name": "Security Officer",
      "role": "SECURITY_ADMIN",
      "is_active": true,
      "mfa_enabled": true,
      "permissions": ["dashboard.read", "admin.read", "audit.read"]
    }
  }
  ```

##### 4. Active Admin Sessions List
* **`GET /api/platform-admin/auth/sessions/`**
* **Response:**
  ```json
  {
    "success": true,
    "sessions": [
      {
        "id": "3c7b8c2d-...",
        "admin_email": "security@muniim.internal",
        "admin_name": "Security Officer",
        "ip_address": "122.161.45.10",
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)...",
        "is_active": true,
        "created_at": "2026-10-03T08:30:00Z",
        "last_active_at": "2026-10-03T09:15:00Z",
        "expires_at": "2026-10-03T10:30:00Z"
      }
    ]
  }
  ```

##### 5. Terminate Session
* **`POST /api/platform-admin/auth/sessions/{id}/terminate/`**
* **Response:** `{"success": true, "message": "Session terminated successfully."}`

##### 6. Logout
* **`POST /api/platform-admin/auth/logout/`**
* **Response:** Clears `muniim_admin_access` cookie and marks session inactive.

---

### Module 2: Command Center & Platform Dashboard

#### 🖥️ UI Screens & Components
1. **Top KPI Metric Cards**:
   * Total Registered Businesses (with sub-chips: Active, Suspended, Archived)
   * Total Platform Users (Active vs Inactive)
   * 30-Day Platform Gross Merchandise Value (GMV in ₹)
   * 30-Day Total Invoices Issued
2. **Industry Vertical Breakdown Chart**:
   * Donut chart / bar chart comparing `PHARMACY`, `GENERAL_RETAIL`, `GROCERY`, etc.
   * Shows Store count and 30-day sales volume per industry vertical.
3. **Live Activity Feed (Real-Time Timeline)**:
   * Latest 20 platform security & business events with color-coded risk tags (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`).

#### 📡 Endpoints

* **`GET /api/platform-admin/overview/stats/`**
  ```json
  {
    "success": true,
    "data": {
      "businesses": { "total": 142, "active": 130, "suspended": 8, "archived": 4 },
      "users": { "total": 850, "active": 810 },
      "financials_30d": {
        "platform_gmv": 14850020.50,
        "invoice_count": 9420,
        "currency": "INR"
      },
      "timestamp": "2026-10-03T10:00:00Z"
    }
  }
  ```

* **`GET /api/platform-admin/overview/industry-stats/`**
  ```json
  {
    "success": true,
    "data": [
      {
        "industry_code": "PHARMACY",
        "industry_name": "Pharmacy / Chemist",
        "business_count": 84,
        "gmv_30d": 9450000.00
      },
      {
        "industry_code": "GENERAL_RETAIL",
        "industry_name": "General Retail",
        "business_count": 58,
        "gmv_30d": 5400020.50
      }
    ]
  }
  ```

* **`GET /api/platform-admin/overview/activity-feed/`**
  ```json
  {
    "success": true,
    "data": [
      {
        "id": "uuid",
        "actor_email": "owner@muniim.internal",
        "category": "ADMIN",
        "action": "business.suspend",
        "outcome": "SUCCESS",
        "risk_level": "HIGH",
        "target_type": "Business",
        "target_id": "uuid",
        "business_name": "Apollo Store",
        "reason": "GST non-compliance check",
        "occurred_at": "2026-10-03T09:40:00Z"
      }
    ]
  }
  ```

---

### Module 3: Business & Tenant Management

#### 🖥️ UI Screens & Components
1. **Business Directory Table (`/businesses`)**:
   * Search input: Searches by Store Name, GSTIN, Owner Email, City, or State.
   * Filter dropdowns: Industry Vertical (`PHARMACY`, `GENERAL_RETAIL`, etc.), Status (`ACTIVE`, `SUSPENDED`, `ARCHIVED`).
   * Pagination controls (Page number, Page size 10/20/50).
2. **Business Detail Drawer / Page (`/businesses/:id`)**:
   * Overview: GSTIN, City, State, Currency, Timezone, Owner contact.
   * Locations list (Stores & Warehouses with address & active status).
   * Members table (Staff names, roles `OWNER`/`MANAGER`/`CASHIER`).
   * Active SaaS Plan & current status.
   * 30-Day store revenue & invoice count summary.
3. **Store Lifecycle Action Dialogs**:
   * **Suspend Business Modal**: Mandatory reason textarea (`"Why is this store being suspended?"`).
   * **Reactivate Business Button**: Instant confirmation prompt.
   * **Archive Store Modal**: Soft-deletes closed businesses while keeping tax records.
   * **Feature Flags Drawer**: Toggles modules (`track_batches`, `has_prescriptions`, `barcode_scanning`).
     > ⚠️ *Important UI Note:* If disabling `track_batches`, backend enforces that active inventory batches must be 0. If inventory exists, display an alert explaining why the toggle was blocked.
   * **Request Deletion Modal**: Prompts for mandatory reason. Explains that this initiates a **Four-Eyes Approval Request** and does NOT hard delete data (it tombstones and anonymizes PII).

#### 📡 Endpoints

* **`GET /api/platform-admin/businesses/?q={search}&industry={code}&status={ACTIVE}&page=1&page_size=20`**
* **`GET /api/platform-admin/businesses/{id}/`**
* **`POST /api/platform-admin/businesses/{id}/suspend/`**
  * Body: `{"reason": "Payment default for 60 days."}`
* **`POST /api/platform-admin/businesses/{id}/activate/`** (No body required)
* **`POST /api/platform-admin/businesses/{id}/archive/`**
  * Body: `{"reason": "Merchant officially closed operations."}`
* **`PATCH /api/platform-admin/businesses/{id}/features/`**
  * Body: `{"features": {"track_batches": true, "has_prescriptions": false}}`
* **`POST /api/platform-admin/businesses/{id}/delete-request/`**
  * Body: `{"reason": "Written request from business owner under statutory right."}`

---

### Module 4: Global User Directory

#### 🖥️ UI Screens & Components
1. **Global Users Table (`/users`)**:
   * Real-time search across all stores by Name, Email, or Phone.
   * Filters: Active/Inactive status, Account role.
   * Shows total stores affiliated with each user.
2. **User Profile & Store Memberships Drawer (`/users/:id`)**:
   * Displays all businesses where this user has an account, their store role (`OWNER`, `MANAGER`, `STAFF`), active status, and join date.
3. **Deactivate User Confirmation Modal**:
   * Requires mandatory reason (minimum 5 characters).
   * Warns that this disables login access across *all* affiliated stores.
4. **Reactivate User Button**:
   * Re-enables the user's login access.

#### 📡 Endpoints

* **`GET /api/platform-admin/users/?q={search}&is_active=true&role=admin&page=1`**
* **`GET /api/platform-admin/users/{id}/`**
* **`GET /api/platform-admin/users/{id}/memberships/`**
* **`POST /api/platform-admin/users/{id}/deactivate/`**
  * Body: `{"reason": "Terminated employee suspected of credential leak."}`
* **`POST /api/platform-admin/users/{id}/activate/`** (No body required)

---

### Module 5: Platform RBAC & Admin Governance

#### 🖥️ UI Screens & Components
1. **Platform Admins List (`/rbac/admins`)**:
   * Lists super admins with their role badge, MFA status indicator, last login IP, and lock status.
2. **Invite Admin Modal**:
   * Form: Email, Full Name, Role dropdown (7 roles), Temporary Password.
3. **Role & Permission Matrix View (`/rbac/roles` & `/rbac/permissions`)**:
   * Accordion or matrix displaying system capabilities grouped by resource (`business`, `user`, `audit`, `plans`, `operations`, `alerts`, `exports`).
4. **Change Role Modal**:
   * Dropdown to promote/demote an admin with a mandatory reason field.
   * Prevents self-modification in the UI.

#### 📡 Endpoints

* **`GET /api/platform-admin/rbac/admins/`**
* **`POST /api/platform-admin/rbac/admins/invite/`**
  * Body:
    ```json
    {
      "email": "rajesh.support@muniim.internal",
      "full_name": "Rajesh Sharma",
      "role": "SUPPORT_ADMIN",
      "temporary_password": "TempPassword2026!"
    }
    ```
* **`GET /api/platform-admin/rbac/roles/`**
* **`GET /api/platform-admin/rbac/permissions/`**
* **`POST /api/platform-admin/rbac/admins/{id}/assign-role/`**
  * Body: `{"role": "OPERATIONS_ADMIN", "reason": "Transferred to NOC team"}`
* **`POST /api/platform-admin/rbac/admins/{id}/revoke-role/`** (Demotes to `READ_ONLY_ADMIN`)

---

### Module 6: Immutable Audit Logs & Retention

#### 🖥️ UI Screens & Components
1. **Audit Logs Ledger Table (`/audit`)**:
   * Multi-attribute filters: Category (`AUTH`, `ADMIN`, `DATA`, `CONFIG`, `SECURITY`, `BILLING`), Action keyword, Actor email, Business UUID, Risk Level (`LOW` to `CRITICAL`), Outcome (`SUCCESS`, `DENIED`, `FAILED`), and Date Range (`from_date`, `to_date`).
2. **Audit State Diff Drawer (`/audit/:id`)**:
   * Side-by-side or unified JSON diff showing `before_state` vs `after_state`.
   * Displays actor IP address, User-Agent, exact timestamp, and submitted justification.
3. **Statutory Retention Policies Modal**:
   * Displays 6-year retention schedule (CGST Sec 36) and data protection policies.

#### 📡 Endpoints

* **`GET /api/platform-admin/audit/logs/?category=ADMIN&risk_level=HIGH&page=1`**
* **`GET /api/platform-admin/audit/logs/{id}/`**
* **`GET /api/platform-admin/audit/retention-policies/`**

---

### Module 7: Four-Eyes Approvals / Dual Control

#### 🖥️ UI Screens & Components
1. **Pending Approvals Queue (`/approvals`)**:
   * Shows action type (e.g., `BUSINESS_PERMANENT_DELETE`), Requester name/email, target store, risk level, and time elapsed.
   * Tab filters: `PENDING`, `APPROVED`, `REJECTED`, `EXECUTED`.
2. **Approval Request Review Modal**:
   * Displays full payload and requester's reason.
   * **Four-Eyes Enforcement Rule:** If `requested_by.id === currentAdmin.id`, the "Approve" button must be **disabled** with tooltip: *"Four-Eyes Policy: You cannot approve your own request."*
3. **Approve Action**:
   * Optional decision note input. Executes the sensitive action immediately upon confirmation.
4. **Reject Action Modal**:
   * Mandatory decision note input explaining why the action was rejected.

#### 📡 Endpoints

* **`GET /api/platform-admin/approvals/?status=PENDING`**
* **`GET /api/platform-admin/approvals/{id}/`**
* **`POST /api/platform-admin/approvals/{id}/approve/`**
  * Body: `{"decision_note": "Verified with compliance committee. Approved."}`
* **`POST /api/platform-admin/approvals/{id}/reject/`**
  * Body: `{"decision_note": "Missing statutory authorization letter."}`

---

### Module 8: Operations & System Health

#### 🖥️ UI Screens & Components
1. **System Health Status Board (`/operations/health`)**:
   * Overall Status Badge (`HEALTHY`, `DEGRADED`, `DOWN`).
   * Service Cards: PostgreSQL Database, Redis Cache, Cloudinary Storage.
   * Displays real-time latency in milliseconds (`latency_ms`).
   * "Refresh Health" button (cached 60s by backend).
2. **Incidents Center (`/operations/incidents`)**:
   * Incident list with severity tags (`SEV1 - Outage`, `SEV2 - Major`, `SEV3 - Minor`, `SEV4 - Low`).
   * "Declare Incident" button and modal (Title, Description, Severity, Affected Services).
   * Incident Timeline view with "Post Update" input (`OPEN`, `INVESTIGATING`, `MITIGATED`, `RESOLVED`, `CLOSED`).
3. **Maintenance Windows Scheduler (`/operations/maintenance`)**:
   * List of scheduled and historical downtime windows.
   * Schedule Maintenance Modal: Start time, End time, Scope (`FULL_PLATFORM`, `PHARMACY`, `GENERAL_RETAIL`, `BUSINESS`), and user broadcast message banner text.

#### 📡 Endpoints

* **`GET /api/platform-admin/operations/health/`**
* **`GET /api/platform-admin/operations/incidents/`**
* **`POST /api/platform-admin/operations/incidents/`**
  * Body:
    ```json
    {
      "title": "Payment Gateway Timeout",
      "description": "UPI webhook notifications delayed",
      "severity": "SEV2",
      "affected_services": ["POS Checkout", "Invoicing"]
    }
    ```
* **`POST /api/platform-admin/operations/incidents/{id}/update/`**
  * Body:
    ```json
    {
      "message": "Gateway rerouted through secondary provider. Latency normalized.",
      "status": "RESOLVED"
    }
    ```
* **`GET /api/platform-admin/operations/maintenance/`**
* **`POST /api/platform-admin/operations/maintenance/schedule/`**
  * Body:
    ```json
    {
      "title": "Database Index Optimization",
      "scope": "FULL_PLATFORM",
      "starts_at": "2026-10-10T02:00:00Z",
      "ends_at": "2026-10-10T04:00:00Z",
      "user_message": "Scheduled maintenance: Muniim will be read-only between 2:00 AM and 4:00 AM IST."
    }
    ```

---

### Module 9: Alert Center

#### 🖥️ UI Screens & Components
1. **Active Alerts Feed (`/alerts`)**:
   * Severity filters: `CRITICAL` (Red), `WARNING` (Orange), `NOTICE` (Blue).
   * Category filters: `SECURITY`, `INFRASTRUCTURE`, `BILLING`, `PERFORMANCE`, `SYSTEM`.
   * Deduplication Counter badge: shows number of times this event occurred (`occurrence_count`).
2. **Alert Action Buttons**:
   * **Acknowledge**: Marks alert as actively investigated.
   * **Resolve**: Closes alert and removes from open feed.
   * **Suppress / Silence**: Mutes recurring alert with mandatory reason.

#### 📡 Endpoints

* **`GET /api/platform-admin/alerts/?severity=CRITICAL&status=OPEN`**
* **`POST /api/platform-admin/alerts/{id}/acknowledge/`**
* **`POST /api/platform-admin/alerts/{id}/resolve/`**
* **`POST /api/platform-admin/alerts/{id}/suppress/`**
  * Body: `{"reason": "Known issue under active patch release."}`

---

### Module 10: Data Export Center

#### 🖥️ UI Screens & Components
1. **Request Export Modal**:
   * Export Type: `BUSINESSES`, `USERS`, `INVOICES`, `PRODUCTS`, `AUDIT_LOGS`.
   * Scope: Platform-wide or filtered to a single Store UUID.
   * Format selection: `CSV`.
   * Mandatory "Business Purpose" input.
2. **Export History & Download Table (`/exports`)**:
   * Shows status badge (`READY`, `DOWNLOADED`, `EXPIRED`).
   * Download button triggers browser file download.

#### 📡 Endpoints

* **`POST /api/platform-admin/exports/request/`**
  * Body:
    ```json
    {
      "export_type": "INVOICES",
      "scope_business_id": "optional-uuid",
      "format": "CSV",
      "purpose": "Quarterly GST reconciliation audit",
      "filters": {}
    }
    ```
* **`GET /api/platform-admin/exports/`**
* **`GET /api/platform-admin/exports/{id}/status/`**
* **`GET /api/platform-admin/exports/{id}/download/`** (Streams CSV file download)

---

### Module 11: SaaS Plans & Subscriptions

#### 🖥️ UI Screens & Components
1. **Plans Catalog View (`/saas/plans`)**:
   * Cards displaying active tiers (e.g. Starter, Pharmacy Pro, Enterprise).
   * Shows Price, Billing Interval (Monthly/Yearly), Trial Days, Feature Entitlements, and subscriber count.
2. **Create / Edit Plan Modal**:
   * Code, Name, Price, Currency (`INR`), Trial Days, Limits JSON, Entitlements JSON.
3. **Tenant Subscriptions Table (`/saas/subscriptions`)**:
   * Lists businesses and their current plan.
   * Status badges: `TRIAL`, `ACTIVE`, `PAST_DUE`, `CANCELLED`, `EXPIRED`.
4. **Assign / Upgrade Plan Modal**:
   * Select business and plan, specify status and optional justification.
5. **Extend Trial Modal**:
   * Input: Additional Days (e.g. +14 days) and Reason.
6. **Platform Resource Usage Analytics Card**:
   * Total businesses, catalogued products, invoices generated, active users, and plan subscriber distribution.

#### 📡 Endpoints

* **`GET /api/platform-admin/plans/`**
* **`POST /api/platform-admin/plans/save/`**
  * Body:
    ```json
    {
      "code": "retail_enterprise",
      "name": "Retail Enterprise Plan",
      "price_amount": 4999.00,
      "billing_interval": "MONTHLY",
      "trial_days": 14,
      "limits": { "max_locations": 10, "max_users": 25 },
      "entitlements": { "track_batches": true, "advanced_analytics": true }
    }
    ```
* **`GET /api/platform-admin/subscriptions/?status=TRIAL`**
* **`POST /api/platform-admin/subscriptions/assign/`**
  * Body:
    ```json
    {
      "business_id": "uuid",
      "plan_id": "uuid",
      "status": "ACTIVE",
      "reason": "Enterprise contract executed"
    }
    ```
* **`POST /api/platform-admin/subscriptions/{id}/extend-trial/`**
  * Body:
    ```json
    {
      "additional_days": 15,
      "reason": "Customer onboarding delay requested by sales"
    }
    ```
* **`GET /api/platform-admin/analytics/usage/`**

---

## 5. Status Badges & Visual Design System Reference

To ensure visual consistency, the frontend team should use the following color palette for badges across all tables:

| Entity | Status Key | Badge Label | Color Code / Variant |
| :--- | :--- | :--- | :--- |
| **Business** | `ACTIVE` | Active | `Green` / `success` |
| | `SUSPENDED` | Suspended | `Red` / `danger` |
| | `ARCHIVED` | Archived | `Gray` / `secondary` |
| | `DELETED` | Tombstoned | `Dark Gray` / `dark` |
| **Subscription** | `ACTIVE` | Active | `Green` / `success` |
| | `TRIAL` | Trial Period | `Purple` / `info` |
| | `PAST_DUE` | Past Due | `Orange` / `warning` |
| | `CANCELLED` | Cancelled | `Red` / `danger` |
| **Approval** | `PENDING` | Pending Review | `Orange` / `warning` |
| | `EXECUTED` | Executed | `Green` / `success` |
| | `REJECTED` | Rejected | `Red` / `danger` |
| **Incident** | `SEV1` | SEV1 - Critical Outage | `Bright Red` / `danger` |
| | `SEV2` | SEV2 - Major Degradation | `Orange` / `warning` |
| | `SEV3` | SEV3 - Minor Issue | `Yellow` / `secondary` |
| | `SEV4` | SEV4 - Low Impact | `Blue` / `info` |
| **Alert** | `CRITICAL` | Critical | `Red` / `danger` |
| | `WARNING` | Warning | `Orange` / `warning` |
| | `NOTICE` | Notice | `Blue` / `info` |

---

## 6. Summary Checklist for Frontend Implementation

1. **Authentication:** Ensure Axios/Fetch includes `{ withCredentials: true }` so `muniim_admin_access` cookie is persisted.
2. **Navigation Guard:** Call `/api/platform-admin/auth/me/` on initial app load and store the `permissions` array in global state (Redux/Zustand).
3. **No Business Header:** Confirm frontend HTTP interceptors do **NOT** attach `X-Business-Id` to requests headed to `/api/platform-admin/*`.
4. **Four-Eyes UX:** Automatically disable the "Approve" button when the current admin is the requester of an approval item.
5. **Batch Guard UX:** Alert the admin when attempting to turn off `track_batches` for a store that still has positive inventory batches.
