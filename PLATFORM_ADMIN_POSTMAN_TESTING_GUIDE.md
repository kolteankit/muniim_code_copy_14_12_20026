# Muniim ERP – Platform Admin (Super Admin) Postman Testing Guide & Architectural Analysis

**Document Version:** 2.0.0  
**Target Subsystem:** `platform_admin` (Platform Control Plane)  
**Total API Count:** 54 Endpoints  
**Authentication Standard:** HttpOnly Cookie `muniim_admin_access` & `Authorization: Bearer <admin_token>`  
**Base URL:** `http://127.0.0.1:8000/api/platform-admin/`  

---

# PART 1: ARCHITECTURAL & SECURITY ANALYSIS OF `platform_admin`

The `platform_admin` application represents the **isolated Platform Control Plane** of Muniim ERP. It is completely segregated from the multi-tenant ERP data plane (`accounts`, `tenants`, `catalog`, `inventory`, `sales`, `purchases`, `pharmacy`).

```
┌──────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                   PLATFORM CONTROL PLANE (Super Admin)                           │
│  Base URL: /api/platform-admin/                                                                  │
│  Auth: PlatformAdminJWTAuthentication (Cookie: muniim_admin_access / Header: Bearer <admin_tok>) │
├──────────────────────────┬──────────────────────────┬──────────────────────────┬─────────────────┤
│ 1. Auth & Sessions (6)   │ 2. Command Center (3)    │ 3. Businesses (7)        │ 4. Users (5)    │
│ 5. RBAC & Roles (6)      │ 6. Audit & Retention (3) │ 7. Four-Eyes Approvals(4)│ 8. Health (6)   │
│ 9. Alert Center (4)      │ 10. Data Exports (4)     │ 11. SaaS Subscriptions(6)│                 │
└──────────────────────────┴──────────────────────────┴──────────────────────────┴─────────────────┘
                                           │ Governs & Monitors
                                           ▼
┌──────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                   TENANT DATA PLANE (Tenant ERP)                                 │
│  Base URL: /api/                                                                                 │
│  Auth: Tenant JWT (Cookie: muniim_access) + Header: X-Business-Id: <UUID>                        │
└──────────────────────────────────────────────────────────────────────────────────────────────────┘
```

### Key Security & Architectural Guarantees:
1. **Token Confusion Protection**: Platform admin JWT payloads are signed with explicit `token_type: "platform_admin_access"`. Regular store user JWTs cannot authenticate against platform admin APIs.
2. **Four-Eyes Principle (Dual Control)**: Destructive actions (e.g. permanent business deletion) create an `ApprovalRequest` in `PENDING` state. A second distinct admin operator must approve the request (`requested_by != approver`).
3. **Feature Flag Safety Guard**: Attempting to disable `track_batches` or `track_expiry` is blocked with `422 Unprocessable Entity` if active non-zero batch lots exist in the business.
4. **Brute Force Defense**: 5 consecutive failed login attempts automatically lock the admin account for 30 minutes.
5. **Tamper-Evident Audit Logging**: Every mutation captures actor email, role, target entity UUID, and full `before_state` vs `after_state` JSON diffs.

---

# PART 2: POSTMAN ENVIRONMENT & VARIABLE SETUP

### Postman Environment Variables Table

| Variable Name | Initial Value | Description |
| :--- | :--- | :--- |
| `base_url` | `http://127.0.0.1:8000/api/platform-admin` | Platform Admin Base URL |
| `admin_token` | `""` | Extracted JWT Access Token for Super Admin |
| `sec_admin_token` | `""` | Extracted JWT Token for Second Admin (Four-Eyes testing) |
| `mfa_token` | `""` | MFA Challenge Token (if MFA enabled) |
| `session_id` | `""` | Active Platform Admin Session UUID |
| `business_id` | `""` | Target Tenant Business UUID |
| `user_id` | `""` | Target Global User UUID |
| `operator_id` | `""` | Created Platform Admin Operator UUID |
| `approval_id` | `""` | Created Four-Eyes Approval Request UUID |
| `incident_id` | `""` | Platform Incident UUID |
| `maintenance_id` | `""` | Scheduled Maintenance Window UUID |
| `alert_id` | `""` | Platform Alert UUID |
| `export_id` | `""` | Asynchronous Data Export Job UUID |
| `plan_id` | `""` | SaaS Plan UUID |
| `subscription_id` | `""` | Target Business Subscription UUID |

---

# PART 3: COMPLETE 54-API POSTMAN TESTING SPECIFICATION

---

## SECTION 1: AUTHENTICATION & SESSION SECURITY (6 APIs)

### 1.1 Admin Login
* **Method & URL**: `POST {{base_url}}/auth/login/`
* **Headers**: `Content-Type: application/json`
* **Request Body**:
```json
{
  "email": "owner@muniim.internal",
  "password": "AdminSecurePassword123!"
}
```
* **Expected Status**: `200 OK`
* **Post-Response Test Script**:
```javascript
pm.test("Status code is 200", () => pm.response.to.have.status(200));
const res = pm.response.json();
if (res.token) {
    pm.environment.set("admin_token", res.token);
}
pm.test("Admin profile returned", () => {
    pm.expect(res.admin.email).to.eql("owner@muniim.internal");
    pm.expect(res.admin.role).to.eql("PLATFORM_OWNER");
});
```

---

### 1.2 MFA Verification
* **Method & URL**: `POST {{base_url}}/auth/mfa/verify/`
* **Headers**: `Content-Type: application/json`
* **Request Body**:
```json
{
  "mfa_token": "{{mfa_token}}",
  "totp_code": "123456"
}
```
* **Expected Status**: `200 OK`
* **Post-Response Test Script**:
```javascript
pm.test("MFA verified", () => {
    pm.response.to.have.status(200);
    const res = pm.response.json();
    if (res.token) pm.environment.set("admin_token", res.token);
});
```

---

### 1.3 Get Current Admin Profile (`/auth/me/`)
* **Method & URL**: `GET {{base_url}}/auth/me/`
* **Headers**: 
  * `Authorization: Bearer {{admin_token}}`
  * `Content-Type: application/json`
* **Expected Status**: `200 OK`
* **Expected Response Schema**:
```json
{
  "success": true,
  "admin": {
    "id": "uuid-here",
    "email": "owner@muniim.internal",
    "full_name": "Platform Owner",
    "role": "PLATFORM_OWNER",
    "permissions": ["dashboard.read", "business.read", "business.suspend", "rbac.manage"],
    "mfa_enabled": false
  }
}
```
* **Post-Response Test Script**:
```javascript
pm.test("Profile matches logged in admin", () => {
    pm.response.to.have.status(200);
    pm.expect(pm.response.json().admin.role).to.eql("PLATFORM_OWNER");
});
```

---

### 1.4 List Active Admin Sessions
* **Method & URL**: `GET {{base_url}}/auth/sessions/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Post-Response Test Script**:
```javascript
pm.test("Active sessions returned", () => {
    pm.response.to.have.status(200);
    const sessions = pm.response.json().data;
    pm.expect(sessions.length).to.be.above(0);
    pm.environment.set("session_id", sessions[0].id);
});
```

---

### 1.5 Terminate Admin Session
* **Method & URL**: `POST {{base_url}}/auth/sessions/{{session_id}}/terminate/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Expected Response**:
```json
{
  "success": true,
  "message": "Session terminated successfully."
}
```

---

### 1.6 Admin Logout
* **Method & URL**: `POST {{base_url}}/auth/logout/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Expected Response**:
```json
{
  "success": true,
  "message": "Platform admin session terminated successfully."
}
```

---

## SECTION 2: COMMAND CENTER & DASHBOARD OVERVIEW (3 APIs)

### 2.1 Platform Overview KPI Statistics
* **Method & URL**: `GET {{base_url}}/overview/stats/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Expected Response**:
```json
{
  "success": true,
  "data": {
    "businesses": { "total": 128, "active": 115, "suspended": 8, "archived": 5 },
    "users": { "total": 450, "active": 442 },
    "operations": { "open_critical_alerts": 0, "pending_approvals": 2, "active_incidents": 0 }
  }
}
```

---

### 2.2 Industry Distribution Breakdown
* **Method & URL**: `GET {{base_url}}/overview/industry-stats/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Expected Response**:
```json
{
  "success": true,
  "data": [
    { "industry_code": "PHARMACY", "industry_name": "Pharmacy / Chemist", "business_count": 45, "percentage": 35.15 },
    { "industry_code": "GENERAL_RETAIL", "industry_name": "General Retail", "business_count": 50, "percentage": 39.06 }
  ]
}
```

---

### 2.3 Live Global Activity Feed
* **Method & URL**: `GET {{base_url}}/overview/activity-feed/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Expected Response**:
```json
{
  "success": true,
  "data": [
    {
      "id": "uuid-here",
      "action": "business.suspend",
      "actor_email": "owner@muniim.internal",
      "target_type": "Business",
      "target_id": "biz-uuid",
      "occurred_at": "2026-10-03T10:30:00Z"
    }
  ]
}
```

---

## SECTION 3: BUSINESS & TENANT MANAGEMENT (7 APIs)

### 3.1 List All Businesses
* **Method & URL**: `GET {{base_url}}/businesses/?status=ACTIVE&page=1&page_size=10`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Post-Response Test Script**:
```javascript
pm.test("Businesses returned", () => {
    pm.response.to.have.status(200);
    const list = pm.response.json().data;
    pm.expect(list.length).to.be.above(0);
    pm.environment.set("business_id", list[0].id);
});
```

---

### 3.2 Business Detail Inspection
* **Method & URL**: `GET {{base_url}}/businesses/{{business_id}}/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Expected Response Schema**: Returns full profile, locations, subscription info, feature flags, member count, and GMV.

---

### 3.3 Suspend Business
* **Method & URL**: `POST {{base_url}}/businesses/{{business_id}}/suspend/`
* **Headers**: `Authorization: Bearer {{admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "reason": "Payment past due for 3 consecutive billing cycles."
}
```
* **Expected Status**: `200 OK`
* **Post-Response Test Script**:
```javascript
pm.test("Business suspended", () => {
    pm.response.to.have.status(200);
    pm.expect(pm.response.json().status).to.eql("SUSPENDED");
});
```

---

### 3.4 Reactivate Business
* **Method & URL**: `POST {{base_url}}/businesses/{{business_id}}/activate/`
* **Headers**: `Authorization: Bearer {{admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "reason": "Outstanding invoice payment cleared by merchant."
}
```
* **Expected Status**: `200 OK`
* **Post-Response Test Script**:
```javascript
pm.test("Business reactivated", () => {
    pm.response.to.have.status(200);
    pm.expect(pm.response.json().status).to.eql("ACTIVE");
});
```

---

### 3.5 Archive Business
* **Method & URL**: `POST {{base_url}}/businesses/{{business_id}}/archive/`
* **Headers**: `Authorization: Bearer {{admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "reason": "Merchant requested temporary commercial freeze."
}
```
* **Expected Status**: `200 OK`

---

### 3.6 Override Feature Flags
* **Method & URL**: `PATCH {{base_url}}/businesses/{{business_id}}/features/`
* **Headers**: `Authorization: Bearer {{admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "features": {
    "track_batches": true,
    "track_expiry": true,
    "has_prescriptions": true
  },
  "reason": "Enabled clinical pharmacy modules per client upgrade."
}
```
* **Expected Status**: `200 OK` (or `422` if disabling active batch tracking).

---

### 3.7 Request Permanent Business Deletion (Four-Eyes Queue)
* **Method & URL**: `POST {{base_url}}/businesses/{{business_id}}/delete-request/`
* **Headers**: `Authorization: Bearer {{admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "reason": "Formal contract termination requested by tenant legal entity.",
  "typed_confirmation": "Apollo Pharmacy Store"
}
```
* **Expected Status**: `202 Accepted`
* **Post-Response Test Script**:
```javascript
pm.test("Four-eyes request created", () => {
    pm.response.to.have.status(202);
    const res = pm.response.json();
    pm.expect(res.approval_request_id).to.not.be.null;
    pm.environment.set("approval_id", res.approval_request_id);
});
```

---

## SECTION 4: GLOBAL USER DIRECTORY (5 APIs)

### 4.1 List All Global Users
* **Method & URL**: `GET {{base_url}}/users/?page=1&page_size=10`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Post-Response Test Script**:
```javascript
pm.test("Users list retrieved", () => {
    pm.response.to.have.status(200);
    const users = pm.response.json().data;
    pm.expect(users.length).to.be.above(0);
    pm.environment.set("user_id", users[0].id);
});
```

---

### 4.2 User Detail Inspection
* **Method & URL**: `GET {{base_url}}/users/{{user_id}}/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`

---

### 4.3 Get User Store Affiliations
* **Method & URL**: `GET {{base_url}}/users/{{user_id}}/memberships/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Expected Response Schema**: Array of businesses where user is `OWNER`, `MANAGER`, or `STAFF`.

---

### 4.4 Deactivate Global User Account
* **Method & URL**: `POST {{base_url}}/users/{{user_id}}/deactivate/`
* **Headers**: `Authorization: Bearer {{admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "reason": "Compromised credentials reported by operator."
}
```
* **Expected Status**: `200 OK`

---

### 4.5 Reactivate Global User Account
* **Method & URL**: `POST {{base_url}}/users/{{user_id}}/activate/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`

---

## SECTION 5: PLATFORM RBAC & OPERATOR GOVERNANCE (6 APIs)

### 5.1 List Platform Admins
* **Method & URL**: `GET {{base_url}}/rbac/admins/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`

---

### 5.2 Invite New Platform Admin Operator
* **Method & URL**: `POST {{base_url}}/rbac/admins/invite/`
* **Headers**: `Authorization: Bearer {{admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "email": "ops.lead@muniim.internal",
  "full_name": "Operations Lead",
  "role": "OPERATIONS_ADMIN",
  "temporary_password": "TempSecurePassword2026!"
}
```
* **Expected Status**: `201 Created`
* **Post-Response Test Script**:
```javascript
pm.test("Admin invited", () => {
    pm.response.to.have.status(201);
    pm.environment.set("operator_id", pm.response.json().admin.id);
});
```

---

### 5.3 List Predefined Platform Roles
* **Method & URL**: `GET {{base_url}}/rbac/roles/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Expected Roles**: `PLATFORM_OWNER`, `SECURITY_ADMIN`, `OPERATIONS_ADMIN`, `SUPPORT_ADMIN`, `FINANCE_ADMIN`, `ANALYTICS_ADMIN`, `READ_ONLY_ADMIN`.

---

### 5.4 Permission Catalog & Matrix
* **Method & URL**: `GET {{base_url}}/rbac/permissions/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Expected Response**: Full catalog of 30 permissions and role capability matrix.

---

### 5.5 Assign Role to Platform Admin
* **Method & URL**: `POST {{base_url}}/rbac/admins/{{operator_id}}/assign-role/`
* **Headers**: `Authorization: Bearer {{admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "role": "SECURITY_ADMIN",
  "reason": "Promoted to Security Operations Lead."
}
```
* **Expected Status**: `200 OK`

---

### 5.6 Revoke / Demote Admin Role
* **Method & URL**: `POST {{base_url}}/rbac/admins/{{operator_id}}/revoke-role/`
* **Headers**: `Authorization: Bearer {{admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "reason": "Operator transferred to read-only auditor role."
}
```
* **Expected Status**: `200 OK`

---

## SECTION 6: IMMUTABLE AUDIT LOGS & RETENTION (3 APIs)

### 6.1 Query Compliance Audit Logs
* **Method & URL**: `GET {{base_url}}/audit/logs/?category=ADMIN&page=1`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Post-Response Test Script**:
```javascript
pm.test("Audit logs retrieved", () => {
    pm.response.to.have.status(200);
    const logs = pm.response.json().data;
    if (logs.length > 0) pm.environment.set("log_id", logs[0].id);
});
```

---

### 6.2 Audit State Diff Inspector
* **Method & URL**: `GET {{base_url}}/audit/logs/{{log_id}}/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Expected Response**: Full JSON diff of `before_state` vs `after_state`.

---

### 6.3 Retention Policies & Statutory Schedule
* **Method & URL**: `GET {{base_url}}/audit/retention-policies/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`

---

## SECTION 7: FOUR-EYES APPROVALS / DUAL CUSTODY (4 APIs)

### 7.1 List Pending Approvals
* **Method & URL**: `GET {{base_url}}/approvals/?status=PENDING`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`

---

### 7.2 Approval Detail Inspection
* **Method & URL**: `GET {{base_url}}/approvals/{{approval_id}}/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`

---

### 7.3 Approve Request (Dual Control Test)
* **Method & URL**: `POST {{base_url}}/approvals/{{approval_id}}/approve/`
* **Headers**: 
  * `Authorization: Bearer {{sec_admin_token}}`  *(Must be a DIFFERENT admin!)*
  * `Content-Type: application/json`
* **Request Body**:
```json
{
  "decision_note": "Verified tax clearance certificate; authorized for execution."
}
```
* **Expected Status**: `200 OK`
* **Negative Test (Self-Approval)**: If called with `{{admin_token}}` (the requester), backend returns `403 Forbidden` with `"Four-Eyes Violation"`.

---

### 7.4 Reject Request
* **Method & URL**: `POST {{base_url}}/approvals/{{approval_id}}/reject/`
* **Headers**: `Authorization: Bearer {{sec_admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "decision_note": "Rejected. Tenant has pending dispute under legal review."
}
```
* **Expected Status**: `200 OK`

---

## SECTION 8: OPERATIONS & SYSTEM HEALTH (6 APIs)

### 8.1 Subsystem Health Probes
* **Method & URL**: `GET {{base_url}}/operations/health/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Expected Response**:
```json
{
  "success": true,
  "data": {
    "status": "HEALTHY",
    "subsystems": {
      "database": { "status": "HEALTHY", "latency_ms": 1.2 },
      "cache": { "status": "HEALTHY" },
      "storage": { "status": "HEALTHY", "writable": true }
    }
  }
}
```

---

### 8.2 List Incidents
* **Method & URL**: `GET {{base_url}}/operations/incidents/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`

---

### 8.3 Create Platform Incident
* **Method & URL**: `POST {{base_url}}/operations/incidents/create/`
* **Headers**: `Authorization: Bearer {{admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "title": "Payment Webhook Latency Elevated",
  "description": "Third-party payment gateway latency is elevated (>3000ms).",
  "severity": "SEV2",
  "affected_services": ["pos_checkout", "payment_gateway"]
}
```
* **Expected Status**: `201 Created`
* **Post-Response Test Script**:
```javascript
pm.test("Incident created", () => {
    pm.response.to.have.status(201);
    pm.environment.set("incident_id", pm.response.json().incident.id);
});
```

---

### 8.4 Post Incident Update
* **Method & URL**: `POST {{base_url}}/operations/incidents/{{incident_id}}/update/`
* **Headers**: `Authorization: Bearer {{admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "status": "RESOLVED",
  "message": "Switched to backup payment gateway route. Latency normal."
}
```
* **Expected Status**: `200 OK`

---

### 8.5 List Maintenance Windows
* **Method & URL**: `GET {{base_url}}/operations/maintenance/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`

---

### 8.6 Schedule Maintenance Window
* **Method & URL**: `POST {{base_url}}/operations/maintenance/schedule/`
* **Headers**: `Authorization: Bearer {{admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "title": "Quarterly Database Index Optimization",
  "scope": "FULL_PLATFORM",
  "starts_at": "2026-11-01T02:00:00Z",
  "ends_at": "2026-11-01T04:00:00Z",
  "user_message": "Scheduled platform maintenance. Services will experience brief downtime."
}
```
* **Expected Status**: `201 Created`

---

## SECTION 9: ALERT CENTER (4 APIs)

### 9.1 List Active Alerts
* **Method & URL**: `GET {{base_url}}/alerts/?status=OPEN`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Post-Response Test Script**:
```javascript
pm.test("Alerts retrieved", () => {
    pm.response.to.have.status(200);
    const alerts = pm.response.json().data;
    if (alerts.length > 0) pm.environment.set("alert_id", alerts[0].id);
});
```

---

### 9.2 Acknowledge Alert
* **Method & URL**: `POST {{base_url}}/alerts/{{alert_id}}/acknowledge/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`

---

### 9.3 Resolve Alert
* **Method & URL**: `POST {{base_url}}/alerts/{{alert_id}}/resolve/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`

---

### 9.4 Suppress Recurring Alert
* **Method & URL**: `POST {{base_url}}/alerts/{{alert_id}}/suppress/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`

---

## SECTION 10: DATA EXPORT CENTER (4 APIs)

### 10.1 Request Bulk Data Export
* **Method & URL**: `POST {{base_url}}/exports/request/`
* **Headers**: `Authorization: Bearer {{admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "export_type": "BUSINESSES",
  "purpose": "Quarterly commercial growth audit.",
  "format": "CSV"
}
```
* **Expected Status**: `201 Created`
* **Post-Response Test Script**:
```javascript
pm.test("Export requested", () => {
    pm.response.to.have.status(201);
    pm.environment.set("export_id", pm.response.json().data.id);
});
```

---

### 10.2 List Export Requests
* **Method & URL**: `GET {{base_url}}/exports/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`

---

### 10.3 Check Export Progress
* **Method & URL**: `GET {{base_url}}/exports/{{export_id}}/status/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Expected Status Field**: `READY` or `GENERATING`.

---

### 10.4 Secure Download Export Archive
* **Method & URL**: `GET {{base_url}}/exports/{{export_id}}/download/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Response Type**: Binary File Stream (`Content-Type: text/csv` or `application/zip`).

---

## SECTION 11: SAAS PLANS & SUBSCRIPTIONS (6 APIs)

### 11.1 List SaaS Plans
* **Method & URL**: `GET {{base_url}}/plans/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`

---

### 11.2 Create or Update SaaS Plan
* **Method & URL**: `POST {{base_url}}/plans/save/`
* **Headers**: `Authorization: Bearer {{admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "code": "GROWTH_2026",
  "name": "Growth Pro Tier",
  "billing_interval": "MONTHLY",
  "price_amount": 1999.00,
  "currency": "INR",
  "trial_days": 14,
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
* **Expected Status**: `201 Created` (or `200 OK` if updating).
* **Post-Response Test Script**:
```javascript
pm.test("Plan saved", () => {
    pm.expect([200, 201]).to.include(pm.response.code);
    pm.environment.set("plan_id", pm.response.json().data.id);
});
```

---

### 11.3 List Subscriptions
* **Method & URL**: `GET {{base_url}}/subscriptions/?status=ACTIVE`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Post-Response Test Script**:
```javascript
pm.test("Subscriptions listed", () => {
    pm.response.to.have.status(200);
    const subs = pm.response.json().data;
    if (subs.length > 0) pm.environment.set("subscription_id", subs[0].id);
});
```

---

### 11.4 Assign Subscription Plan to Business
* **Method & URL**: `POST {{base_url}}/subscriptions/assign/`
* **Headers**: `Authorization: Bearer {{admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "business_id": "{{business_id}}",
  "plan_id": "{{plan_id}}",
  "status": "ACTIVE",
  "duration_months": 12
}
```
* **Expected Status**: `200 OK`

---

### 11.5 Extend Trial Period
* **Method & URL**: `POST {{base_url}}/subscriptions/{{subscription_id}}/extend-trial/`
* **Headers**: `Authorization: Bearer {{admin_token}}`, `Content-Type: application/json`
* **Request Body**:
```json
{
  "additional_days": 14,
  "reason": "Client requested extension for multi-branch onboarding."
}
```
* **Expected Status**: `200 OK`

---

### 11.6 Platform Usage & Commercial Analytics
* **Method & URL**: `GET {{base_url}}/analytics/usage/`
* **Headers**: `Authorization: Bearer {{admin_token}}`
* **Expected Status**: `200 OK`
* **Expected Response Schema**: Monthly Active Businesses (MAB), MRR revenue, invoice volume, and conversion metrics.

---

# PART 4: COMPLETE END-TO-END AUTOMATION RUNNER FLOW

Run the collection in Postman Collection Runner in the exact sequence below:

```
[ STEP 1: AUTHENTICATION ]
 1. POST /auth/login/ (Primary Owner) ──► Extract {{admin_token}}
 2. POST /auth/login/ (Security Admin) ──► Extract {{sec_admin_token}}
 3. GET  /auth/me/
 4. GET  /auth/sessions/ ──► Extract {{session_id}}
 5. POST /auth/sessions/{{session_id}}/terminate/

[ STEP 2: COMMAND CENTER ]
 6. GET  /overview/stats/
 7. GET  /overview/industry-stats/
 8. GET  /overview/activity-feed/

[ STEP 3: BUSINESS TENANT GOVERNANCE ]
 9. GET  /businesses/ ──► Extract {{business_id}}
 10. GET  /businesses/{{business_id}}/
 11. POST /businesses/{{business_id}}/suspend/
 12. POST /businesses/{{business_id}}/activate/
 13. POST /businesses/{{business_id}}/archive/
 14. PATCH /businesses/{{business_id}}/features/
 15. POST /businesses/{{business_id}}/delete-request/ ──► Extract {{approval_id}}

[ STEP 4: GLOBAL USER MANAGEMENT ]
 16. GET  /users/ ──► Extract {{user_id}}
 17. GET  /users/{{user_id}}/
 18. GET  /users/{{user_id}}/memberships/
 19. POST /users/{{user_id}}/deactivate/
 20. POST /users/{{user_id}}/activate/

[ STEP 5: PLATFORM RBAC ]
 21. GET  /rbac/admins/
 22. POST /rbac/admins/invite/ ──► Extract {{operator_id}}
 23. GET  /rbac/roles/
 24. GET  /rbac/permissions/
 25. POST /rbac/admins/{{operator_id}}/assign-role/
 26. POST /rbac/admins/{{operator_id}}/revoke-role/

[ STEP 6: AUDIT TRAIL ]
 27. GET  /audit/logs/ ──► Extract {{log_id}}
 28. GET  /audit/logs/{{log_id}}/
 29. GET  /audit/retention-policies/

[ STEP 7: DUAL-CONTROL FOUR-EYES APPROVAL ]
 30. GET  /approvals/
 31. GET  /approvals/{{approval_id}}/
 32. POST /approvals/{{approval_id}}/approve/ (Using {{admin_token}} ──► Asserts 403 Blocked)
 33. POST /approvals/{{approval_id}}/approve/ (Using {{sec_admin_token}} ──► Asserts 200 Executed)

[ STEP 8: HEALTH & INCIDENTS ]
 34. GET  /operations/health/
 35. GET  /operations/incidents/
 36. POST /operations/incidents/create/ ──► Extract {{incident_id}}
 37. POST /operations/incidents/{{incident_id}}/update/
 38. GET  /operations/maintenance/
 39. POST /operations/maintenance/schedule/

[ STEP 9: ALERTS ]
 40. GET  /alerts/ ──► Extract {{alert_id}}
 41. POST /alerts/{{alert_id}}/acknowledge/
 42. POST /alerts/{{alert_id}}/resolve/
 43. POST /alerts/{{alert_id}}/suppress/

[ STEP 10: DATA EXPORTS ]
 44. POST /exports/request/ ──► Extract {{export_id}}
 45. GET  /exports/
 46. GET  /exports/{{export_id}}/status/
 47. GET  /exports/{{export_id}}/download/

[ STEP 11: SAAS PLANS & BILLING ]
 48. GET  /plans/
 49. POST /plans/save/ ──► Extract {{plan_id}}
 50. GET  /subscriptions/ ──► Extract {{subscription_id}}
 51. POST /subscriptions/assign/
 52. POST /subscriptions/{{subscription_id}}/extend-trial/
 53. GET  /analytics/usage/

[ STEP 12: LOGOUT ]
 54. POST /auth/logout/ ──► Asserts cookie cleared & session terminated
```
