# MUNIIM Platform Admin Panel — Role-Based API & Capabilities Matrix

> **Document Purpose:** Clear, role-by-role breakdown of which exact APIs and functionalities are in each role's hands, and which actions are strictly locked / forbidden.  
> **Base URL:** `/api/platform-admin/`  
> **Total Endpoints in System:** 54 APIs across 11 modules

---

## Quick Navigation

1. [Role 1: PLATFORM_OWNER (Platform Owner / Super Boss)](#1-role-platform_owner-platform-owner--super-boss)
2. [Role 2: SECURITY_ADMIN (Chief Security & Access Officer)](#2-role-security_admin-chief-security--access-officer)
3. [Role 3: OPERATIONS_ADMIN (SRE & Store Operations Manager)](#3-role-operations_admin-sre--store-operations-manager)
4. [Role 4: SUPPORT_ADMIN (Customer Helpdesk Specialist)](#4-role-support_admin-customer-helpdesk-specialist)
5. [Role 5: FINANCE_ADMIN (Billing & Subscription Manager)](#5-role-finance_admin-billing--subscription-manager)
6. [Role 6: ANALYTICS_ADMIN (Data Analyst & Platform Economist)](#6-role-analytics_admin-data-analyst--platform-economist)
7. [Role 7: READ_ONLY_ADMIN (Auditor & Executive Observer)](#7-role-read_only_admin-auditor--executive-observer)
8. [Master Quick-Reference Table](#8-master-quick-reference-table)

---

## 1. Role: `PLATFORM_OWNER` (Platform Owner / Super Boss)

* **Who this is:** Founder, CTO, VP of Engineering, Head of Platform.
* **Summary:** Has universal power over the entire system. Can access every endpoint, configure any feature, and manage all accounts.

### ✅ APIs In Their Hand (Full Platform Access)

| # | Method | Endpoint URL | API Name | What It Does (Functionality) |
|---|:---:|---|---|---|
| 1 | `POST` | `/auth/login/` | Admin Login | Authenticates with email and password. |
| 2 | `POST` | `/auth/mfa/verify/` | Verify MFA Code | Submits 6-digit TOTP code to complete login. |
| 3 | `POST` | `/auth/logout/` | Admin Logout | Logs out and invalidates current session. |
| 4 | `GET` | `/auth/me/` | Current Profile | Returns own profile, role, and all permissions. |
| 5 | `GET` | `/auth/sessions/` | List All Sessions | Views active login sessions of **all** admins company-wide. |
| 6 | `POST` | `/auth/sessions/{id}/terminate/` | Force-Kill Session | Kills any active session on any admin's device. |
| 7 | `GET` | `/overview/stats/` | Platform Key Metrics | Views store counts, user counts, and 30-day platform GMV. |
| 8 | `GET` | `/overview/industry-stats/` | Industry Breakdown | Views store count and GMV by vertical (Pharmacy, Retail). |
| 9 | `GET` | `/overview/activity-feed/` | Live Activity Feed | Views the 20 most recent platform audit events. |
| 10 | `GET` | `/businesses/` | Search Businesses | Searches and filters all registered stores across India. |
| 11 | `GET` | `/businesses/{id}/` | Business Detail | Views store profile, locations, staff members, and sales. |
| 12 | `POST` | `/businesses/{id}/suspend/` | Suspend Store | Blocks store staff logins while preserving inventory & invoices. |
| 13 | `POST` | `/businesses/{id}/activate/` | Reactivate Store | Restores a suspended or archived store back to active. |
| 14 | `POST` | `/businesses/{id}/archive/` | Archive Store | Soft-deletes a closed store, preserving records for tax laws. |
| 15 | `PATCH`| `/businesses/{id}/features/` | Override Feature Flags | Enables/disables modules (e.g. batch tracking, prescriptions). |
| 16 | `POST` | `/businesses/{id}/delete-request/`| Request Permanent Delete | Queues a business for compliant tombstoning (Four-Eyes). |
| 17 | `GET` | `/users/` | Search All Users | Searches users across all stores by name, email, or phone. |
| 18 | `GET` | `/users/{id}/` | User Profile | Views user profile details, status, and created date. |
| 19 | `GET` | `/users/{id}/memberships/` | User Store Memberships | Views every store where this user works and their role. |
| 20 | `POST` | `/users/{id}/deactivate/` | Deactivate User | Instantly bans a user account across all stores. |
| 21 | `POST` | `/users/{id}/activate/` | Reactivate User | Restores an inactive user's login access. |
| 22 | `GET` | `/rbac/admins/` | List Super Admins | Lists all platform admin accounts, roles, and MFA status. |
| 23 | `POST` | `/rbac/admins/invite/` | Invite New Admin | Creates/invites a new admin with an assigned role. |
| 24 | `GET` | `/rbac/roles/` | List Roles Catalog | Views all 7 pre-defined platform roles and capabilities. |
| 25 | `GET` | `/rbac/permissions/` | Permission Catalog | Views all permission keys grouped by resource. |
| 26 | `POST` | `/rbac/admins/{id}/assign-role/`| Assign Role | Changes the platform role of an admin (promote/demote). |
| 27 | `POST` | `/rbac/admins/{id}/revoke-role/` | Revoke Role | Demotes an admin back to Read-Only Admin. |
| 28 | `GET` | `/audit/logs/` | Query Audit Logs | Searches the append-only ledger of all platform actions. |
| 29 | `GET` | `/audit/logs/{id}/` | View Audit State Diff | Views exact before vs. after JSON diff of any action. |
| 30 | `GET` | `/audit/retention-policies/`| View Retention Rules | Views CGST 6-year retention and log purge policies. |
| 31 | `GET` | `/approvals/` | List Pending Approvals | Views critical actions waiting for dual-control authorization. |
| 32 | `GET` | `/approvals/{id}/` | View Approval Detail | Inspects request payload and justification. |
| 33 | `POST` | `/approvals/{id}/approve/` | Approve Request | Authorizes and executes a critical action (if not self-requested). |
| 34 | `POST` | `/approvals/{id}/reject/` | Reject Request | Rejects a critical action with mandatory feedback. |
| 35 | `GET` | `/operations/health/` | Subsystem Health Probes | Checks live latency for PostgreSQL, Redis, and Storage. |
| 36 | `GET` | `/operations/incidents/` | List Incidents | Views ongoing and resolved outages (SEV1–SEV4). |
| 37 | `POST` | `/operations/incidents/create/` | Declare Incident | Declares an operational outage with affected services. |
| 38 | `POST` | `/operations/incidents/{id}/update/`| Post Incident Update | Posts timeline message or marks incident resolved. |
| 39 | `GET` | `/operations/maintenance/` | List Maintenance Windows| Views upcoming and historical scheduled downtime. |
| 40 | `POST` | `/operations/maintenance/schedule/`| Schedule Maintenance | Schedules downtime and broadcasts POS banner to stores. |
| 41 | `GET` | `/alerts/` | List Active Alerts | Views system, security, and billing alerts. |
| 42 | `POST` | `/alerts/{id}/acknowledge/` | Acknowledge Alert | Marks an alert as being actively investigated. |
| 43 | `POST` | `/alerts/{id}/resolve/` | Resolve Alert | Closes an alert once the issue is fixed. |
| 44 | `POST` | `/alerts/{id}/suppress/` | Suppress / Mute Alert | Silences recurring alerts with documented reason. |
| 45 | `POST` | `/exports/request/` | Request Data Export | Requests bulk export of stores, users, invoices, etc. |
| 46 | `GET` | `/exports/` | List Export Requests | Views export history, file sizes, and statuses. |
| 47 | `GET` | `/exports/{id}/status/` | Check Export Status | Polls progress of export generation. |
| 48 | `GET` | `/exports/{id}/download/` | Secure Download Export | Streams dynamic CSV file download. |
| 49 | `GET` | `/plans/` | List SaaS Plans | Lists all pricing tiers with subscriber counts. |
| 50 | `POST` | `/plans/save/` | Create or Update Plan | Creates/edits plan prices, limits, and entitlements. |
| 51 | `GET` | `/subscriptions/` | List Subscriptions | Views all store subscriptions and statuses. |
| 52 | `POST` | `/subscriptions/assign/` | Assign Subscription | Assigns or upgrades a store's SaaS tier. |
| 53 | `POST` | `/subscriptions/{id}/extend-trial/`| Extend Trial Days | Grants extra free trial days to a prospective merchant. |
| 54 | `GET` | `/analytics/usage/` | Usage Analytics | Views system-wide counts: total products, invoices, users. |

### 🚫 What is NOT in their hand (Strict Guardrail)
* **Cannot Self-Approve Four-Eyes Requests:** If the Platform Owner submits a critical request (such as deleting a business via `/businesses/{id}/delete-request/`), **they CANNOT call `/approvals/{id}/approve/` on their own request**. The system returns `HTTP 403 Forbidden` ("Four-Eyes Violation: You cannot approve your own request"). A second admin (such as Security Admin) must independently review and approve it.

---

## 2. Role: `SECURITY_ADMIN` (Chief Security & Access Officer)

* **Who this is:** Chief Information Security Officer (CISO), Cyber Security Officer, Compliance Lead.
* **Summary:** In charge of internal employee security, access control, audit trail forensics, session force-killing, and acting as the judge for critical Four-Eyes approvals.

### ✅ APIs In Their Hand (30 APIs)

| Module | Method | Endpoint URL | API Name | What It Does (Functionality) |
|---|:---:|---|---|---|
| **Auth** | `POST` | `/auth/login/` | Admin Login | Normal login. |
| | `POST` | `/auth/mfa/verify/` | Verify MFA Code | Submits OTP code. |
| | `POST` | `/auth/logout/` | Admin Logout | Logs out. |
| | `GET` | `/auth/me/` | Current Profile | Views own profile and permissions. |
| | `GET` | `/auth/sessions/` | List All Sessions | **Can view all active sessions across all admins.** |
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

### 🚫 What is NOT in their hand (Forbidden Actions & Missing APIs)

1. **Store Business Management is LOCKED:**
   * ❌ Cannot suspend stores (`POST /businesses/{id}/suspend/` — Forbidden)
   * ❌ Cannot activate stores (`POST /businesses/{id}/activate/` — Forbidden)
   * ❌ Cannot archive stores (`POST /businesses/{id}/archive/` — Forbidden)
   * ❌ Cannot change store feature flags (`PATCH /businesses/{id}/features/` — Forbidden)
   * ❌ Cannot request business deletion (`POST /businesses/{id}/delete-request/` — Forbidden)
   *(Why: Security admins audit and approve actions; they do not run day-to-day store operations).*
2. **Store User Modification is LOCKED:**
   * ❌ Cannot deactivate store users (`POST /users/{id}/deactivate/` — Forbidden)
   * ❌ Cannot reactivate store users (`POST /users/{id}/activate/` — Forbidden)
3. **Infrastructure & Outage Management is LOCKED:**
   * ❌ Cannot declare server incidents (`POST /operations/incidents/create/` — Forbidden)
   * ❌ Cannot update incident timelines (`POST /operations/incidents/{id}/update/` — Forbidden)
   * ❌ Cannot schedule maintenance downtime (`POST /operations/maintenance/schedule/` — Forbidden)
4. **SaaS Pricing & Subscriptions are LOCKED:**
   * ❌ Cannot create or edit pricing plans (`POST /plans/save/` — Forbidden)
   * ❌ Cannot assign plans to stores (`POST /subscriptions/assign/` — Forbidden)
   * ❌ Cannot extend customer trials (`POST /subscriptions/{id}/extend-trial/` — Forbidden)
5. **Data Export Downloads are LOCKED:**
   * ❌ Cannot download customer database dumps (`GET /exports/{id}/download/` — Forbidden)

---

## 3. Role: `OPERATIONS_ADMIN` (SRE & Store Operations Manager)

* **Who this is:** Site Reliability Engineer (SRE), DevOps Engineer, Technical Operations Lead.
* **Summary:** In charge of server uptime, health probes, live incident war rooms, maintenance downtime scheduling, alert resolution, and suspending delinquent stores.

### ✅ APIs In Their Hand (24 APIs)

| Module | Method | Endpoint URL | API Name | What It Does (Functionality) |
|---|:---:|---|---|---|
| **Auth** | `POST` | `/auth/login/` | Admin Login | Normal login. |
| | `POST` | `/auth/mfa/verify/` | Verify MFA Code | Submits OTP code. |
| | `POST` | `/auth/logout/` | Admin Logout | Logs out. |
| | `GET` | `/auth/me/` | Current Profile | Views own profile. |
| | `GET` | `/auth/sessions/` | List Own Sessions | Views own active device logins only. |
| | `POST` | `/auth/sessions/{id}/terminate/` | Kill Own Session | Kills own device session. |
| **Dashboard** | `GET` | `/overview/stats/` | Platform Key Metrics | Read-only platform KPIs. |
| | `GET` | `/overview/industry-stats/` | Industry Breakdown | Read-only vertical stats. |
| | `GET` | `/overview/activity-feed/` | Live Activity Feed | Monitors live system events. |
| **Stores** | `GET` | `/businesses/` | Search Businesses | Searches store list. |
| | `GET` | `/businesses/{id}/` | Business Detail | Inspects store profile. |
| | `POST` | `/businesses/{id}/suspend/` | Suspend Store | **Suspends a store for non-payment or violations.** |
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
| **Analytics** | `GET` | `/analytics/usage/` | Usage Analytics | Views system usage metrics. |

### 🚫 What is NOT in their hand (Forbidden Actions & Missing APIs)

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
   * ❌ Cannot invite admins (`POST /rbac/admins/invite/` — Forbidden)
   * ❌ Cannot assign or revoke roles (`POST /rbac/admins/{id}/assign-role/` — Forbidden)
   * ❌ Cannot terminate other admins' sessions (`POST /auth/sessions/{id}/terminate/` on others — Forbidden)
4. **Four-Eyes Approval Decisions are LOCKED:**
   * ❌ Cannot approve high-risk actions (`POST /approvals/{id}/approve/` — Forbidden)
   * ❌ Cannot reject high-risk actions (`POST /approvals/{id}/reject/` — Forbidden)
5. **Billing & Subscriptions are LOCKED:**
   * ❌ Cannot create or edit SaaS plans (`POST /plans/save/` — Forbidden)
   * ❌ Cannot assign subscriptions or extend trials (`POST /subscriptions/assign/` — Forbidden)
6. **Data Exports are LOCKED:**
   * ❌ Cannot request or download database exports (`POST /exports/request/` — Forbidden)

---

## 4. Role: `SUPPORT_ADMIN` (Customer Helpdesk Specialist)

* **Who this is:** Level-2 / Level-3 Customer Support Agent, Helpdesk Specialist.
* **Summary:** Has strict read-only access to investigate merchant support tickets, check store setups, inspect who made changes via audit logs, and search users.

### ✅ APIs In Their Hand (15 APIs — All Strictly Read-Only)

| Module | Method | Endpoint URL | API Name | What It Does (Functionality) |
|---|:---:|---|---|---|
| **Auth** | `POST` | `/auth/login/` | Admin Login | Normal login. |
| | `POST` | `/auth/mfa/verify/` | Verify MFA Code | Submits OTP code. |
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
| **Alerts** | `GET` | `/alerts/` | List Active Alerts | Checks if platform issues are affecting users. |

### 🚫 What is NOT in their hand (ZERO Write Access)

* **CANNOT MODIFY ANY RECORD IN THE SYSTEM (Zero Write Access):**
  * ❌ Cannot suspend or activate stores (`POST /businesses/{id}/suspend/` — Forbidden)
  * ❌ Cannot archive stores (`POST /businesses/{id}/archive/` — Forbidden)
  * ❌ Cannot change store feature flags (`PATCH /businesses/{id}/features/` — Forbidden)
  * ❌ Cannot delete stores (`POST /businesses/{id}/delete-request/` — Forbidden)
  * ❌ Cannot deactivate or reactivate users (`POST /users/{id}/deactivate/` — Forbidden)
  * ❌ Cannot manage admins or assign roles (`POST /rbac/admins/invite/` — Forbidden)
  * ❌ Cannot terminate other admins' sessions (`POST /auth/sessions/{id}/terminate/` on others — Forbidden)
  * ❌ Cannot approve or reject Four-Eyes requests (`POST /approvals/{id}/approve/` — Forbidden)
  * ❌ Cannot declare incidents or schedule maintenance (`POST /operations/incidents/create/` — Forbidden)
  * ❌ Cannot acknowledge or resolve alerts (`POST /alerts/{id}/acknowledge/` — Forbidden)
  * ❌ Cannot touch plans, subscriptions, or trials (`POST /plans/save/` — Forbidden)
  * ❌ Cannot request or download data exports (`POST /exports/request/` — Forbidden)

---

## 5. Role: `FINANCE_ADMIN` (Billing & Subscription Manager)

* **Who this is:** Billing Specialist, Accounts Receivable Lead, Finance Controller.
* **Summary:** In charge of SaaS pricing plans, store subscription assignments, payment statuses, and granting trial period extensions.

### ✅ APIs In Their Hand (17 APIs)

| Module | Method | Endpoint URL | API Name | What It Does (Functionality) |
|---|:---:|---|---|---|
| **Auth** | `POST` | `/auth/login/` | Admin Login | Normal login. |
| | `POST` | `/auth/mfa/verify/` | Verify MFA Code | Submits OTP code. |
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
| **Analytics** | `GET` | `/analytics/usage/` | Usage Analytics | Views platform-wide resource utilization. |
| **Exports** | `GET` | `/exports/` | List Export Requests | Read-only view of export logs. |
| | `GET` | `/exports/{id}/status/` | Check Export Status | Checks export progress. |

### 🚫 What is NOT in their hand (Forbidden Actions & Missing APIs)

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
   * ❌ Cannot download CSV export files (`GET /exports/{id}/download/` — Forbidden)

---

## 6. Role: `ANALYTICS_ADMIN` (Data Analyst & Platform Economist)

* **Who this is:** Business Intelligence (BI) Analyst, Growth Strategist.
* **Summary:** Analyzes platform growth, industry sales trends, and requests store/user data exports for offline modeling.

### ✅ APIs In Their Hand (14 APIs)

| Module | Method | Endpoint URL | API Name | What It Does (Functionality) |
|---|:---:|---|---|---|
| **Auth** | `POST` | `/auth/login/` | Admin Login | Normal login. |
| | `POST` | `/auth/mfa/verify/` | Verify MFA Code | Submits OTP code. |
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

### 🚫 What is NOT in their hand (ZERO Modification Ability)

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
  * ❌ Cannot directly download export files (`GET /exports/{id}/download/` — Forbidden)

---

## 7. Role: `READ_ONLY_ADMIN` (Auditor & Executive Observer)

* **Who this is:** External Statutory Auditor, Tax Inspector, Legal Observer, Executive Stakeholder.
* **Summary:** Broad observation access across the entire platform to verify statutory compliance, without any ability to modify data.

### ✅ APIs In Their Hand (21 APIs — Strict Read-Only)

| Module | Method | Endpoint URL | API Name | What It Does (Functionality) |
|---|:---:|---|---|---|
| **Auth** | `POST` | `/auth/login/` | Admin Login | Normal login. |
| | `POST` | `/auth/mfa/verify/` | Verify MFA Code | Submits OTP code. |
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

### 🚫 What is NOT in their hand (ZERO Write Access)

* **EVERY SINGLE WRITE ENDPOINT IS STRICTLY BLOCKED:**
  * ❌ Zero write access to businesses, feature flags, or suspensions.
  * ❌ Zero write access to users.
  * ❌ Zero write access to admin invitations or role assignments.
  * ❌ Zero ability to approve or reject Four-Eyes requests.
  * ❌ Zero ability to declare outages or schedule maintenance.
  * ❌ Zero ability to acknowledge or resolve alerts.
  * ❌ Zero ability to create plans, assign subscriptions, or extend trials.
  * ❌ Zero ability to download data exports.

---

## 8. Master Quick-Reference Table

This table shows every module in the platform and the access level for each role:

| Module / Resource | `PLATFORM_OWNER` | `SECURITY_ADMIN` | `OPERATIONS_ADMIN` | `SUPPORT_ADMIN` | `FINANCE_ADMIN` | `ANALYTICS_ADMIN` | `READ_ONLY_ADMIN` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. Overview Dashboard** | Full | Read Only | Read Only | Read Only | Read Only | Read Only | Read Only |
| **2. Stores Search & View** | Full | Read Only | Read Only | Read Only | Read Only | Read Only | Read Only |
| **3. Store Suspend/Activate** | Full | ❌ Blocked | **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked |
| **4. Store Feature Toggles** | **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked |
| **5. Store Deletion Request**| **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked |
| **6. User Directory View** | Full | Read Only | ❌ Blocked | Read Only | ❌ Blocked | Read Only | Read Only |
| **7. User Deactivate/Ban** | **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked |
| **8. Admin Sessions View All**| **Full** | **Full** | ❌ Own Only | ❌ Own Only | ❌ Own Only | ❌ Own Only | ❌ Own Only |
| **9. Force-Kill Any Session** | **Full** | **Full** | ❌ Own Only | ❌ Own Only | ❌ Own Only | ❌ Own Only | ❌ Own Only |
| **10. Invite Admins & Roles**| **Full** | **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked |
| **11. Four-Eyes Approvals** | **Full** *(Not self)*| **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked |
| **12. Audit Trail & Diffs** | Full | **Full** | Read Only | Read Only | ❌ Blocked | ❌ Blocked | Read Only |
| **13. Incidents & Outages** | Full | ❌ Blocked | **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | Read Only |
| **14. Maintenance Windows** | Full | ❌ Blocked | **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | Read Only |
| **15. Alert Center (Resolve)**| Full | **Full** | **Full** | Read Only | ❌ Blocked | ❌ Blocked | Read Only |
| **16. SaaS Plans & Pricing** | Full | ❌ Blocked | ❌ Blocked | ❌ Blocked | **Full** | ❌ Blocked | Read Only |
| **17. Subscriptions & Trials**| Full | ❌ Blocked | ❌ Blocked | ❌ Blocked | **Full** | ❌ Blocked | Read Only |
| **18. Data Export Downloads** | **Full** | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked | ❌ Blocked |
