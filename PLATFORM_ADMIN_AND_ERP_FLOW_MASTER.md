# Muniim Mini-ERP & Platform Control Center — Architecture & Operational Flow Master Guide

**Document Version:** 2.0.0  
**Generated Date:** October 2026  
**Target Environment:** Django 6.0 / Multi-Tenant SaaS / Clean Architecture  

---

## 1. System Architecture & Isolation Model

Muniim ERP operates on a **Single-Database, Row-Level Partitioned Multi-Tenant SaaS Architecture** coupled with a strictly separated **Platform Control Plane**.

```
                           +-----------------------------------------------+
                           |          Web / Mobile / POS Clients           |
                           +-----------------------------------------------+
                                     |                           |
                    Tenant User JWT  |                           | Platform Admin JWT
                 (muniim_access /    |                           | (muniim_admin_access)
                  Authorization)     |                           |
                                     v                           v
                +----------------------------+      +-------------------------------+
                |   Tenant API Gateway       |      | Platform Admin API Gateway    |
                |   (/api/auth/, /api/sales/ |      | (/api/platform-admin/*)       |
                |    /api/inventory/, etc.)  |      |                               |
                +----------------------------+      +-------------------------------+
                               |                                    |
                               v                                    v
                +----------------------------+      +-------------------------------+
                | Tenant Isolation Layer     |      | Platform RBAC & Four-Eyes     |
                | - Business Context Filter  |      | - 7 Admin Persona Checks      |
                | - is_active = True Scope   |      | - Dual-Custody Approval Engine|
                | - Feature Flag Gates       |      | - Safe Business Guard Service |
                +----------------------------+      +-------------------------------+
                               |                                    |
                               +-----------------+  +---------------+
                                                 |  |
                                                 v  v
                               +------------------------------------+
                               |     Database (SQLite / Postgres)   |
                               |  - accounts_*    - tenants_*       |
                               |  - catalog_*     - inventory_*     |
                               |  - purchases_*   - sales_*         |
                               |  - pharmacy_*    - platform_admin_*|
                               +------------------------------------+
```

---

## 2. Platform Admin Control Center — Deep Operational Flows

The Platform Admin module (`platform_admin`) is the sovereign mission control center governing all tenants, global users, security policies, operations, and SaaS monetization.

```
+----------------------------------------------------------------------------------------------------+
|                                    PLATFORM ADMIN CONTROL FLOWS                                    |
|                                                                                                    |
|  1. Auth & MFA Flow         2. RBAC & Personas       3. Four-Eyes Approval    4. Business Lifecycle|
|  +--------------------+     +--------------------+   +--------------------+   +-------------------+|
|  | Credentials Check  |     | 7 Built-in Roles   |   | Initiator requests |   | ACTIVE            |
|  |      |             |     |      |             |   | sensitive action   |   |   |               |
|  | TOTP Verification  |     | Perm Matrix Check  |   |      |             |   | SUSPENDED         |
|  |      |             |     |      |             |   | Independent Admin  |   |   |               |
|  | Issue HttpOnly JWT |     | Allow / 403 Deny   |   | Approves / Rejects |   | ARCHIVED          |
|  | & Session Record   |     +--------------------+   |      |             |   |   |               |
|  +--------------------+                              | Atomic Execution   |   | DELETED           |
|                                                      +--------------------+   | (GST Tombstone)   |
|                                                                               +-------------------+|
|  5. Feature Guard           6. SaaS Billing Engine   7. Immutable Audit Trail 8. Operations Center |
|  +--------------------+     +--------------------+   +--------------------+   +-------------------+|
|  | Check Active Stock |     | Plans & Quotas     |   | Action -> Diff JSON|   | Subsystem Probes  |
|  | Batches before     |     |      |             |   |      |             |   |      |            |
|  | disabling batch    |     | Subscription State |   | Append-Only Log    |   | Incident Response |
|  | tracking (422 Guard|     | (Trial -> Active)  |   | (Tamper-Resistant) |   | & Maintenance Win |
|  +--------------------+     +--------------------+   +--------------------+   +-------------------+|
+----------------------------------------------------------------------------------------------------+
```

---

### 2.1 Flow 1: Platform Authentication, MFA & Lockout Engine

Platform admins use dedicated credentials and an isolated authentication pipeline that never crosses tenant user tables.

```mermaid
sequenceDiagram
    autonumber
    actor Admin as Platform Admin
    participant Gateway as Admin Auth View
    participant Model as PlatformAdmin DB
    participant MFA as MFAService (TOTP)
    participant Session as PlatformAdminSession DB
    participant Audit as AuditService

    Admin->>Gateway: POST /api/platform-admin/auth/login/ (email, password)
    Gateway->>Model: Lookup Admin by Email
    alt Admin Not Found or Inactive
        Gateway->>Audit: Log AUTH_FAILED (outcome=DENIED)
        Gateway-->>Admin: 401 Unauthorized ("Invalid credentials")
    else Admin Locked (locked_until > now)
        Gateway-->>Admin: 403 Forbidden ("Account temporarily locked")
    else Password Invalid
        Model->>Model: Increment failed_login_count
        opt failed_login_count >= 5
            Model->>Model: Set locked_until = now() + 30 mins
        end
        Gateway->>Audit: Log AUTH_FAILED (outcome=FAILED)
        Gateway-->>Admin: 401 Unauthorized ("Invalid credentials")
    else Password Valid
        alt mfa_enabled == True
            Gateway->>Gateway: Issue temporary MFA Token (valid 5 min)
            Gateway-->>Admin: 200 OK {mfa_required: true, mfa_token: "..."}
            Admin->>Gateway: POST /api/platform-admin/auth/mfa/verify/ (mfa_token, totp_code)
            Gateway->>MFA: verify_totp(secret, code)
            alt Code Invalid
                Gateway-->>Admin: 400 Bad Request ("Invalid TOTP code")
            end
        end
        Model->>Model: Reset failed_login_count=0, update last_login_at
        Gateway->>Session: Create PlatformAdminSession (SHA-256 token hash)
        Gateway->>Audit: Log AUTH_LOGIN (outcome=SUCCESS)
        Gateway-->>Admin: Set-Cookie: muniim_admin_access=<JWT>; HttpOnly; SameSite=Lax
```

**Security Safeguards:**
- **Cookie Isolation:** The JWT is set in the `muniim_admin_access` cookie with `HttpOnly`, preventing XSS extraction.
- **Dedicated Signing Key:** Signed using `PLATFORM_JWT_SECRET`, keeping tenant keys separated from platform control keys.
- **Remote Revocation:** Every session token hash is registered in `PlatformAdminSession`. If terminated, the session is invalidated immediately.

---

### 2.2 Flow 2: Granular Role-Based Access Control (RBAC)

The platform enforces 7 predefined administrative personas with immutable capability mappings:

| Persona Role | Intended Responsibility | Core Capabilities |
| :--- | :--- | :--- |
| `PLATFORM_OWNER` | Executive Super Admin | Full unrestricted capability across all 30 platform permissions. |
| `SECURITY_ADMIN` | CISO & Security Team | Admin user lifecycle, RBAC management, security alerts, audit logs, MFA enforcement. |
| `OPERATIONS_ADMIN` | DevOps & Site Reliability | Tenant suspension/activation, subsystem health probes, incident commander, maintenance windows. |
| `SUPPORT_ADMIN` | Tier-2/Tier-3 Customer Support | Read-only tenant/user inspection, alert viewing, operational diagnostic logs. |
| `FINANCE_ADMIN` | Billing & Commercial Ops | SaaS plan creation, subscription assignment, trial extension, commercial usage analytics. |
| `ANALYTICS_ADMIN` | Business Intelligence | Platform KPI dashboards, industry aggregations, read-only metric exports. |
| `READ_ONLY_ADMIN` | Compliance & External Auditors | Global read-only visibility without mutation rights. |

**RBAC Authorization Pipeline:**
1. Request arrives with `muniim_admin_access` cookie.
2. `PlatformAdminJWTAuthentication` verifies signature, checks `is_active=True`, and verifies `is_locked=False`.
3. Permission class `platform_permission_required('perm.key')` evaluates whether `admin.role == 'PLATFORM_OWNER'` or `'perm.key' in ROLE_PERMISSIONS_MAP[admin.role]`.
4. If unauthorized, returns `403 Forbidden` and records a `DENIED` audit log.

---

### 2.3 Flow 3: Four-Eyes Principle (Dual-Custody Approval Engine)

Critical destructive actions (such as permanent tenant deletion, bulk suspension, or exporting sensitive financial/PII data) cannot be executed by a single admin alone.

```mermaid
sequenceDiagram
    autonumber
    actor Admin1 as Initiator Admin
    actor Admin2 as Approver Admin
    participant Engine as Approval & Guard Engine
    participant DB as ApprovalRequest DB
    participant Audit as PlatformAuditLog

    Admin1->>Engine: POST /api/platform-admin/businesses/{id}/delete-request/ (reason)
    Engine->>DB: Create ApprovalRequest (action_type="BUSINESS_PERMANENT_DELETE", requested_by=Admin1, status="PENDING")
    Engine->>Audit: Log APPROVAL_REQUESTED (risk=CRITICAL)
    Engine-->>Admin1: 202 Accepted {approval_id: "...", status: "PENDING"}

    Note over Admin1,Admin2: Time passes / Out-of-band review

    alt Admin1 attempts to approve own request
        Admin1->>Engine: POST /api/platform-admin/approvals/{id}/approve/
        Engine-->>Admin1: 400 Bad Request ("Four-Eyes violation: Approver cannot be requester")
    else Admin2 (Different Admin with approval.decide perm)
        Admin2->>Engine: POST /api/platform-admin/approvals/{id}/approve/ (note)
        Engine->>DB: Set status="APPROVED", approver=Admin2, decided_at=now()
        Engine->>Engine: Execute BusinessGuardService.tombstone_business(business)
        Engine->>DB: Set status="EXECUTED", executed_at=now()
        Engine->>Audit: Log APPROVAL_EXECUTED & BUSINESS_DELETED
        Engine-->>Admin2: 200 OK {status: "EXECUTED"}
    end
```

---

### 2.4 Flow 4: Business Lifecycle, Safe Feature Guarding & Statutory Tombstoning

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Store Onboarding
    ACTIVE --> SUSPENDED: Admin Suspension (Non-payment / Abuse)
    SUSPENDED --> ACTIVE: Admin Reactivation
    ACTIVE --> ARCHIVED: Store Closure / Read-Only
    ARCHIVED --> ACTIVE: Reactivation
    ACTIVE --> DELETED: Four-Eyes Statutory Tombstoning
    SUSPENDED --> DELETED: Four-Eyes Statutory Tombstoning
    ARCHIVED --> DELETED: Four-Eyes Statutory Tombstoning
    DELETED --> [*]: 6-Year Immutable GST Retention
```

#### Feature Flag Guarding (`BusinessGuardService.validate_feature_toggle`)
When a platform admin updates tenant feature flags:
1. If attempting to disable `track_batches` (`True -> False`), the service queries:
   ```python
   Batch.objects.filter(business=biz, is_active=True, current_quantity__gt=0).exists()
   ```
2. If non-zero stock batches exist, the update is **rejected with HTTP 422 Unprocessable Entity**:
   > *"Cannot disable batch tracking while active stock batches with quantity > 0 exist in this store. Clear or adjust inventory batches first."*
3. This prevents orphaned batch stock balances and inventory calculation corruption.

#### Statutory Indian GST Tombstoning (`BusinessGuardService.tombstone_business`)
Under Section 36 of the Indian CGST Act, accounting records and invoices must be retained for at least 72 months (6 years). Therefore, Muniim **never hard-deletes business rows or invoice tables**:
1. Business status updated to `DELETED`, `is_active=False`, `deleted_at=now()`.
2. Personal Identifiable Information (PII) is anonymized:
   - `phone = None`
   - `email = "deleted_{id}@anonymized.muniim.internal"`
3. Invoices, GSTIN, tax ledgers, and stock journals remain intact in read-only format for tax compliance.
4. All child `Location` records are deactivated.

---

### 2.5 Flow 5: SaaS Subscription & Monetization Engine

Governs tenant commercial tiers, feature quotas, and billing status.

```
                      +-------------------+
                      |    Plan Master    |
                      | (STARTER, GROWTH, |
                      |    ENTERPRISE)    |
                      +-------------------+
                                |
                   Assign Plan  |  Upgrade / Downgrade
                                v
                      +-------------------+
                      |   Subscription    |
                      |  - status         |
                      |  - trial_ends_at  |
                      |  - period_end     |
                      +-------------------+
                                |
            +-------------------+-------------------+
            |                   |                   |
            v                   v                   v
      [TRIAL ACTIVE]      [PAST DUE / EXP]     [ACTIVE PAID]
      Full access until   Grace period alert;  Full subscription
      trial_ends_at       blocks new invoices  access active
```

1. **Automatic Trial Onboarding:** When a new business registers, a 14-day trial `Subscription` is bound to the `STARTER` plan.
2. **Quota Enforcement:** Views verify tenant limits (`max_users`, `max_locations`) against `plan.limits`.
3. **Trial Extension:** Platform admins can grant additional evaluation days via `POST /api/platform-admin/subscriptions/{id}/extend-trial/` with audit logging.

---

### 2.6 Flow 6: Immutable Audit Logging & State Diff Engine

Every administrative mutation automatically captures a before/after snapshot:
1. Prior to update, the serializer serializes the current model instance into `before_state`.
2. The mutation is saved atomically in a database transaction.
3. The post-mutation model instance is serialized into `after_state`.
4. `AuditService.log()` writes an append-only row to `PlatformAuditLog` capturing:
   - `actor_email`, `actor_role`, `ip_address`, `user_agent`
   - `category` (`AUTH`, `ADMIN`, `DATA`, `CONFIG`, `SECURITY`, `BILLING`)
   - `action`, `outcome`, `risk_level`
   - `before_state` vs `after_state` JSON diffs
5. Queryable with sub-millisecond composite indexes via `GET /api/platform-admin/audit/logs/`.

---

### 2.7 Flow 7: Operations, Health Probes & Incident Management

1. **Subsystem Health Probes (`GET /operations/health/`):**
   - **Database Probe:** Executes `SELECT 1` and measures latency in milliseconds.
   - **Disk Storage Probe:** Inspects storage write access and capacity.
   - **Cache / Celery Probe:** Checks queue liveness.
   - Computes global health score: `HEALTHY`, `DEGRADED`, or `UNHEALTHY`.
2. **Incident Commander (`/operations/incidents/`):**
   - Declares `SEV1` (Critical Outage) through `SEV4` (Low Impact) incidents.
   - Posts real-time chronological updates with affected subsystem tagging.
3. **Maintenance Windows (`/operations/maintenance/`):**
   - Schedules planned downtime with targeted scope (`FULL_PLATFORM`, `PHARMACY`, `BUSINESS`).
   - Broadcasts public banner message to tenant store cashiers.

---

### 2.8 Flow 8: Real-Time Alert Center & Deduplication Engine

1. System anomalies (e.g. repeated login failures, storage pressure, subscription expirations) trigger alert creation.
2. Alerts specify a `dedupe_key` (e.g., `rate_limit_exceeded_ip_192_168_1_1`).
3. If an open alert exists with the same `dedupe_key`:
   - `occurrence_count` is incremented.
   - `last_seen_at` is refreshed to `now()`.
   - Prevents notification storms.
4. Admins can transition alerts: `OPEN -> ACKNOWLEDGED -> RESOLVED / SUPPRESSED`.

---

### 2.9 Flow 9: Asynchronous Data Export Center

1. Admin initiates export (`BUSINESSES`, `USERS`, `AUDIT_LOGS`, `INVOICES`, `PRODUCTS`) via `POST /exports/request/`.
2. If marked `is_sensitive=True`, system auto-creates an `ApprovalRequest` requiring dual-custody authorization.
3. Once approved, background worker generates CSV/JSON/XLSX file.
4. Generates a cryptographically signed one-time download link with automatic 24-hour expiration.

---

## 3. Core Tenant ERP Operational Flows

```
+----------------------------------------------------------------------------------------------------+
|                                      TENANT ERP WORKFLOWS                                          |
|                                                                                                    |
|  1. Procurement (Inward)    2. Inventory & Stock Ledger   3. POS Sales & Tax Billing  4. Pharmacy  |
|  +--------------------+     +--------------------+        +---------------------+     +-----------+|
|  | Supplier PO / Bill |     | Batch Lot Created  |        | Cashier adds items  |     | Doctor Rx ||
|  |      |             |     |      |             |        |      |              |     | Validation||
|  | Auto-Stock Inward  |---> | StockBalance Added |------> | FEFO Batch depleted |---->| (H/H1/X   ||
|  | & Batches Generated|     |      |             |        |      |              |     | Registers)||
|  +--------------------+     | StockMovement Log  |        | GST Tax Calculated  |     +-----------+|
|                             +--------------------+        | & PDF Receipt Issued|                  |
|                                                           +---------------------+                  |
+----------------------------------------------------------------------------------------------------+
```

### 3.1 Flow 1: Procurement & Inward Auto-Stocking

```mermaid
sequenceDiagram
    autonumber
    actor Staff as Store Staff / Manager
    participant View as Purchase API
    participant PurDB as Purchase DB
    participant BatchDB as Batch DB
    participant StockDB as StockBalance DB
    participant MoveDB as StockMovement DB

    Staff->>View: POST /api/purchases/ (supplier, items, batch_details)
    View->>PurDB: Create Purchase record (status="RECEIVED")
    loop For each PurchaseItem
        View->>PurDB: Create PurchaseItem
        opt Product tracking_type == "BATCH_EXPIRY"
            View->>BatchDB: Create / Update Batch (batch_number, expiry_date, current_quantity += qty)
        end
        View->>StockDB: Get or Create StockBalance (location, product)
        StockDB->>StockDB: quantity += qty
        View->>MoveDB: Log StockMovement (PURCHASE_IN, qty, source_id=purchase.id)
    end
    View-->>Staff: 201 Created {purchase_number: "PUR-000001", total_amount: 14500.00}
```

---

### 3.2 Flow 2: POS Sales, Real-Time Stock Depletion & GST Calculation

```mermaid
sequenceDiagram
    autonumber
    actor Cashier as Store Cashier
    participant POS as Invoice API
    participant InvDB as Invoice DB
    participant BatchDB as Batch DB
    participant StockDB as StockBalance DB
    participant MoveDB as StockMovement DB
    participant PDF as PDF Generation Service

    Cashier->>POS: POST /api/invoices/ (customer, items, payment_status="PAID")
    POS->>POS: Calculate Line Subtotals, Tax (CGST+SGST or IGST), Discounts
    POS->>InvDB: Create Invoice (invoice_number="INV-2026-000042")
    loop For each InvoiceItem
        POS->>InvDB: Create InvoiceItem
        opt Batch-tracked product
            POS->>BatchDB: Decrement Batch current_quantity -= qty
        end
        POS->>StockDB: Decrement StockBalance quantity -= qty
        POS->>MoveDB: Log StockMovement (SALE_OUT, qty, source_id=invoice.id)
    end
    opt Cashier requests PDF bill
        POS->>PDF: Render HTML/CSS with InvoiceSettings logo and QR
        PDF-->>Cashier: Return PDF Stream
    end
    POS-->>Cashier: 201 Created {invoice_number: "INV-2026-000042", total_amount: 1250.00}
```

---

### 3.3 Flow 3: Pharmacy Compliance & Scheduled Drug Register

When selling medicines in a business where `is_pharmacy == True`:
1. **Schedule Verification:**
   - For items with `schedule_type in ['SCHEDULE_H', 'SCHEDULE_H1', 'SCHEDULE_X', 'NARCOTIC']`, system verifies that `prescription_id` or patient/doctor details are provided.
2. **Prescription Binding:**
   - Creates a `Prescription` and child `PrescriptionItem` records linked to the generated `Invoice`.
3. **Statutory Register Output:**
   - Pharmacy audit queries can immediately extract patient name, doctor registration number, drug batch number, and dispensed quantity for Drug Inspector inspections.
