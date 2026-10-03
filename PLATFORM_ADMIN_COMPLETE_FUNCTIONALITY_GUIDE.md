# MUNIIM Platform Control Center (Super Admin)
## Complete Functional Architecture, Operational Flows & RBAC Specification

> **Document Classification:** Master Backend Functional & Workflow Specification  
> **Platform Version:** 1.0.0  
> **Base Routing Path:** `/api/platform-admin/`  
> **Target Audience:** Product Managers, System Architects, Backend Engineers, QA Engineers, Leadership  
> **Repository Location:** `muniim-backened/platform_admin/`

---

## Table of Contents

1. [Executive Summary & Architectural Philosophy](#1-executive-summary--architectural-philosophy)
2. [End-to-End Operational Lifecycle Flows](#2-end-to-end-operational-lifecycle-flows)
   * [Flow 1: Admin Onboarding, MFA & Session Security Lifecycle](#flow-1-admin-onboarding-mfa--session-security-lifecycle)
   * [Flow 2: Daily Platform Monitoring & Executive Command Center](#flow-2-daily-platform-monitoring--executive-command-center)
   * [Flow 3: Tenant Store Lifecycle & Governance Flow](#flow-3-tenant-store-lifecycle--governance-flow)
   * [Flow 4: Store Module Configuration & Inventory Guard Flow](#flow-4-store-module-configuration--inventory-guard-flow)
   * [Flow 5: Global User Identity & Cross-Tenant Directory Flow](#flow-5-global-user-identity--cross-tenant-directory-flow)
   * [Flow 6: Four-Eyes Dual Control & Critical Approvals Flow](#flow-6-four-eyes-dual-control--critical-approvals-flow)
   * [Flow 7: System Health, Incident War Room & Maintenance Flow](#flow-7-system-health-incident-war-room--maintenance-flow)
   * [Flow 8: Alert Center & Intelligent Deduplication Engine](#flow-8-alert-center--intelligent-deduplication-engine)
   * [Flow 9: SaaS Plans, Subscriptions & Monetization Engine](#flow-9-saas-plans-subscriptions--monetization-engine)
   * [Flow 10: Data Export Center & Ephemeral Download Flow](#flow-10-data-export-center--ephemeral-download-flow)
   * [Flow 11: Immutable Audit Trail & Forensic Investigation Flow](#flow-11-immutable-audit-trail--forensic-investigation-flow)
3. [Deep-Dive RBAC Role Profiles (Powers, Boundaries & Scenarios)](#3-deep-dive-rbac-role-profiles)
   * [Role 1: Platform Owner (God Mode)](#role-1-platform-owner-platform_owner)
   * [Role 2: Security Admin (Internal Police & Access Controller)](#role-2-security-admin-security_admin)
   * [Role 3: Operations Admin (Site Reliability & Store Operations)](#role-3-operations-admin-operations_admin)
   * [Role 4: Support Admin (Customer Helpdesk Specialist)](#role-4-support-admin-support_admin)
   * [Role 5: Finance Admin (Billing & Subscription Manager)](#role-5-finance-admin-finance_admin)
   * [Role 6: Analytics Admin (Data Analyst & Platform Economist)](#role-6-analytics-admin-analytics_admin)
   * [Role 7: Read-Only Admin (Auditor & Observer)](#role-7-read-only-admin-read_only_admin)
   * [Cross-Role Permission Matrix](#cross-role-permission-matrix)
4. [Statutory Compliance: Indian Business, GST & Cyber Laws](#4-statutory-compliance-indian-business-gst--cyber-laws)

---

## 1. Executive Summary & Architectural Philosophy

The **Muniim Platform Control Center** is an administrative operating system built to govern a multi-tenant ERP platform across hundreds of retail and pharmacy businesses in India.

### Why It Is Strictly Isolated from the Merchant Store App
1. **Zero Tenant Leakage:** Regular store staff log into `/api/auth/` and are strictly scoped to a single store via the `X-Business-Id` header. Super admins log into `/api/platform-admin/` and operate across the entire database without any tenant header restrictions.
2. **Independent Identity Storage:** Platform Admins are stored in `platform_admin_platformadmin`, completely decoupled from store-level users in `accounts_user`. If a store database or merchant account is deleted or banned, the platform admin's identity remains completely intact.
3. **Dedicated Authentication Boundary:** Standard users receive `muniim_access_token`. Platform Admins receive an isolated, privileged session token `muniim_admin_access` tagged with `token_type: "platform_admin_access"`. This guarantees that a compromised store token can never access the Super Admin control center.

---

## 2. End-to-End Operational Lifecycle Flows

---

### Flow 1: Admin Onboarding, MFA & Session Security Lifecycle

This flow handles how an employee joins the internal admin team, sets up security credentials, logs in, and how their sessions are monitored and terminated.

```
[HR / Lead Admin] ──────► Invites New Admin (Sets Role & Temp Password)
                                     │
                                     ▼
                      [System Generates Base32 MFA Secret]
                                     │
                                     ▼
[New Admin] ─────────────► Submits Email & Password at /auth/login/
                                     │
                    ┌────────────────┴────────────────┐
                    │                                 │
           (Password Failed)                 (Password Correct)
                    │                                 │
           [Failed Count += 1]               ┌────────┴────────┐
         (If 5 failures: Lock 15m)           │                 │
                                      (MFA Disabled)     (MFA Enabled)
                                             │                 │
                                     [Login Complete]    [Challenge Token Issued]
                                             │                 │
                                             │       [Admin Enters 6-Digit TOTP]
                                             │                 │
                                             │       (Verified via pyotp window=1)
                                             │                 │
                                             └────────┬────────┘
                                                      │
                                           [Session Record Created]
                                        (Stores IP, User-Agent, Token Hash)
                                                      │
                                           [Audit Log: auth.login.success]
```

#### Step-by-Step Workflow:
1. **Invitation & Account Creation:**
   * A `PLATFORM_OWNER` or `SECURITY_ADMIN` calls `POST /api/platform-admin/rbac/admins/invite/` with the candidate's email, full name, assigned role, and a secure temporary password.
   * Behind the scenes, the backend generates an RFC 6238 Base32 secret (`mfa_secret = MFAService.generate_secret()`), hashes the temporary password using PBKDF2/SHA256, and creates the admin record.
   * An immutable audit log entry `admin.create` is recorded.
2. **Authentication & Brute-Force Shield:**
   * The admin submits credentials to `POST /api/platform-admin/auth/login/`.
   * **Brute-Force Protection:** If an incorrect password is submitted, `failed_login_count` increments. Upon the **5th failed attempt**, the backend sets `locked_until = now() + 15 minutes`. Any subsequent login attempt during this window is blocked with HTTP 403 Forbidden.
3. **MFA Challenge & Verification:**
   * If `mfa_enabled = True`, the login view does not issue final tokens. Instead, it signs a temporary JWT `challenge_token` valid for 5 minutes (`token_type: "platform_admin_mfa_challenge"`).
   * The admin enters their 6-digit authenticator code (Google Authenticator / Authy) to `POST /api/platform-admin/auth/mfa/verify/`.
   * `MFAService.verify_totp(secret, code)` checks the code against a 30-second time-step with a `valid_window=1` allowance to handle minor mobile clock drifts.
4. **Session Registration:**
   * Upon successful login, the backend generates a 2-hour JWT access token and 7-day refresh token.
   * A SHA-256 hash of the token is saved into `PlatformAdminSession` alongside the admin's IP address (extracted from `X-Forwarded-For`), browser User-Agent, and expiration timestamp.
5. **Multi-Device Session Monitoring & Remote Force-Kill:**
   * At any time, an admin can call `GET /api/platform-admin/auth/sessions/` to inspect all devices currently logged into their account.
   * `SECURITY_ADMIN` and `PLATFORM_OWNER` can view active sessions across **all employees company-wide**.
   * If an admin suspects an account breach, they call `POST /api/platform-admin/auth/sessions/{id}/terminate/`, which immediately marks `is_active = False` and logs a high-risk security audit entry.

---

### Flow 2: Daily Platform Monitoring & Executive Command Center

This flow describes how operations and business teams observe platform-wide health, transaction volumes, and live activity feeds every day.

```
[Super Admin Opens Dashboard]
             │
             ├──► Calls /overview/stats/ ────────► [Aggregates 30d GMV, Active Stores, Users]
             │
             ├──► Calls /overview/industry-stats/ ► [Calculates Revenue & Counts by Vertical]
             │
             └──► Calls /overview/activity-feed/ ─► [Streams Latest 20 System Audit Events]
```

#### Step-by-Step Workflow:
1. **Aggregating Platform-Wide KPIs:**
   * Calling `GET /api/platform-admin/overview/stats/` triggers an optimized database query:
     * Counts businesses by status (`ACTIVE`, `SUSPENDED`, `ARCHIVED`).
     * Counts users (`active_users`).
     * Runs an aggregation over the `sales.Invoice` table for the past 30 days (`Sum('total_amount')` and `Count('id')`) to calculate real-time platform Gross Merchandise Value (GMV).
2. **Analyzing Industry Vertical Distribution:**
   * Calling `GET /api/platform-admin/overview/industry-stats/` groups businesses and 30-day invoice GMV by `industry_type` (`PHARMACY`, `GENERAL_RETAIL`, `GROCERY`).
   * This allows executive teams to see market share and which verticals are driving platform transaction volume.
3. **Live Activity Telemetry:**
   * Calling `GET /api/platform-admin/overview/activity-feed/` returns the 20 most recent entries from `PlatformAuditLog`.
   * Displays the actor, action taken, target business, outcome, risk level, and timestamp to provide instant operational visibility.

---

### Flow 3: Tenant Store Lifecycle & Governance Flow

This flow governs how stores are searched, inspected, suspended for compliance or payment failures, reactivated, archived upon business closure, or tombstoned upon legal deletion requests.

```
                              ┌───────────────────────────────────┐
                              │     Merchant Registers Store      │
                              └─────────────────┬─────────────────┘
                                                │
                                                ▼
                                    ┌───────────────────────┐
                                    │    Business: ACTIVE   │
                                    └───────────┬───────────┘
                                                │
                 ┌──────────────────────────────┼──────────────────────────────┐
                 │                              │                              │
         (Payment Default /             (Merchant Closes               (Owner Submits Formal
          Compliance Breach)              Operations)                   Right-to-Delete Request)
                 │                              │                              │
                 ▼                              ▼                              ▼
      [POST .../suspend/]             [POST .../archive/]          [POST .../delete-request/]
                 │                              │                              │
                 ▼                              ▼                              ▼
      ┌──────────────────────┐       ┌──────────────────────┐       ┌──────────────────────┐
      │  Status: SUSPENDED   │       │   Status: ARCHIVED   │       │ Create ApprovalRequest│
      │  is_active: False    │       │   is_active: False   │       │ (Status: PENDING)    │
      │  Staff Logins Blocked│       │   Hidden from Search │       └──────────┬───────────┘
      └──────────┬───────────┘       └──────────┬───────────┘                  │
                 │                              │                   [Four-Eyes Dual Control]
                 └──────────────┬───────────────┘                              │
                                │                                    (Approved by 2nd Admin)
                        (Reactivation Review)                                  │
                                │                                              ▼
                                ▼                                   [BusinessGuardService]
                      [POST .../activate/]                          - Status: DELETED
                                │                                   - Anonymizes PII (Email/Phone)
                                ▼                                   - Invoices & Tax Ledgers Intact
                      ┌──────────────────────┐                      - Locations Deactivated
                      │    Status: ACTIVE    │                      └──────────────────────┘
                      │    is_active: True   │
                      └──────────────────────┘
```

#### Step-by-Step Workflow:
1. **Search & Inspection:**
   * Admins query `GET /api/platform-admin/businesses/?q={term}&industry={code}&status={status}&page=1`.
   * Search queries execute across Store Name, GSTIN, Owner Email, City, and State.
   * Clicking a store calls `GET /api/platform-admin/businesses/{id}/`, returning owner contact info, all store locations, staff memberships, active feature flags, and current subscription plan.
2. **Store Suspension:**
   * When an account is overdue or under compliance investigation, an Operations Admin or Owner calls `POST /api/platform-admin/businesses/{id}/suspend/` with a mandatory reason.
   * Sets `status = SUSPENDED`, `is_active = False`, and stamps `suspended_at`.
   * Records a `HIGH` risk audit log entry.
3. **Store Reactivation:**
   * Once cleared, `POST /api/platform-admin/businesses/{id}/activate/` restores `status = ACTIVE` and clears suspension timestamps.
4. **Store Archival:**
   * If a business permanently closes, `POST /api/platform-admin/businesses/{id}/archive/` soft-deletes the store, hiding it from standard directories while preserving tax records.
5. **Permanent Deletion Request (Four-Eyes Protected):**
   * Calling `POST /api/platform-admin/businesses/{id}/delete-request/` does **not** delete the store immediately.
   * It creates a `CRITICAL` risk record in `ApprovalRequest` and notifies the security team for dual review.

---

### Flow 4: Store Module Configuration & Inventory Guard Flow

This flow explains how Super Admins toggle store-level feature flags (e.g. prescription requirements, batch tracking) and how the system prevents database inventory corruption.

```
[Admin Submits Feature Update] ──► PATCH /api/platform-admin/businesses/{id}/features/
                                                        │
                                                        ▼
                                         [Check: Was batch tracking ON?]
                                                        │
                                         ┌──────────────┴──────────────┐
                                         │                             │
                                        (No)                         (Yes)
                                         │                             │
                                         │             [Is new toggle disabling it?]
                                         │                             │
                                         │                     ┌───────┴───────┐
                                         │                     │               │
                                         │                   (No)            (Yes)
                                         │                     │               │
                                         │                     │     [Query Inventory Batches]
                                         │                     │   (is_active=True, qty > 0)
                                         │                     │               │
                                         │                     │       ┌───────┴───────┐
                                         │                     │       │               │
                                         │                     │   (0 batches)   (Batches > 0)
                                         │                     │       │               │
                                         ▼                     ▼       ▼               ▼
                                 [Features Saved & Audit Log Recorded]          [BLOCKED: HTTP 400]
                                                                            "Cannot disable batch
                                                                            tracking while active stock
                                                                            batches exist."
```

#### Step-by-Step Workflow:
1. **The Risk:** In retail and pharmacy setups, inventory movements rely on the `track_batches` flag. If an admin disables batch tracking while a store still holds 500 units of medicine in Batch #B101, future sales would attempt non-batched deductions, breaking FIFO/FEFO accounting and corrupting the inventory ledger.
2. **The Automated Guard Execution:**
   * When `PATCH /api/platform-admin/businesses/{id}/features/` is called, the request passes into `BusinessGuardService.validate_feature_toggle(business, new_features)`.
   * It checks:
     ```python
     if was_tracking_batches and not will_track_batches:
         active_batches_exist = Batch.objects.filter(
             business=business,
             is_active=True,
             current_quantity__gt=0
         ).exists()
         if active_batches_exist:
             return False, "Cannot disable batch tracking..."
     ```
3. **Outcome:** If positive stock batches exist, the update is rejected with HTTP 400 Bad Request, protecting the integrity of the store's physical inventory records.

---

### Flow 5: Global User Identity & Cross-Tenant Directory Flow

This flow governs how user identities are tracked across multiple stores and how rogue accounts are deactivated platform-wide.

```
[Admin Queries User Directory] ──► GET /api/platform-admin/users/?q={email/phone}
                                                        │
                                                        ▼
                                            [Inspect User Details]
                                        - Profile & Phone
                                        - All Store Memberships
                                        - Store Roles (OWNER/STAFF)
                                                        │
                                          ┌─────────────┴─────────────┐
                                          │                           │
                               (Investigating Suspicious User)   (Restoring Legitimate User)
                                          │                           │
                                          ▼                           ▼
                             [POST .../deactivate/]         [POST .../activate/]
                                          │                           │
                                          ▼                           ▼
                                  - user.is_active=False      - user.is_active=True
                                  - Memberships Deactivated   - Account Unfrozen
                                  - Blocked Across All Stores
```

#### Step-by-Step Workflow:
1. **Multi-Store Identity Resolution:**
   * In Muniim, an account user (`accounts.User`) can have multiple store affiliations (`tenants.BusinessMember`).
   * Calling `GET /api/platform-admin/users/{id}/memberships/` returns every store where this user works, their role (`OWNER`, `MANAGER`, `CASHIER`), and whether their membership is active.
2. **Platform-Wide Deactivation:**
   * If a user is identified as committing fraud or leaking data, a `PLATFORM_OWNER` calls `POST /api/platform-admin/users/{id}/deactivate/` with a mandatory reason (minimum 5 characters).
   * The backend sets `user.is_active = False` and deactivates all active business memberships:
     ```python
     user.business_memberships.filter(is_active=True).update(is_active=False)
     ```
   * The user is immediately blocked from logging into any store in the network.
3. **Reactivation:** Calling `POST /api/platform-admin/users/{id}/activate/` restores the user's active status.

---

### Flow 6: Four-Eyes Dual Control & Critical Approvals Flow

This flow implements **Dual-Control Authorization (Four-Eyes Principle)** to ensure that no single employee can execute catastrophic actions without secondary review.

```
[Admin A (Requester)] ──────► Initiates Critical Action (e.g. Delete Business)
                                            │
                                            ▼
                           [System Creates ApprovalRequest]
                           - status: PENDING
                           - requested_by: Admin A
                           - payload & risk_level: CRITICAL
                                            │
                                            ▼
[Admin A Attempts to Approve] ──────────────┴──────────────► [BLOCKED: HTTP 403]
                                                             "Four-Eyes Violation:
                                                             You cannot approve your own request."
                                            │
                                            ▼
[Admin B (Independent Reviewer)] ──► Inspects Request Details (/approvals/{id}/)
                                            │
                           ┌────────────────┴────────────────┐
                           │                                 │
                    (Reject Request)                  (Approve Request)
                           │                                 │
                           ▼                                 ▼
                 [POST .../reject/]                [POST .../approve/]
                 - Mandatory Note                  - Atomic Execution Inside Transaction
                 - status: REJECTED                - BusinessGuardService.tombstone_business()
                 - Requester Notified              - status: EXECUTED
                                                   - Audit Log: approval.execute
```

#### Step-by-Step Workflow:
1. **The Trigger:** A customer formally exercises their right to be deleted under data protection laws. An admin calls `POST /api/platform-admin/businesses/{id}/delete-request/`.
2. **Request Queuing:** The backend creates an `ApprovalRequest` record with `status = PENDING`.
3. **Enforcing Dual-Control in Code:**
   * If the initiating admin attempts to approve the request, the backend detects:
     ```python
     if approval.requested_by_id == request.admin.id:
         AuditService.log(action="approval.self_approve.blocked", risk_level="CRITICAL", ...)
         return Response({"message": "Four-Eyes Violation: You cannot approve your own request."}, status=403)
     ```
4. **Independent Review & Execution:**
   * A different admin (`SECURITY_ADMIN` or `PLATFORM_OWNER`) opens `GET /api/platform-admin/approvals/`.
   * They review the target store, the submitted reason, and legal authorization.
   * Calling `POST /api/platform-admin/approvals/{id}/approve/` triggers an atomic transaction:
     * Executes `BusinessGuardService.tombstone_business()` (soft-deleting and anonymizing PII).
     * Updates approval status to `EXECUTED`.
     * Logs the approval and execution in the immutable audit trail.

---

### Flow 7: System Health, Incident War Room & Maintenance Flow

This flow manages how engineering teams monitor server subsystems, handle live platform outages, and broadcast maintenance windows to merchant POS screens.

```
                               [Health Probes Service]
                       (Cached for 60s to prevent DB flooding)
                                          │
                      ┌───────────────────┼───────────────────┐
                      │                   │                   │
               [PostgreSQL Probe]   [Redis Cache Probe]  [Storage Probe]
               - Runs SELECT 1;     - Writes/Reads Key   - Verifies Cloudinary
               - Measures ms        - Measures ms        - Checks readiness
                      │                   │                   │
                      └───────────────────┼───────────────────┘
                                          │
                       ┌──────────────────┴──────────────────┐
                       │                                     │
                 (All Healthy)                        (Latency High / Error)
                       │                                     │
                 [Status: HEALTHY]                     [Status: DEGRADED / DOWN]
                                                             │
                                                             ▼
                                                [Operations Admin War Room]
                                                             │
                                                             ▼
                                                [POST /operations/incidents/]
                                                - Creates INC-YYYYMMDD-001
                                                - Severity: SEV1 to SEV4
                                                - Affected Services Listed
                                                             │
                                                             ▼
                                                [Engineers Mitigate Issue]
                                                             │
                                                             ▼
                                                [POST .../incidents/{id}/update/]
                                                - Adds Timeline Message
                                                - Updates Status: RESOLVED
```

#### Step-by-Step Workflow:
1. **Health Probes (`/operations/health/`):**
   * The backend measures live response times:
     * **Postgres:** Executes `SELECT 1;` cursor query and calculates round-trip latency in milliseconds.
     * **Redis:** Writes a temporary key `health_probe_test_key` and reads it back.
   * Results are cached for 60 seconds to avoid database probe storms.
2. **Incident Declaration & Tracking (`/operations/incidents/`):**
   * If a subsystem degrades, an Operations Admin declares an incident.
   * The system assigns a sequential tracking ID (`INC-20261003-001`) and sets severity (`SEV1` Critical Outage down to `SEV4` Low Impact).
   * As the team investigates, updates are posted to the incident timeline (`status: INVESTIGATING -> MITIGATED -> RESOLVED`).
3. **Scheduled Maintenance Broadcasts (`/operations/maintenance/`):**
   * When database maintenance or major upgrades are required, admins schedule a maintenance window.
   * Configures start/end timestamps, scope (`FULL_PLATFORM`, `PHARMACY`, `GENERAL_RETAIL`, or a specific business), and a broadcast message (e.g., *"Scheduled maintenance between 2:00 AM and 4:00 AM IST"*).

---

### Flow 8: Alert Center & Intelligent Deduplication Engine

This flow aggregates system warnings and prevents alert fatigue through automated deduplication.

```
[System Event / Warning Occurs] ──► Deduplication Check (dedupe_key)
                                                │
                                ┌───────────────┴───────────────┐
                                │                               │
                          (New Alert)                   (Existing Key Matches)
                                │                               │
                                ▼                               ▼
                     [Create PlatformAlert]           [occurrence_count += 1]
                     - status: OPEN                   [last_seen_at = now()]
                     - severity: CRITICAL/WARNING
                                │
                                ▼
                     [Operations Admin Reviews]
                                │
                 ┌──────────────┼──────────────┐
                 │              │              │
           (Acknowledge)    (Resolve)      (Suppress)
                 │              │              │
                 ▼              ▼              ▼
           status =       status =       status =
           ACKNOWLEDGED   RESOLVED       SUPPRESSED
           (Under Inv.)   (Closed)       (Muted with Reason)
```

#### Step-by-Step Workflow:
1. **Automated Deduplication:**
   * When an error occurs repeatedly, generating alerts naively floods the database.
   * The alert engine computes a deterministic `dedupe_key` (e.g., `db_pool_exhausted_node_1`). If an open alert exists with this key, the engine increments `occurrence_count` and updates `last_seen_at` without spamming new records.
2. **Lifecycle Transitions:**
   * **`Acknowledge`:** Admin acknowledges the alert, recording their identity so other team members know it is being addressed.
   * **`Resolve`:** Closes the alert once the root cause is fixed.
   * **`Suppress`:** Silences known recurring alerts (e.g. during planned testing) with a mandatory justification.

---

### Flow 9: SaaS Plans, Subscriptions & Monetization Engine

This flow manages how SaaS pricing tiers are configured and how merchant subscriptions are assigned, upgraded, or extended.

```
[Finance Admin Creates Plan] ──► POST /api/platform-admin/plans/save/
                                            │
                                            ▼
                                [Defines Pricing & Limits]
                                - code: "pharmacy_pro"
                                - price: ₹1,999/month
                                - limits: {"max_locations": 5, "max_users": 10}
                                - entitlements: {"track_batches": true}
                                            │
                                            ▼
[Merchant Subscribes] ─────────► POST /api/platform-admin/subscriptions/assign/
                                            │
                                            ▼
                                [Subscription Record Created]
                                - status: TRIAL / ACTIVE
                                - trial_ends_at: now() + trial_days
                                - current_period_end: now() + 30 days
                                            │
                                            ▼
[Merchant Requests Extension] ─► POST .../subscriptions/{id}/extend-trial/
                                 - additional_days: 14
                                 - reason: "Client hardware setup delayed"
                                 - trial_ends_at extended; logged in audit
```

#### Step-by-Step Workflow:
1. **Dynamic Plan Tier Configuration:**
   * Finance Admins call `POST /api/platform-admin/plans/save/` to define or update tiers.
   * Stores prices, intervals (`MONTHLY`/`YEARLY`), JSON resource limits (max locations, max users), and JSON feature entitlements (e.g. `track_batches: true`, `has_prescriptions: true`).
2. **Subscription Assignment:**
   * Calling `POST /api/platform-admin/subscriptions/assign/` links a store to a plan.
   * Manages status transitions: `TRIAL`, `ACTIVE`, `PAST_DUE`, `CANCELLED`, `EXPIRED`.
3. **Trial Period Extensions:**
   * Calling `POST /api/platform-admin/subscriptions/{id}/extend-trial/` adds days to `trial_ends_at` with documented justification.
4. **Platform Usage Analytics:**
   * Calling `GET /api/platform-admin/analytics/usage/` aggregates system-wide resource utilization: total registered businesses, catalogued products, generated invoices, and subscriber distribution across tiers.

---

### Flow 10: Data Export Center & Ephemeral Download Flow

This flow governs how bulk database records are exported for auditing, accounting, or business analysis while preventing data leaks.

```
[Admin Requests Export] ──────► POST /api/platform-admin/exports/request/
                                            │
                                            ▼
                                [Validate Business Purpose]
                                - export_type: INVOICES / USERS / AUDIT_LOGS
                                - format: CSV
                                - purpose: "Statutory Tax Audit 2026"
                                            │
                                            ▼
                               [Sensitive Data Check]
                               (If USERS or AUDIT_LOGS: is_sensitive = True)
                                            │
                                            ▼
                               [DataExportRequest Created]
                               - status: READY
                               - expires_at: now() + 7 days (Auto-Purge)
                                            │
                                            ▼
[Admin Downloads File] ───────► GET /api/platform-admin/exports/{id}/download/
                                            │
                                            ▼
                               - Streams Dynamic CSV Content
                               - Increments download_count
                               - Logs export.download in Audit Trail
```

#### Step-by-Step Workflow:
1. **Mandatory Business Justification:** Every export request requires an explicit `purpose` parameter explaining why the data is being exported.
2. **Sensitive Data Classification:** Exports containing user identities or audit logs are automatically flagged `is_sensitive = True`, prompting heightened audit visibility.
3. **Ephemeral 7-Day Auto-Purge:** Export requests are stamped with an expiration date 7 days from creation (`expires_at = now() + 7 days`), after which download access is permanently blocked.
4. **Download Audit Logging:** When an admin downloads the generated CSV via `GET /api/platform-admin/exports/{id}/download/`, the backend increments `download_count` and logs the downloading admin's identity, IP address, and timestamp in the audit ledger.

---

### Flow 11: Immutable Audit Trail & Forensic Investigation Flow

This flow guarantees that every administrative action, data modification, and login event is permanently captured for compliance and incident investigations.

```
               ┌────────────────────────────────────────────────────────┐
               │         Any Admin Action Occurs on Platform            │
               │ (e.g. Login, Role Change, Store Suspend, Export, etc.) │
               └───────────────────────────┬────────────────────────────┘
                                           │
                                           ▼
                                 [AuditService.log()]
                                           │
                    ┌──────────────────────┼──────────────────────┐
                    │                      │                      │
             [Actor Metadata]      [Network Metadata]     [State Capture]
             - actor_email         - Client IP address    - before_state (JSON)
             - actor_role          - User-Agent string    - after_state (JSON)
             - target_type/id      - Occurred timestamp   - submitted reason
                    │                      │                      │
                    └──────────────────────┼──────────────────────┘
                                           │
                                           ▼
                               [PlatformAuditLog Record]
                                  (Strictly Append-Only)
                                           │
                                           ▼
                       [Investigator Queries /audit/logs/]
                                           │
                                           ▼
                       [Inspects /audit/logs/{id}/ (Diff)]
                       - Views exact Before vs After JSON Diff
                       - Identifies exact IP address & device
```

#### Step-by-Step Workflow:
1. **Automated Interception:** Every state-changing view in `platform_admin` invokes `AuditService.log()`.
2. **Forensic Network Metadata:** Automatically extracts the real client IP address from `X-Forwarded-For` or `REMOTE_ADDR` and captures the browser User-Agent.
3. **State Diffing:** Captures the previous database state (`before_state`) and the new state (`after_state`). For example, when an admin changes a store's role:
   * `before_state: {"role": "SUPPORT_ADMIN"}`
   * `after_state: {"role": "OPERATIONS_ADMIN"}`
4. **Append-Only Immutability:** The audit log table strictly forbids `UPDATE` and `DELETE` operations, guaranteeing that no rogue administrator can erase their tracks.

---

## 3. Deep-Dive RBAC Role Profiles

---

### Role 1: Platform Owner (`PLATFORM_OWNER`)
* **Role Summary:** The executive authority of the platform (Founder, CTO, VP of Engineering).
* **Core Mandate:** Total governance, strategic overrides, and final accountability for the entire SaaS network.

#### Detailed Powers (What They CAN Do)
* **Bypass All Permission Checks:** `admin.has_perm()` automatically returns `True` for Platform Owner.
* **Store Governance:** Suspend, reactivate, archive, and delete businesses; toggle any store feature module.
* **User Management:** Deactivate and reactivate store user logins platform-wide.
* **Security & RBAC:** Invite new platform admins, promote/demote any admin, revoke admin roles, and terminate any active device session.
* **Financial Management:** Create and update SaaS plans, assign subscriptions, and grant trial extensions.
* **Infrastructure & Incident Management:** Declare platform outages (`SEV1`–`SEV4`), post incident timeline updates, and schedule maintenance windows.
* **Data Access:** Request and download complete data exports.

#### Detailed Restrictions (What They CANNOT Do)
* **Cannot Self-Approve Four-Eyes Requests:** When the Platform Owner requests a high-risk deletion, **they cannot approve their own submission**. A second administrator (such as a Security Admin) must review and authorize the transaction.

#### Real-Life Industry Scenario
> An enterprise pharmacy chain operating 25 branches requests a custom contract with specialized batch-tracking and prescription OCR capabilities. The Platform Owner creates the custom SaaS plan, overrides the feature flags across all 25 stores, and assigns an Operations Admin to monitor the rollout.

---

### Role 2: Security Admin (`SECURITY_ADMIN`)
* **Persona:** Chief Information Security Officer (CISO), Compliance & Risk Lead.
* **Core Mandate:** Protects credentials, audits administrative activities, controls employee permissions, and acts as the approving judge for high-risk actions.

#### Detailed Powers (What They CAN Do)
* **Active Session Oversight & Force-Kill:** Inspect all active sessions across all devices for every employee company-wide (`GET /auth/sessions/`) and immediately terminate any compromised session (`POST /auth/sessions/{id}/terminate/`).
* **Admin Onboarding & RBAC:** Invite new platform admins, assign roles, and revoke roles down to `READ_ONLY_ADMIN`.
* **Four-Eyes Dual Control Judge:** Review and authorize or reject critical actions submitted by other admins (`POST /approvals/{id}/approve/` & `POST /approvals/{id}/reject/`).
* **Forensic Audit Investigation:** Search and inspect the full audit trail, examine before-and-after JSON state diffs, and view client IP addresses.
* **Alert Center Management:** Acknowledge, resolve, and suppress security, infrastructure, and billing alerts.
* **Read-Only Inspection:** View all businesses, store locations, and users to investigate anomalies.

#### Detailed Restrictions (What They CANNOT Do)
* Cannot suspend, reactivate, or archive store tenants.
* Cannot modify store feature flags.
* Cannot deactivate store users directly.
* Cannot create or edit SaaS plans or subscriptions.
* Cannot declare server outages (incidents) or schedule maintenance windows.
* Cannot download customer data export files.

#### Real-Life Industry Scenario
> An alert flags that an admin account logged in from an unrecognized IP address in another country. The Security Admin immediately terminates the active session, demotes the admin account to `READ_ONLY_ADMIN` to freeze privileges, and examines the before/after audit state diffs to verify that no unauthorized changes were made.

---

### Role 3: Operations Admin (`OPERATIONS_ADMIN`)
* **Persona:** Site Reliability Engineer (SRE), DevOps Engineer, Technical Operations Lead.
* **Core Mandate:** Ensures platform uptime, monitors subsystem latencies, manages live outages, schedules maintenance downtime, and executes store suspensions for non-payment.

#### Detailed Powers (What They CAN Do)
* **Subsystem Health Monitoring:** Inspect live latency and status probes for PostgreSQL, Redis Cache, and Cloudinary storage (`GET /operations/health/`).
* **Incident Commander:** Declare operational outages (`SEV1` Critical Outage down to `SEV4` Low Impact), post live timeline updates, and mark incidents resolved.
* **Maintenance Scheduling:** Schedule planned maintenance windows and set broadcast notification banners displayed on merchant POS terminals.
* **Store Suspension & Reactivation:** Suspend stores (for non-payment or compliance failure) and restore active operations once cleared.
* **Operational Alert Center:** Acknowledge, resolve, and suppress infrastructure alerts.
* **Audit & Analytics Inspection:** Read audit logs and platform usage analytics.

#### Detailed Restrictions (What They CANNOT Do)
* Cannot modify store feature flags (like disabling batch tracking).
* Cannot permanently delete stores.
* Cannot invite admins, assign roles, or terminate admin sessions.
* Cannot create SaaS pricing plans or assign subscriptions.
* Cannot download customer data export files.

#### Real-Life Industry Scenario
> During peak evening retail hours, a database connection pool runs out of available sockets. The Operations Admin checks the health probes, declares a `SEV2 - Major Degradation` incident, increases the connection pool limit, verifies that latency drops back to 10ms, and posts a resolution update on the incident timeline.

---

### Role 4: Support Admin (`SUPPORT_ADMIN`)
* **Persona:** Level-2 / Level-3 Technical Support Executive, Customer Care Lead.
* **Core Mandate:** Troubleshoots merchant support tickets by inspecting store setups, staff memberships, and historical audit changes without any ability to modify production data.

#### Detailed Powers (What They CAN Do)
* **Read-Only Business Inspection:** Search and view any registered business across India, inspect store locations, staff memberships, active modules, and 30-day transaction summaries.
* **Cross-Store User Search:** Search users across stores by name, email, or phone to inspect which businesses they belong to and their assigned roles.
* **Audit Trail Investigation:** Read audit logs to investigate merchant questions (e.g. *"Who deleted my stock batch yesterday?"*).
* **Alert Awareness:** View active alerts to see if a customer's issue is caused by a wider platform outage.
* **Dashboard Visibility:** View high-level metrics and the live activity feed.

#### Detailed Restrictions (What They CANNOT Do)
* **STRICTLY ZERO WRITE ACCESS:** Cannot edit, create, delete, suspend, or toggle any record in the system.
* Cannot suspend or activate stores.
* Cannot deactivate user logins.
* Cannot invite admins or modify roles.
* Cannot approve Four-Eyes requests.
* Cannot modify billing, plans, or subscriptions.
* Cannot download data export files.

#### Real-Life Industry Scenario
> A retail store owner calls support stating: *"My cashier can no longer log in!"* The Support Admin searches the user's phone number, sees that their membership in that store was marked inactive by the store manager two days ago (verified via audit logs), and explains this to the owner.

---

### Role 5: Finance Admin (`FINANCE_ADMIN`)
* **Persona:** Billing Operations Lead, Accounts Receivable Specialist, SaaS Finance Controller.
* **Core Mandate:** Manages pricing plans, monitors platform GMV and revenue metrics, assigns merchant subscriptions, handles billing disputes, and extends customer trials.

#### Detailed Powers (What They CAN Do)
* **Pricing Tier Management:** Create and update SaaS plans (`/plans/save/`) — configuring monthly/annual pricing, trial days, location limits, user limits, and module entitlements.
* **Subscription Governance:** Assign new plans to businesses or update their subscription status (`TRIAL`, `ACTIVE`, `PAST_DUE`, `CANCELLED`).
* **Trial Period Extensions:** Grant prospective merchants additional trial days (`/subscriptions/{id}/extend-trial/`) with documented justification.
* **Financial Analytics:** View platform GMV, 30-day invoice volumes, and subscription tier distributions.
* **Read-Only Business Inspection:** Look up business details, billing addresses, and GSTINs to generate tax invoices.
* **Export Metadata:** View data export request histories.

#### Detailed Restrictions (What They CANNOT Do)
* Cannot manage admins, change roles, or terminate sessions.
* Cannot suspend stores directly (must coordinate with Operations Admin) or toggle feature flags.
* Cannot deactivate users.
* Cannot declare server outages or schedule maintenance.

#### Real-Life Industry Scenario
> A prospective merchant with 3 stores requests an extra 14 days to test hardware barcode scanners before their trial expires. The Finance Admin reviews the request, extends the trial by 14 days, records the reason in the audit ledger, and the merchant continues testing uninterrupted.

---

### Role 6: Analytics Admin (`ANALYTICS_ADMIN`)
* **Persona:** Business Intelligence (BI) Analyst, Growth Strategist, Platform Economist.
* **Core Mandate:** Analyzes cross-platform trends, industry sales volumes, and merchant adoption to inform product and business strategy.

#### Detailed Powers (What They CAN Do)
* **Platform Metrics & KPIs:** View total GMV, invoice trends, store counts, active users, and subscription distributions.
* **Industry Vertical Breakdown:** Compare business counts and revenue across industry verticals (`PHARMACY`, `GENERAL_RETAIL`, `GROCERY`).
* **Data Export Initiation:** Request business directory and user directory exports for analytical modeling in external BI tools (Tableau/PowerBI).
* **Read-Only Inspection:** View stores and users in read-only mode to understand demographic trends.

#### Detailed Restrictions (What They CANNOT Do)
* Cannot modify any platform data, stores, users, or plans.
* Cannot approve actions or manage security/RBAC.
* Cannot declare incidents or schedule maintenance.

#### Real-Life Industry Scenario
> The executive team needs to know whether pharmacy stores or general retail stores generate higher invoice volumes during holiday weekends. The Analytics Admin pulls the industry breakdown and usage analytics to prepare the quarterly business review.

---

### Role 7: Read-Only Admin (`READ_ONLY_ADMIN`)
* **Persona:** External Statutory Auditor, Legal Observer, Executive Stakeholder, Trainee.
* **Core Mandate:** Complete visibility across all operational, financial, and audit data without the ability to modify, corrupt, or alter any record.

#### Detailed Powers (What They CAN Do)
* **Read-Only Access Across:**
  * Overview Dashboard & KPIs
  * Business & Store Directory
  * Global User Directory
  * Complete Audit Trail & State Diffs
  * Subsystem Health Probes & Incidents
  * Active Alerts
  * SaaS Plans & Subscriptions
  * Platform Usage Analytics

#### Detailed Restrictions (What They CANNOT Do)
* **CANNOT PERFORM ANY WRITE ACTION:** Every single `POST`, `PUT`, `PATCH`, and `DELETE` operation across the entire platform returns `403 Forbidden`.

#### Real-Life Industry Scenario
> An external tax auditing firm needs to verify that Muniim complies with Section 36 of the Indian CGST Act. The firm is given a `READ_ONLY_ADMIN` account. They inspect the audit logs, retention schedules, and store directories, verifying compliance without any risk of data tampering.

---

### Cross-Role Permission Matrix

| Module / Action | `PLATFORM_OWNER` | `SECURITY_ADMIN` | `OPERATIONS_ADMIN` | `SUPPORT_ADMIN` | `FINANCE_ADMIN` | `ANALYTICS_ADMIN` | `READ_ONLY_ADMIN` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **View Dashboard & Stats** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Search Businesses & Users** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **View Audit Trail & Diffs** | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ |
| **Suspend / Reactivate Business** | ✅ | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ |
| **Override Feature Flags** | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Deactivate Store Users** | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Invite Admins & Assign Roles** | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Terminate Admin Sessions** | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Four-Eyes Approval Decision** | ✅* | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Manage Incidents & Outages** | ✅ | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ |
| **Schedule Maintenance Windows**| ✅ | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ |
| **Manage Alert Center** | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| **Manage SaaS Plans & Subscriptions** | ✅ | ❌ | ❌ | ❌ | ✅ | ❌ | ❌ |
| **Extend Customer Trials** | ✅ | ❌ | ❌ | ❌ | ✅ | ❌ | ❌ |
| **Request & Download Exports** | ✅ | ❌ | ❌ | ❌ | Read Only | ✅ | ❌ |

*\*Note: Platform Owner cannot approve their own submitted requests (Four-Eyes rule).*

---

## 4. Statutory Compliance: Indian Business, GST & Cyber Laws

The Muniim Platform Control Center is built strictly adhering to Indian commercial, taxation, and cyber laws:

### 1. Indian Goods and Services Tax (CGST) Act, 2017 — Section 36
* **The Law:** Every registered taxable person must keep and maintain books of account and tax invoices for a minimum of **72 months (6 years)** from the due date of furnishing the annual return.
* **Our Implementation:** Hard-deletion of stores, invoices, or tax ledgers is strictly blocked in code. When a business requests deletion, `BusinessGuardService.tombstone_business()` soft-deletes the store, anonymizes customer PII, but permanently preserves all GST tax ledgers for the mandatory 6-year retention period.

### 2. Information Technology (IT) Act, 2000 & CERT-In Cyber Security Directions
* **The Law:** Mandates secure storage of administrative access logs, multi-factor authentication for privileged accounts, and traceability of all system changes.
* **Our Implementation:**
  * Mandatory TOTP MFA for super admins.
  * Multi-device session tracking with force-kill capability.
  * Append-only immutable audit trail capturing IP addresses and before/after state diffs.
  * Four-Eyes dual control for critical administrative actions.
