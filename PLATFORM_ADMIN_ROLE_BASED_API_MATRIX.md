AdminSecret123!# MUNIIM Platform Admin Panel — Role-Based API & Capabilities Matrix

> **Document Classification:** Master Platform RBAC & API Authorization Matrix  
> **Platform Version:** 1.0.0  
> **Base URL:** `/api/platform-admin/`  
> **Total Endpoints in System:** **58 APIs across 11 functional modules**  
> **Authentication Architecture:** Independent Platform JWT Session Cookie (`muniim_admin_access`) & Bearer Token Authentication, strictly decoupled from tenant store credentials.

---

## Quick Navigation

1. [Architectural Overview & RBAC Design](#architectural-overview--rbac-design)
2. [Role 1: PLATFORM_OWNER (Platform Owner / Super Boss)](#1-role-platform_owner-platform-owner--super-boss) — 58 APIs
3. [Role 2: SECURITY_ADMIN (Chief Security & Access Officer)](#2-role-security_admin-chief-security--access-officer) — 36 APIs
4. [Role 3: OPERATIONS_ADMIN (SRE & Store Operations Manager)](#3-role-operations_admin-sre--store-operations-manager) — 31 APIs
5. [Role 4: SUPPORT_ADMIN (Customer Helpdesk Specialist)](#4-role-support_admin-customer-helpdesk-specialist) — 22 APIs
6. [Role 5: FINANCE_ADMIN (Billing & Subscription Manager)](#5-role-finance_admin-billing--subscription-manager) — 23 APIs
7. [Role 6: ANALYTICS_ADMIN (Data Analyst & Platform Economist)](#6-role-analytics_admin-data-analyst--platform-economist) — 21 APIs
8. [Role 7: READ_ONLY_ADMIN (Auditor & Executive Observer)](#7-role-read_only_admin-auditor--executive-observer) — 28 APIs
9. [Master Quick-Reference Table (By Capability)](#8-master-quick-reference-table)
10. [Endpoint-Level Master Authorization Matrix (58 APIs × 7 Roles)](#9-endpoint-level-master-authorization-matrix)
11. [Summary of API Counts & Coverage](#10-summary-of-api-counts--coverage)

---

## Architectural Overview & RBAC Design

The Muniim Platform Control Center employs an enterprise-grade role-based access control engine with the following foundational principles:

1. **Dedicated Identity Model:** Administrative users (`PlatformAdmin`) are stored completely separate from merchant store accounts (`User`), preventing privilege escalation or tenant leakage.
2. **Permission Keys Enforcement:** Granular capabilities (e.g. `business.suspend`, `admin.invite`, `approval.decide`) are enforced via the `platform_permission_required` DRF permission decorator.
3. **Session Sovereignty:** All admin actions run with active session validation (`PlatformAdminSession`). Admins can inspect their own sessions, while `PLATFORM_OWNER` and `SECURITY_ADMIN` can terminate sessions company-wide.
4. **Mandatory MFA & Self-Service:** Any authenticated admin can configure TOTP secrets, activate MFA with authenticator verification, and disable MFA with password verification.
5. **Four-Eyes Dual Control (Maker-Checker):** Catastrophic actions (such as permanent store deletion and PII tombstoning) require multi-admin approval. The system strictly blocks self-approval.

---

## 1. Role: `PLATFORM_OWNER` (Platform Owner / Super Boss)

* **Who this is:** Founder, CTO, VP of Engineering, Head of Platform.
* **Summary:** Executive authority over the entire Muniim ecosystem. Automatically bypasses capability checks (`admin.has_perm()` returns `True`) and can invoke every endpoint in the platform.

### ✅ APIs In Their Hand (Full Platform Access — 58 APIs across 11 Modules)

| # | Module | Method | Endpoint URL | API Name | What It Does (Functionality) |
|---|---|:---:|---|---|---|
| 1 | **Auth** | `POST` | `/auth/login/` | Admin Login | Authenticates with email and password. |
| 2 | | `POST` | `/auth/refresh/` | Refresh Access Token | Issues a new access token using HttpOnly refresh cookie. |
| 3 | | `POST` | `/auth/mfa/verify/` | Verify MFA Code | Submits 6-digit TOTP code to complete login. |
| 4 | | `GET` | `/auth/mfa/setup/` | Setup MFA Secret | Generates TOTP secret and QR code provisioning URI. |
| 5 | | `POST` | `/auth/mfa/enable/` | Enable MFA | Verifies initial authenticator code and activates MFA. |
| 6 | | `POST` | `/auth/mfa/disable/` | Disable MFA | Disables MFA after verifying password. |
| 7 | | `POST` | `/auth/logout/` | Admin Logout | Logs out and invalidates current session. |
| 8 | | `GET` | `/auth/me/` | Current Profile | Returns own profile, role, and all permissions. |
| 9 | | `GET` | `/auth/sessions/` | List All Sessions | Views active login sessions of **all** admins company-wide. |
| 10 | | `POST` | `/auth/sessions/{id}/terminate/` | Force-Kill Session | Kills any active session on any admin's device. |
| 11 | **Dashboard** | `GET` | `/overview/stats/` | Platform Key Metrics | Views store counts, user counts, and 30-day platform GMV. |
| 12 | | `GET` | `/overview/industry-stats/` | Industry Breakdown | Views store count and GMV by vertical (Pharmacy, Retail). |
| 13 | | `GET` | `/overview/activity-feed/` | Live Activity Feed | Views the 20 most recent platform audit events. |
| 14 | **Stores** | `GET` | `/businesses/` | Search Businesses | Searches and filters all registered stores across India. |
| 15 | | `GET` | `/businesses/{id}/` | Business Detail | Views store profile, locations, staff members, and sales. |
| 16 | | `POST` | `/businesses/{id}/suspend/` | Suspend Store | Blocks store staff logins while preserving inventory & invoices. |
| 17 | | `POST` | `/businesses/{id}/activate/` | Reactivate Store | Restores a suspended or archived store back to active. |
| 18 | | `POST` | `/businesses/{id}/archive/` | Archive Store | Soft-deletes a closed store, preserving records for tax laws. |
| 19 | | `PATCH`| `/businesses/{id}/features/` | Override Feature Flags | Enables/disables modules (e.g. batch tracking, prescriptions). |
| 20 | | `POST` | `/businesses/{id}/delete-request/`| Request Permanent Delete | Queues a business for compliant tombstoning (Four-Eyes). |
| 21 | **Users** | `GET` | `/users/` | Search All Users | Searches users across all stores by name, email, or phone. |
| 22 | | `GET` | `/users/{id}/` | User Profile | Views user profile details, status, and created date. |
| 23 | | `GET` | `/users/{id}/memberships/` | User Store Memberships | Views every store where this user works and their role. |
| 24 | | `POST` | `/users/{id}/deactivate/` | Deactivate User | Instantly bans a user account across all stores. |
| 25 | | `POST` | `/users/{id}/activate/` | Reactivate User | Restores an inactive user's login access. |
| 26 | **RBAC** | `GET` | `/rbac/admins/` | List Super Admins | Lists all platform admin accounts, roles, and MFA status. |
| 27 | | `POST` | `/rbac/admins/invite/` | Invite New Admin | Creates/invites a new admin with an assigned role. |
| 28 | | `GET` | `/rbac/roles/` | List Roles Catalog | Views all 7 pre-defined platform roles and capabilities. |
| 29 | | `GET` | `/rbac/permissions/` | Permission Catalog | Views all permission keys grouped by resource. |
| 30 | | `POST` | `/rbac/admins/{id}/assign-role/`| Assign Role | Changes the platform role of an admin (promote/demote). |
| 31 | | `POST` | `/rbac/admins/{id}/revoke-role/` | Revoke Role | Demotes an admin back to Read-Only Admin. |
| 32 | **Audit** | `GET` | `/audit/logs/` | Query Audit Logs | Searches the append-only ledger of all platform actions. |
| 33 | | `GET` | `/audit/logs/{id}/` | View Audit State Diff | Views exact before vs. after JSON diff of any action. |
| 34 | | `GET` | `/audit/retention-policies/`| View Retention Rules | Views CGST 6-year retention and log purge policies. |
| 35 | **Approvals** | `GET` | `/approvals/` | List Pending Approvals | Views critical actions waiting for dual-control authorization. |
| 36 | | `GET` | `/approvals/{id}/` | View Approval Detail | Inspects request payload and justification. |
| 37 | | `POST` | `/approvals/{id}/approve/` | Approve Request | Authorizes and executes a critical action (if not self-requested). |
| 38 | | `POST` | `/approvals/{id}/reject/` | Reject Request | Rejects a critical action with mandatory feedback. |
| 39 | **Operations**| `GET` | `/operations/health/` | Subsystem Health Probes | Checks live latency for PostgreSQL, Redis, and Storage. |
| 40 | | `GET` | `/operations/incidents/` | List Incidents | Views ongoing and resolved outages (SEV1–SEV4). |
| 41 | | `POST` | `/operations/incidents/create/` | Declare Incident | Declares an operational outage with affected services. |
| 42 | | `POST` | `/operations/incidents/{id}/update/`| Post Incident Update | Posts timeline message or marks incident resolved. |
| 43 | | `GET` | `/operations/maintenance/` | List Maintenance Windows| Views upcoming and historical scheduled downtime. |
| 44 | | `POST` | `/operations/maintenance/schedule/`| Schedule Maintenance | Schedules downtime and broadcasts POS banner to stores. |
| 45 | **Alerts** | `GET` | `/alerts/` | List Active Alerts | Views system, security, and billing alerts. |
| 46 | | `POST` | `/alerts/{id}/acknowledge/` | Acknowledge Alert | Marks an alert as being actively investigated. |
| 47 | | `POST` | `/alerts/{id}/resolve/` | Resolve Alert | Closes an alert once the issue is fixed. |
| 48 | | `POST` | `/alerts/{id}/suppress/` | Suppress / Mute Alert | Silences recurring alerts with documented reason. |
| 49 | **Exports** | `POST` | `/exports/request/` | Request Data Export | Requests bulk export of stores, users, invoices, etc. |
| 50 | | `GET` | `/exports/` | List Export Requests | Views export history, file sizes, and statuses. |
| 51 | | `GET` | `/exports/{id}/status/` | Check Export Status | Polls progress of export generation. |
| 52 | | `GET` | `/exports/{id}/download/` | Secure Download Export | Streams dynamic CSV file download. |
| 53 | **SaaS Plans** | `GET` | `/plans/` | List SaaS Plans | Lists all pricing tiers with subscriber counts. |
| 54 | | `POST` | `/plans/save/` | Create or Update Plan | Creates/edits plan prices, limits, and entitlements. |
| 55 | **Subscriptions**| `GET` | `/subscriptions/` | List Subscriptions | Views all store subscriptions and statuses. |
| 56 | | `POST` | `/subscriptions/assign/` | Assign Subscription | Assigns or upgrades a store's SaaS tier. |
| 57 | | `POST` | `/subscriptions/{id}/extend-trial/`| Extend Trial Days | Grants extra free trial days to a prospective merchant. |
| 58 | **Analytics** | `GET` | `/analytics/usage/` | Usage Analytics | Views system-wide counts: total products, invoices, users. |
| 59 | **Promo Coupons** | `GET` | `/coupons/` | List Promo Coupons | Views all promo discount coupons and redemption stats. |
| 60 | | `POST` | `/coupons/` | Create Promo Coupon | Creates new percentage or flat discount promo coupon. |
| 61 | | `GET` / `PATCH` / `DELETE` | `/coupons/{id}/` | Manage Coupon | Retrieves, modifies discounts, or deactivates promo coupon. |

### 🚫 What is NOT in their hand (Strict Guardrail)
* **Cannot Self-Approve Four-Eyes Requests:** If the Platform Owner submits a critical request (such as deleting a business via `POST /businesses/{id}/delete-request/`), **they CANNOT call `/approvals/{id}/approve/` on their own request**. The system returns `HTTP 403 Forbidden` (`"Four-Eyes Violation: You cannot approve an action that you requested. A different admin must review this."`). A second admin (such as Security Admin) must independently review and approve it.

---

## 2. Role: `SECURITY_ADMIN` (Chief Security & Access Officer)

* **Who this is:** Chief Information Security Officer (CISO), Cyber Security Officer, Compliance Lead.
* **Summary:** In charge of internal employee security, access control, audit trail forensics, session force-killing, alert triage, and acting as the primary approving judge for Four-Eyes critical requests.

### ✅ APIs In Their Hand (36 APIs across 8 Modules)

| Module | Method | Endpoint URL | API Name | What It Does (Functionality) |
|---|:---:|---|---|---|
| **Auth** | `POST` | `/auth/login/` | Admin Login | Normal login. |
| | `POST` | `/auth/refresh/` | Refresh Access Token | Refreshes session tokens. |
| | `POST` | `/auth/mfa/verify/` | Verify MFA Code | Submits OTP code. |
| | `GET` | `/auth/mfa/setup/` | Setup MFA Secret | Sets up personal TOTP authenticator. |
| | `POST` | `/auth/mfa/enable/` | Enable MFA | Activates TOTP MFA protection. |
| | `POST` | `/auth/mfa/disable/` | Disable MFA | Disables MFA with password check. |
| | `POST` | `/auth/logout/` | Admin Logout | Logs out. |
| | `GET` | `/auth/me/` | Current Profile | Views own profile and permissions. |
| | `GET` | `/auth/sessions/` | List All Sessions | **Can view all active sessions across all admins company-wide.** |
| | `POST` | `/auth/sessions/{id}/terminate/` | Force-Kill Session | **Can terminate ANY admin's session on any device.** |
| **Dashboard** | `GET` | `/overview/stats/` | Platform Key Metrics | Read-only platform KPIs. |
| | `GET` | `/overview/industry-stats/` | Industry Breakdown | Read-only vertical stats. |
| | `GET` | `/overview/activity-feed/` | Live Activity Feed | Monitors latest 20 security events in real-time. |
| **Stores** | `GET` | `/businesses/` | Search Businesses | Searches stores to investigate fraud or compliance. |
| | `GET` | `/businesses/{id}/` | Business Detail | Inspects store profile, locations, and owners. |
| **Users** | `GET` | `/users/` | Search All Users | Searches users across stores for account audits. |
| | `GET` | `/users/{id}/` | User Profile | Inspects user security details and account status. |
| | `GET` | `/users/{id}/memberships/` | User Store Memberships | Views which stores a user belongs to. |
| **RBAC** | `GET` | `/rbac/admins/` | List Super Admins | Lists all internal admin accounts. |
| | `POST` | `/rbac/admins/invite/` | Invite New Admin | **Invites new admin staff and sets their initial role.** |
| | `GET` | `/rbac/roles/` | List Roles Catalog | Views all role definitions. |
| | `GET` | `/rbac/permissions/` | Permission Catalog | Inspects the full system permission matrix. |
| | `POST` | `/rbac/admins/{id}/assign-role/`| Assign Role | **Promotes or demotes other admins' roles.** |
| | `POST` | `/rbac/admins/{id}/revoke-role/` | Revoke Role | **Downgrades any admin to Read-Only Admin.** |
| **Audit** | `GET` | `/audit/logs/` | Query Audit Logs | **Full search of append-only audit trail.** |
| | `GET` | `/audit/logs/{id}/` | View Audit State Diff | **Inspects before vs. after JSON diffs and IPs.** |
| | `GET` | `/audit/retention-policies/`| View Retention Rules | Inspects CGST and security retention schedules. |
| **Approvals** | `GET` | `/approvals/` | List Pending Approvals | Views critical actions waiting for review. |
| | `GET` | `/approvals/{id}/` | View Approval Detail | Inspects justification and payload. |
| | `POST` | `/approvals/{id}/approve/` | Approve Request | **Authorizes high-risk actions requested by others.** |
| | `POST` | `/approvals/{id}/reject/` | Reject Request | **Denies high-risk actions with reason.** |
| **Alerts** | `GET` | `/alerts/` | List Active Alerts | Views security and infrastructure warnings. |
| | `POST` | `/alerts/{id}/acknowledge/` | Acknowledge Alert | Acknowledges security alerts. |
| | `POST` | `/alerts/{id}/resolve/` | Resolve Alert | Closes resolved alerts. |
| | `POST` | `/alerts/{id}/suppress/` | Suppress Alert | Mutes recurring false alarms. |
| **Analytics** | `GET` | `/analytics/usage/` | Usage Analytics | Read-only platform usage stats. |

### 🚫 What is NOT in their hand (22 Locked APIs & Boundaries)

1. **Store Operations are LOCKED:**
   * ❌ Cannot suspend stores (`POST /businesses/{id}/suspend/` — Forbidden)
   * ❌ Cannot activate stores (`POST /businesses/{id}/activate/` — Forbidden)
   * ❌ Cannot archive stores (`POST /businesses/{id}/archive/` — Forbidden)
   * ❌ Cannot change store feature flags (`PATCH /businesses/{id}/features/` — Forbidden)
   * ❌ Cannot request business deletion (`POST /businesses/{id}/delete-request/` — Forbidden)
2. **Store User Modification is LOCKED:**
   * ❌ Cannot deactivate store users (`POST /users/{id}/deactivate/` — Forbidden)
   * ❌ Cannot reactivate store users (`POST /users/{id}/activate/` — Forbidden)
3. **Infrastructure & Outage Management is LOCKED:**
   * ❌ Cannot check health probes (`GET /operations/health/` — Forbidden)
   * ❌ Cannot list or declare incidents (`POST /operations/incidents/create/` — Forbidden)
   * ❌ Cannot update incident timelines (`POST /operations/incidents/{id}/update/` — Forbidden)
   * ❌ Cannot schedule maintenance downtime (`POST /operations/maintenance/schedule/` — Forbidden)
4. **SaaS Pricing & Subscriptions are LOCKED:**
   * ❌ Cannot view or edit pricing plans (`POST /plans/save/` — Forbidden)
   * ❌ Cannot assign plans or extend customer trials (`POST /subscriptions/assign/` — Forbidden)
5. **Data Export Downloads are LOCKED:**
   * ❌ Cannot request or download customer database exports (`GET /exports/{id}/download/` — Forbidden)

---

## 3. Role: `OPERATIONS_ADMIN` (SRE & Store Operations Manager)

* **Who this is:** Site Reliability Engineer (SRE), DevOps Engineer, Technical Operations Lead.
* **Summary:** In charge of server uptime, subsystem health probes, live incident war rooms, scheduled maintenance downtime, alert resolution, and suspending delinquent or non-compliant merchant stores.

### ✅ APIs In Their Hand (31 APIs across 6 Modules)

| Module | Method | Endpoint URL | API Name | What It Does (Functionality) |
|---|:---:|---|---|---|
| **Auth** | `POST` | `/auth/login/` | Admin Login | Normal login. |
| | `POST` | `/auth/refresh/` | Refresh Access Token | Refreshes session tokens. |
| | `POST` | `/auth/mfa/verify/` | Verify MFA Code | Submits OTP code. |
| | `GET` | `/auth/mfa/setup/` | Setup MFA Secret | Sets up personal TOTP authenticator. |
| | `POST` | `/auth/mfa/enable/` | Enable MFA | Activates TOTP MFA protection. |
| | `POST` | `/auth/mfa/disable/` | Disable MFA | Disables MFA with password check. |
| | `POST` | `/auth/logout/` | Admin Logout | Logs out. |
| | `GET` | `/auth/me/` | Current Profile | Views own profile. |
| | `GET` | `/auth/sessions/` | List Own Sessions | Views own active device logins only. |
| | `POST` | `/auth/sessions/{id}/terminate/` | Kill Own Session | Kills own device session. |
| **Dashboard** | `GET` | `/overview/stats/` | Platform Key Metrics | Read-only platform KPIs. |
| | `GET` | `/overview/industry-stats/` | Industry Breakdown | Read-only vertical stats. |
| | `GET` | `/overview/activity-feed/` | Live Activity Feed | Monitors live system events. |
| **Stores** | `GET` | `/businesses/` | Search Businesses | Searches store list. |
| | `GET` | `/businesses/{id}/` | Business Detail | Inspects store profile. |
| | `POST` | `/businesses/{id}/suspend/` | Suspend Store | **Suspends a store for non-payment or compliance breach.** |
| | `POST` | `/businesses/{id}/activate/` | Reactivate Store | **Restores suspended store to active.** |
| **Operations**| `GET` | `/operations/health/` | Subsystem Health Probes | **Checks live response times of Postgres, Redis, Storage.** |
| | `GET` | `/operations/incidents/` | List Incidents | Views outage history. |
| | `POST` | `/operations/incidents/create/` | Declare Incident | **Declares a platform outage (SEV1–SEV4).** |
| | `POST` | `/operations/incidents/{id}/update/`| Post Incident Update | **Updates outage timeline or marks resolved.** |
| | `GET` | `/operations/maintenance/` | List Maintenance Windows| Views scheduled downtime. |
| | `POST` | `/operations/maintenance/schedule/`| Schedule Maintenance | **Schedules downtime and sends broadcast banner to POS.** |
| **Alerts** | `GET` | `/alerts/` | List Active Alerts | Monitors infrastructure alerts. |
| | `POST` | `/alerts/{id}/acknowledge/` | Acknowledge Alert | Takes ownership of alerts. |
| | `POST` | `/alerts/{id}/resolve/` | Resolve Alert | Resolves alerts. |
| | `POST` | `/alerts/{id}/suppress/` | Suppress Alert | Mutes recurring alerts. |
| **Audit** | `GET` | `/audit/logs/` | Query Audit Logs | Inspects audit trail. |
| | `GET` | `/audit/logs/{id}/` | View Audit State Diff | Inspects state diffs of ops actions. |
| | `GET` | `/audit/retention-policies/`| View Retention Rules | Inspects data retention rules. |
| **Analytics** | `GET` | `/analytics/usage/` | Usage Analytics | Views system usage metrics. |

### 🚫 What is NOT in their hand (27 Locked APIs & Boundaries)

1. **Store Configuration & Deletion are LOCKED:**
   * ❌ Cannot change store feature flags like batch tracking (`PATCH /businesses/{id}/features/` — Forbidden)
   * ❌ Cannot archive closed stores (`POST /businesses/{id}/archive/` — Forbidden)
   * ❌ Cannot request business deletion (`POST /businesses/{id}/delete-request/` — Forbidden)
2. **User Management is COMPLETELY LOCKED:**
   * ❌ Cannot search global user directory (`GET /users/` — Forbidden)
   * ❌ Cannot inspect user profiles or store memberships (`GET /users/{id}/` — Forbidden)
   * ❌ Cannot deactivate or reactivate users (`POST /users/{id}/deactivate/` — Forbidden)
3. **Internal Security & RBAC are LOCKED:**
   * ❌ Cannot view other admins (`GET /rbac/admins/` — Forbidden)
   * ❌ Cannot invite admins or modify roles (`POST /rbac/admins/invite/` — Forbidden)
   * ❌ Cannot terminate other admins' sessions (`POST /auth/sessions/{id}/terminate/` on others — Forbidden)
4. **Four-Eyes Approval Decisions are LOCKED:**
   * ❌ Cannot approve or reject high-risk actions (`POST /approvals/{id}/approve/` — Forbidden)
5. **Billing & Subscriptions are LOCKED:**
   * ❌ Cannot create or edit SaaS plans (`POST /plans/save/` — Forbidden)
   * ❌ Cannot assign subscriptions or extend trials (`POST /subscriptions/assign/` — Forbidden)
6. **Data Exports are LOCKED:**
   * ❌ Cannot request or download database exports (`POST /exports/request/` — Forbidden)

---

## 4. Role: `SUPPORT_ADMIN` (Customer Helpdesk Specialist)

* **Who this is:** Level-2 / Level-3 Customer Support Agent, Helpdesk Specialist.
* **Summary:** Has strict read-only access to investigate merchant support tickets, check store setups, inspect who made changes via audit logs, and search users without any ability to alter production records.

### ✅ APIs In Their Hand (22 APIs — All Strictly Read-Only)

| Module | Method | Endpoint URL | API Name | What It Does (Functionality) |
|---|:---:|---|---|---|
| **Auth** | `POST` | `/auth/login/` | Admin Login | Normal login. |
| | `POST` | `/auth/refresh/` | Refresh Access Token | Refreshes session tokens. |
| | `POST` | `/auth/mfa/verify/` | Verify MFA Code | Submits OTP code. |
| | `GET` | `/auth/mfa/setup/` | Setup MFA Secret | Sets up personal TOTP authenticator. |
| | `POST` | `/auth/mfa/enable/` | Enable MFA | Activates TOTP MFA protection. |
| | `POST` | `/auth/mfa/disable/` | Disable MFA | Disables MFA with password check. |
| | `POST` | `/auth/logout/` | Admin Logout | Logs out. |
| | `GET` | `/auth/me/` | Current Profile | Views own profile. |
| | `GET` | `/auth/sessions/` | List Own Sessions | Views own device logins only. |
| | `POST` | `/auth/sessions/{id}/terminate/` | Kill Own Session | Kills own device session. |
| **Dashboard** | `GET` | `/overview/stats/` | Platform Key Metrics | Read-only platform KPIs. |
| | `GET` | `/overview/industry-stats/` | Industry Breakdown | Read-only vertical stats. |
| | `GET` | `/overview/activity-feed/` | Live Activity Feed | Views recent events to spot broad issues. |
| **Stores** | `GET` | `/businesses/` | Search Businesses | Searches merchant stores to locate tickets. |
| | `GET` | `/businesses/{id}/` | Business Detail | Inspects store locations, staff, active features. |
| **Users** | `GET` | `/users/` | Search All Users | Searches users by name/phone/email to help customers. |
| | `GET` | `/users/{id}/` | User Profile | Inspects user account details. |
| | `GET` | `/users/{id}/memberships/` | User Store Memberships | Views which stores a user belongs to. |
| **Audit** | `GET` | `/audit/logs/` | Query Audit Logs | Investigates historical changes made to stores. |
| | `GET` | `/audit/logs/{id}/` | View Audit State Diff | Inspects before vs after diffs to resolve disputes. |
| | `GET` | `/audit/retention-policies/`| View Retention Rules | Views data retention policies. |
| **Alerts** | `GET` | `/alerts/` | List Active Alerts | Checks if platform issues are affecting users. |

### 🚫 What is NOT in their hand (36 Locked APIs — ZERO Write Access)

* **CANNOT MODIFY ANY RECORD IN THE SYSTEM (Zero Write Access):**
  * ❌ Cannot suspend or activate stores (`POST /businesses/{id}/suspend/` — Forbidden)
  * ❌ Cannot archive stores or toggle features (`PATCH /businesses/{id}/features/` — Forbidden)
  * ❌ Cannot delete stores (`POST /businesses/{id}/delete-request/` — Forbidden)
  * ❌ Cannot deactivate or reactivate users (`POST /users/{id}/deactivate/` — Forbidden)
  * ❌ Cannot manage admins or assign roles (`POST /rbac/admins/invite/` — Forbidden)
  * ❌ Cannot terminate other admins' sessions (`POST /auth/sessions/{id}/terminate/` on others — Forbidden)
  * ❌ Cannot approve or reject Four-Eyes requests (`POST /approvals/{id}/approve/` — Forbidden)
  * ❌ Cannot declare incidents or schedule maintenance (`POST /operations/incidents/create/` — Forbidden)
  * ❌ Cannot acknowledge, resolve, or suppress alerts (`POST /alerts/{id}/acknowledge/` — Forbidden)
  * ❌ Cannot touch plans, subscriptions, or trials (`POST /plans/save/` — Forbidden)
  * ❌ Cannot request or download data exports (`POST /exports/request/` — Forbidden)

---

## 5. Role: `FINANCE_ADMIN` (Billing & Subscription Manager)

* **Who this is:** Billing Specialist, Accounts Receivable Lead, Finance Controller.
* **Summary:** In charge of SaaS pricing plans, store subscription assignments, payment statuses, and granting trial period extensions with documented justification.

### ✅ APIs In Their Hand (23 APIs across 6 Modules)

| Module | Method | Endpoint URL | API Name | What It Does (Functionality) |
|---|:---:|---|---|---|
| **Auth** | `POST` | `/auth/login/` | Admin Login | Normal login. |
| | `POST` | `/auth/refresh/` | Refresh Access Token | Refreshes session tokens. |
| | `POST` | `/auth/mfa/verify/` | Verify MFA Code | Submits OTP code. |
| | `GET` | `/auth/mfa/setup/` | Setup MFA Secret | Sets up personal TOTP authenticator. |
| | `POST` | `/auth/mfa/enable/` | Enable MFA | Activates TOTP MFA protection. |
| | `POST` | `/auth/mfa/disable/` | Disable MFA | Disables MFA with password check. |
| | `POST` | `/auth/logout/` | Admin Logout | Logs out. |
| | `GET` | `/auth/me/` | Current Profile | Views own profile. |
| | `GET` | `/auth/sessions/` | List Own Sessions | Views own device logins only. |
| | `POST` | `/auth/sessions/{id}/terminate/` | Kill Own Session | Kills own device session. |
| **Dashboard** | `GET` | `/overview/stats/` | Platform Key Metrics | Views platform GMV and store counts. |
| | `GET` | `/overview/industry-stats/` | Industry Breakdown | Views revenue by industry. |
| | `GET` | `/overview/activity-feed/` | Live Activity Feed | Views recent events. |
| **Stores** | `GET` | `/businesses/` | Search Businesses | Searches businesses to check billing profiles. |
| | `GET` | `/businesses/{id}/` | Business Detail | Inspects business GSTIN and billing info. |
| **SaaS Plans** | `GET` | `/plans/` | List SaaS Plans | Views all pricing tiers and subscriber counts. |
| | `POST` | `/plans/save/` | Create or Update Plan | **Creates/edits plan prices, billing intervals, limits.** |
| **Subscriptions**| `GET` | `/subscriptions/` | List Subscriptions | Views all store subscriptions and statuses. |
| | `POST` | `/subscriptions/assign/` | Assign Subscription | **Assigns a SaaS plan or changes subscription status.** |
| | `POST` | `/subscriptions/{id}/extend-trial/`| Extend Trial Days | **Grants extra trial days to prospective clients.** |
| **Promo Coupons**| `GET` | `/coupons/` | List Promo Coupons | Views all promo discount coupons and redemption stats. |
| | `POST` | `/coupons/` | Create Promo Coupon | **Creates new percentage or flat discount promo coupon.** |
| | `GET` / `PATCH` / `DELETE` | `/coupons/{id}/` | Manage Coupon | **Retrieves, modifies discounts, or deactivates promo coupon.** |
| **Analytics** | `GET` | `/analytics/usage/` | Usage Analytics | Views platform-wide resource utilization. |
| **Exports** | `GET` | `/exports/` | List Export Requests | Read-only view of export logs. |
| | `GET` | `/exports/{id}/status/` | Check Export Status | Checks export progress. |

### 🚫 What is NOT in their hand (35 Locked APIs & Boundaries)

1. **Store Operational Actions are LOCKED:**
   * ❌ Cannot suspend or activate stores (`POST /businesses/{id}/suspend/` — Forbidden; must request Operations Admin)
   * ❌ Cannot change store feature flags (`PATCH /businesses/{id}/features/` — Forbidden)
   * ❌ Cannot archive or delete stores (`POST /businesses/{id}/archive/` — Forbidden)
2. **User Management is COMPLETELY LOCKED:**
   * ❌ Cannot search global user directory (`GET /users/` — Forbidden)
   * ❌ Cannot deactivate or reactivate users (`POST /users/{id}/deactivate/` — Forbidden)
3. **Internal Security & RBAC are LOCKED:**
   * ❌ Cannot invite admins or assign roles (`POST /rbac/admins/invite/` — Forbidden)
   * ❌ Cannot terminate other admins' sessions (`POST /auth/sessions/{id}/terminate/` — Forbidden)
4. **Audit Trail & Approvals are LOCKED:**
   * ❌ Cannot view audit logs or state diffs (`GET /audit/logs/` — Forbidden)
   * ❌ Cannot approve Four-Eyes deletion requests (`POST /approvals/{id}/approve/` — Forbidden)
5. **Infrastructure Operations are LOCKED:**
   * ❌ Cannot check health probes or declare incidents (`POST /operations/incidents/create/` — Forbidden)
   * ❌ Cannot schedule maintenance windows (`POST /operations/maintenance/schedule/` — Forbidden)
6. **Data Export Downloads are LOCKED:**
   * ❌ Cannot trigger new exports (`POST /exports/request/` — Forbidden)
   * ❌ Cannot download CSV export files (`GET /exports/{id}/download/` — Forbidden)

---

## 6. Role: `ANALYTICS_ADMIN` (Data Analyst & Platform Economist)

* **Who this is:** Business Intelligence (BI) Analyst, Growth Strategist.
* **Summary:** Analyzes platform growth, industry sales trends, and monitors business/user metrics across the network.

### ✅ APIs In Their Hand (21 APIs across 6 Modules)

| Module | Method | Endpoint URL | API Name | What It Does (Functionality) |
|---|:---:|---|---|---|
| **Auth** | `POST` | `/auth/login/` | Admin Login | Normal login. |
| | `POST` | `/auth/refresh/` | Refresh Access Token | Refreshes session tokens. |
| | `POST` | `/auth/mfa/verify/` | Verify MFA Code | Submits OTP code. |
| | `GET` | `/auth/mfa/setup/` | Setup MFA Secret | Sets up personal TOTP authenticator. |
| | `POST` | `/auth/mfa/enable/` | Enable MFA | Activates TOTP MFA protection. |
| | `POST` | `/auth/mfa/disable/` | Disable MFA | Disables MFA with password check. |
| | `POST` | `/auth/logout/` | Admin Logout | Logs out. |
| | `GET` | `/auth/me/` | Current Profile | Views own profile. |
| | `GET` | `/auth/sessions/` | List Own Sessions | Views own device logins only. |
| | `POST` | `/auth/sessions/{id}/terminate/` | Kill Own Session | Kills own device session. |
| **Dashboard** | `GET` | `/overview/stats/` | Platform Key Metrics | Analyzes platform GMV and store counts. |
| | `GET` | `/overview/industry-stats/` | Industry Breakdown | Compares vertical sales volumes. |
| | `GET` | `/overview/activity-feed/` | Live Activity Feed | Views recent events. |
| **Stores** | `GET` | `/businesses/` | Search Businesses | Searches businesses for market analysis. |
| | `GET` | `/businesses/{id}/` | Business Detail | Inspects store demographics and monthly sales. |
| **Users** | `GET` | `/users/` | Search All Users | Analyzes user registration numbers. |
| | `GET` | `/users/{id}/` | User Profile | Inspects user account details. |
| | `GET` | `/users/{id}/memberships/` | User Store Memberships | Analyzes multi-store user adoption. |
| **Analytics** | `GET` | `/analytics/usage/` | Usage Analytics | Queries product, invoice, and user totals. |
| **Exports** | `GET` | `/exports/` | List Export Requests | Views export logs. |
| | `GET` | `/exports/{id}/status/` | Check Export Status | Checks export progress. |

### 🚫 What is NOT in their hand (37 Locked APIs — ZERO Modification Ability)

* **CANNOT MODIFY ANY DATA OR EXPOSE SENSITIVE CONTROLS:**
  * ❌ Cannot suspend, activate, archive, or delete stores (`POST /businesses/{id}/suspend/` — Forbidden)
  * ❌ Cannot change store feature flags (`PATCH /businesses/{id}/features/` — Forbidden)
  * ❌ Cannot deactivate or reactivate users (`POST /users/{id}/deactivate/` — Forbidden)
  * ❌ Cannot manage admins, roles, or sessions (`POST /rbac/admins/invite/` — Forbidden)
  * ❌ Cannot view audit logs or state diffs (`GET /audit/logs/` — Forbidden)
  * ❌ Cannot approve Four-Eyes requests (`POST /approvals/{id}/approve/` — Forbidden)
  * ❌ Cannot declare incidents or schedule maintenance (`POST /operations/incidents/create/` — Forbidden)
  * ❌ Cannot manage alerts (`POST /alerts/{id}/acknowledge/` — Forbidden)
  * ❌ Cannot create pricing plans or edit subscriptions (`POST /plans/save/` — Forbidden)
  * ❌ Cannot initiate data exports (`POST /exports/request/` — Forbidden)
  * ❌ Cannot directly download export files (`GET /exports/{id}/download/` — Forbidden)

---

## 7. Role: `READ_ONLY_ADMIN` (Auditor & Executive Observer)

* **Who this is:** External Statutory Auditor, Tax Inspector, Legal Observer, Executive Stakeholder.
* **Summary:** Broad observation access across the entire platform to verify statutory compliance (such as CGST Section 36), without any ability to modify data.

### ✅ APIs In Their Hand (28 APIs across 8 Modules — Strict Read-Only)

| Module | Method | Endpoint URL | API Name | What It Does (Functionality) |
|---|:---:|---|---|---|
| **Auth** | `POST` | `/auth/login/` | Admin Login | Normal login. |
| | `POST` | `/auth/refresh/` | Refresh Access Token | Refreshes session tokens. |
| | `POST` | `/auth/mfa/verify/` | Verify MFA Code | Submits OTP code. |
| | `GET` | `/auth/mfa/setup/` | Setup MFA Secret | Sets up personal TOTP authenticator. |
| | `POST` | `/auth/mfa/enable/` | Enable MFA | Activates TOTP MFA protection. |
| | `POST` | `/auth/mfa/disable/` | Disable MFA | Disables MFA with password check. |
| | `POST` | `/auth/logout/` | Admin Logout | Logs out. |
| | `GET` | `/auth/me/` | Current Profile | Views own profile. |
| | `GET` | `/auth/sessions/` | List Own Sessions | Views own device logins only. |
| | `POST` | `/auth/sessions/{id}/terminate/` | Kill Own Session | Kills own device session. |
| **Dashboard** | `GET` | `/overview/stats/` | Platform Key Metrics | Views high-level metrics. |
| | `GET` | `/overview/industry-stats/` | Industry Breakdown | Views industry stats. |
| | `GET` | `/overview/activity-feed/` | Live Activity Feed | Views recent events. |
| **Stores** | `GET` | `/businesses/` | Search Businesses | Searches businesses for audit sampling. |
| | `GET` | `/businesses/{id}/` | Business Detail | Inspects business details. |
| **Users** | `GET` | `/users/` | Search All Users | Searches users for audit sampling. |
| | `GET` | `/users/{id}/` | User Profile | Inspects user details. |
| | `GET` | `/users/{id}/memberships/` | User Store Memberships | Inspects store memberships. |
| **Audit** | `GET` | `/audit/logs/` | Query Audit Logs | **Audits immutable ledger of platform actions.** |
| | `GET` | `/audit/logs/{id}/` | View Audit State Diff | **Inspects state diffs for compliance verification.** |
| | `GET` | `/audit/retention-policies/`| View Retention Rules | Verifies CGST Act 6-year retention policies. |
| **Operations**| `GET` | `/operations/health/` | Subsystem Health Probes | Checks system health status. |
| | `GET` | `/operations/incidents/` | List Incidents | Views outage history. |
| | `GET` | `/operations/maintenance/` | List Maintenance Windows| Views maintenance schedules. |
| **Alerts** | `GET` | `/alerts/` | List Active Alerts | Views active warnings. |
| **SaaS Plans** | `GET` | `/plans/` | List SaaS Plans | Views pricing tiers. |
| | `GET` | `/subscriptions/` | List Subscriptions | Views store subscription records. |
| **Analytics** | `GET` | `/analytics/usage/` | Usage Analytics | Views platform usage metrics. |

### 🚫 What is NOT in their hand (30 Locked APIs — ZERO Write Access)

* **EVERY SINGLE WRITE ENDPOINT IS STRICTLY BLOCKED:**
  * ❌ Zero write access to businesses, feature flags, or suspensions.
  * ❌ Zero write access to users.
  * ❌ Zero write access to admin invitations or role assignments.
  * ❌ Zero ability to approve or reject Four-Eyes requests.
  * ❌ Zero ability to declare outages or schedule maintenance.
  * ❌ Zero ability to acknowledge, resolve, or suppress alerts.
  * ❌ Zero ability to create plans, assign subscriptions, or extend trials.
  * ❌ Zero ability to initiate or download data exports.

---

## 8. Master Quick-Reference Table

This table summarizes access levels across major operational areas for each role:

| Operational Area / Capability | `PLATFORM_OWNER` | `SECURITY_ADMIN` | `OPERATIONS_ADMIN` | `SUPPORT_ADMIN` | `FINANCE_ADMIN` | `ANALYTICS_ADMIN` | `READ_ONLY_ADMIN` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. Overview & Metrics Dashboard** | Full | Read Only | Read Only | Read Only | Read Only | Read Only | Read Only |
| **2. Store Directory & Inspection** | Full | Read Only | Read Only | Read Only | Read Only | Read Only | Read Only |
| **3. Store Suspension & Activation** | **Full** | ❌ Blocked | **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked |
| **4. Feature Flag Module Overrides** | **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked |
| **5. Store Archival & Delete Queue**| **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked |
| **6. Global User Directory Search** | Full | Read Only | ❌ Blocked | Read Only | ❌ Blocked | Read Only | Read Only |
| **7. User Deactivation Platform-Wide**| **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked |
| **8. Admin Sessions (All Admins)** | **Full** | **Full** | ❌ Own Only | ❌ Own Only | ❌ Own Only | ❌ Own Only | ❌ Own Only |
| **9. Force-Kill Any Device Session** | **Full** | **Full** | ❌ Own Only | ❌ Own Only | ❌ Own Only | ❌ Own Only | ❌ Own Only |
| **10. Invite Admins & Assign Roles** | **Full** | **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked |
| **11. Four-Eyes Approval Decisions** | **Full** *(Not self)*| **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked |
| **12. Audit Trail & State Diffs** | Full | **Full** | Read Only | Read Only | ❌ Blocked | ❌ Blocked | Read Only |
| **13. Incidents & Health Probes** | Full | ❌ Blocked | **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | Read Only |
| **14. Scheduled Maintenance Downtime**| Full | ❌ Blocked | **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | Read Only |
| **15. Alert Center (Acknowledge/Resolve)**| Full | **Full** | **Full** | Read Only | ❌ Blocked | ❌ Blocked | Read Only |
| **16. SaaS Plans & Pricing Tiers** | Full | ❌ Blocked | ❌ Blocked | ❌ Blocked | **Full** | ❌ Blocked | Read Only |
| **17. Subscriptions & Trial Extensions**| Full | ❌ Blocked | ❌ Blocked | ❌ Blocked | **Full** | ❌ Blocked | Read Only |
| **18. Data Export Management** | **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | Read Only | Read Only | ❌ Blocked |
| **19. Secure Export Downloads (CSV)**| **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked |

---

## 9. Endpoint-Level Master Authorization Matrix

Complete endpoint-by-endpoint capability mapping across all **58 APIs**:

> **Legend:**  
> * ✅ = Fully Authorized  
> * ❌ = Strictly Forbidden (`HTTP 403 Forbidden`)  
> * 🔒 = Dual-Control Guardrail (Cannot self-approve)  
> * 👤 = Scoped to own admin account / session only  
> * 🌐 = Company-wide session scope

| # | Endpoint URL | Method | Module | Required Perm | `OWNER` | `SECURITY` | `OPS` | `SUPPORT` | `FINANCE` | `ANALYTICS` | `READ_ONLY` |
|:---:|---|:---:|---|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| 1 | `/auth/login/` | `POST` | Auth | Public | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 2 | `/auth/refresh/` | `POST` | Auth | Public (Token) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 3 | `/auth/mfa/verify/` | `POST` | Auth | Public (Challenge) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 4 | `/auth/mfa/setup/` | `GET` | Auth | Authenticated | 👤 | 👤 | 👤 | 👤 | 👤 | 👤 | 👤 |
| 5 | `/auth/mfa/enable/` | `POST` | Auth | Authenticated | 👤 | 👤 | 👤 | 👤 | 👤 | 👤 | 👤 |
| 6 | `/auth/mfa/disable/` | `POST` | Auth | Authenticated | 👤 | 👤 | 👤 | 👤 | 👤 | 👤 | 👤 |
| 7 | `/auth/logout/` | `POST` | Auth | Authenticated | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 8 | `/auth/me/` | `GET` | Auth | Authenticated | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 9 | `/auth/sessions/` | `GET` | Auth | Authenticated | 🌐 | 🌐 | 👤 | 👤 | 👤 | 👤 | 👤 |
| 10 | `/auth/sessions/{id}/terminate/`| `POST` | Auth | Authenticated | 🌐 | 🌐 | 👤 | 👤 | 👤 | 👤 | 👤 |
| 11 | `/overview/stats/` | `GET` | Dashboard | `dashboard.read` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 12 | `/overview/industry-stats/` | `GET` | Dashboard | `dashboard.read` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 13 | `/overview/activity-feed/` | `GET` | Dashboard | `dashboard.read` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 14 | `/businesses/` | `GET` | Stores | `business.read` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 15 | `/businesses/{id}/` | `GET` | Stores | `business.read` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 16 | `/businesses/{id}/suspend/` | `POST` | Stores | `business.suspend`| ✅ | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ |
| 17 | `/businesses/{id}/activate/`| `POST` | Stores | `business.activate`| ✅ | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ |
| 18 | `/businesses/{id}/archive/` | `POST` | Stores | `business.archive`| ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 19 | `/businesses/{id}/features/`| `PATCH`| Stores | `business.features`| ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 20 | `/businesses/{id}/delete-request/`| `POST`| Stores | `business.delete` | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 21 | `/users/` | `GET` | Users | `user.read` | ✅ | ✅ | ❌ | ✅ | ❌ | ✅ | ✅ |
| 22 | `/users/{id}/` | `GET` | Users | `user.read` | ✅ | ✅ | ❌ | ✅ | ❌ | ✅ | ✅ |
| 23 | `/users/{id}/memberships/` | `GET` | Users | `user.read` | ✅ | ✅ | ❌ | ✅ | ❌ | ✅ | ✅ |
| 24 | `/users/{id}/deactivate/` | `POST` | Users | `user.deactivate` | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 25 | `/users/{id}/activate/` | `POST` | Users | `user.activate` | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 26 | `/rbac/admins/` | `GET` | RBAC | `admin.read` | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 27 | `/rbac/admins/invite/` | `POST` | RBAC | `admin.invite` | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 28 | `/rbac/roles/` | `GET` | RBAC | `rbac.read` | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 29 | `/rbac/permissions/` | `GET` | RBAC | `rbac.read` | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 30 | `/rbac/admins/{id}/assign-role/`| `POST`| RBAC | `rbac.manage` | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 31 | `/rbac/admins/{id}/revoke-role/`| `POST`| RBAC | `rbac.manage` | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 32 | `/audit/logs/` | `GET` | Audit | `audit.read` | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ |
| 33 | `/audit/logs/{id}/` | `GET` | Audit | `audit.read` | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ |
| 34 | `/audit/retention-policies/`| `GET`| Audit | `audit.read` | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ |
| 35 | `/approvals/` | `GET` | Approvals | `approval.read` | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 36 | `/approvals/{id}/` | `GET` | Approvals | `approval.read` | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 37 | `/approvals/{id}/approve/` | `POST` | Approvals | `approval.decide` | 🔒 | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 38 | `/approvals/{id}/reject/` | `POST` | Approvals | `approval.decide` | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 39 | `/operations/health/` | `GET` | Operations | `operations.read` | ✅ | ❌ | ✅ | ❌ | ❌ | ❌ | ✅ |
| 40 | `/operations/incidents/` | `GET` | Operations | `operations.read` | ✅ | ❌ | ✅ | ❌ | ❌ | ❌ | ✅ |
| 41 | `/operations/incidents/create/`| `POST`| Operations | `operations.manage`| ✅ | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ |
| 42 | `/operations/incidents/{id}/update/`| `POST`| Operations | `operations.manage`| ✅ | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ |
| 43 | `/operations/maintenance/` | `GET` | Operations | `operations.read` | ✅ | ❌ | ✅ | ❌ | ❌ | ❌ | ✅ |
| 44 | `/operations/maintenance/schedule/`| `POST`| Operations | `operations.manage`| ✅ | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ |
| 45 | `/alerts/` | `GET` | Alerts | `alerts.read` | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ |
| 46 | `/alerts/{id}/acknowledge/`| `POST`| Alerts | `alerts.manage` | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| 47 | `/alerts/{id}/resolve/` | `POST` | Alerts | `alerts.manage` | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| 48 | `/alerts/{id}/suppress/` | `POST` | Alerts | `alerts.manage` | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| 49 | `/exports/request/` | `POST` | Exports | `exports.request` | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 50 | `/exports/` | `GET` | Exports | `exports.read` | ✅ | ❌ | ❌ | ❌ | ✅ | ✅ | ❌ |
| 51 | `/exports/{id}/status/` | `GET` | Exports | `exports.read` | ✅ | ❌ | ❌ | ❌ | ✅ | ✅ | ❌ |
| 52 | `/exports/{id}/download/` | `GET` | Exports | `exports.download`| ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| 53 | `/plans/` | `GET` | Plans | `plans.read` | ✅ | ❌ | ❌ | ❌ | ✅ | ❌ | ✅ |
| 54 | `/plans/save/` | `POST` | Plans | `plans.manage` | ✅ | ❌ | ❌ | ❌ | ✅ | ❌ | ❌ |
| 55 | `/subscriptions/` | `GET` | Subscriptions | `subscriptions.read` | ✅ | ❌ | ❌ | ❌ | ✅ | ❌ | ✅ |
| 56 | `/subscriptions/assign/` | `POST` | Subscriptions | `subscriptions.manage`| ✅ | ❌ | ❌ | ❌ | ✅ | ❌ | ❌ |
| 57 | `/subscriptions/{id}/extend-trial/`| `POST`| Subscriptions | `subscriptions.manage`| ✅ | ❌ | ❌ | ❌ | ✅ | ❌ | ❌ |
| 58 | `/analytics/usage/` | `GET` | Analytics | `analytics.read` | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ |

---

## 10. Summary of API Counts & Coverage

| Role Name | Code Identifier | Accessible APIs | Blocked APIs | Platform Coverage | Primary Role Mandate |
|---|---|:---:|:---:|:---:|---|
| **Platform Owner** | `PLATFORM_OWNER` | **58 / 58** | 0 | 100.0% | Supreme executive authority; dual-control guardrail on self-approval. |
| **Security Admin** | `SECURITY_ADMIN` | **36 / 58** | 22 | 62.1% | Identity security, session kill, RBAC, audit forensics, approval decider. |
| **Operations Admin** | `OPERATIONS_ADMIN` | **31 / 58** | 27 | 53.4% | SRE uptime, health probes, live incidents, maintenance, store suspension. |
| **Support Admin** | `SUPPORT_ADMIN` | **22 / 58** | 36 | 37.9% | Customer issue investigation; read-only access across stores, users, audits. |
| **Finance Admin** | `FINANCE_ADMIN` | **23 / 58** | 35 | 39.7% | SaaS monetization, subscription management, pricing tiers, trial extensions. |
| **Analytics Admin** | `ANALYTICS_ADMIN` | **21 / 58** | 37 | 36.2% | Business intelligence, cross-tenant adoption, usage & industry reporting. |
| **Read-Only Admin** | `READ_ONLY_ADMIN` | **28 / 58** | 30 | 48.3% | External statutory & legal auditing; complete observation with zero writes. |
