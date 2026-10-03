# MUNIIM Platform Control Center — Super Admin API Guide

> **Base URL:** `/api/platform-admin/`  
> **Total Endpoints:** **54 APIs across 11 functional modules**  
> **Scope:** Platform-Wide (does **not** require `X-Business-Id` header).  
> **Auth:** HttpOnly JWT session cookie or `Authorization: Bearer <token>`.

---

## Complete Module Summary

| # | Module | Base Path | Endpoints |
|---|---|---|:---:|
| 1 | [Authentication & Session Security](#1-authentication--session-security) | `/api/platform-admin/auth/` | **6** |
| 2 | [Command Center & Platform Dashboard](#2-command-center--platform-dashboard) | `/api/platform-admin/overview/` | **3** |
| 3 | [Business & Tenant Management](#3-business--tenant-management) | `/api/platform-admin/businesses/` | **7** |
| 4 | [Global User Directory](#4-global-user-directory) | `/api/platform-admin/users/` | **5** |
| 5 | [Platform RBAC & Admin Roles](#5-platform-rbac--admin-roles) | `/api/platform-admin/rbac/` | **6** |
| 6 | [Immutable Audit Logs & Retention](#6-immutable-audit-logs--retention) | `/api/platform-admin/audit/` | **3** |
| 7 | [Four-Eyes Approvals / Dual Control](#7-four-eyes-approvals-dual-control) | `/api/platform-admin/approvals/` | **4** |
| 8 | [Operations & System Health](#8-operations--system-health) | `/api/platform-admin/operations/` | **6** |
| 9 | [Alert Center](#9-alert-center) | `/api/platform-admin/alerts/` | **4** |
| 10 | [Data Export Center](#10-data-export-center) | `/api/platform-admin/exports/` | **4** |
| 11 | [SaaS Plans & Subscriptions](#11-saas-plans--subscriptions) | `/api/platform-admin/plans/` | **6** |
| **Total** | | | **54 APIs** |

---

## 1. Authentication & Session Security (6 APIs)

These endpoints handle login, MFA, and active session monitoring for Super Admins. Platform admin credentials and sessions are strictly separate from store-level user accounts.

| # | Method | Endpoint | Name | Why & Purpose | Risk |
|---|---|---|---|---|:---:|
| 1 | `POST` | `/auth/login/` | Admin Login | Verifies admin email & password. If MFA is enabled, issues an MFA challenge ID instead of full login tokens. | Low |
| 2 | `POST` | `/auth/mfa/verify/` | MFA Verification | Verifies the 6-digit TOTP code against the challenge ID and issues the privileged JWT session cookie. | Medium |
| 3 | `POST` | `/auth/logout/` | Admin Logout | Invalidates the active session token in the database and clears authentication cookies from the browser. | Low |
| 4 | `GET` | `/auth/me/` | Current Admin Profile | Fetches the logged-in super admin's name, email, assigned platform roles, and permission list for the UI. | Low |
| 5 | `GET` | `/auth/sessions/` | List Active Sessions | Shows all currently active admin sessions across devices, including IP address, browser, login time, and last activity. | Low |
| 6 | `POST` | `/auth/sessions/{id}/terminate/` | Terminate Session | Immediately revokes a specific active session. Used if an admin logged in from an untrusted device or suspects account compromise. | Medium |

---

## 2. Command Center & Platform Dashboard (3 APIs)

These endpoints provide high-level KPIs and operational visibility across all businesses without modifying any data.

| # | Method | Endpoint | Name | Why & Purpose | Risk |
|---|---|---|---|---|:---:|
| 7 | `GET` | `/overview/stats/` | Platform Key Metrics | Returns core platform numbers: total registered businesses, active vs. suspended stores, total users, and 30-day platform transaction GMV. | Low |
| 8 | `GET` | `/overview/industry-stats/` | Industry Breakdown | Returns store count and sales volume grouped by industry vertical (`PHARMACY`, `GENERAL_RETAIL`, `GROCERY`) for market insights. | Low |
| 9 | `GET` | `/overview/activity-feed/` | Live Activity Feed | Returns the latest 20 platform events (new business registrations, high-severity alerts, recent admin actions) for real-time monitoring. | Low |

---

## 3. Business & Tenant Management (7 APIs)

These endpoints manage store lifecycles (active, suspended, archived) and module feature flags. **Hard-deleting financial records is prohibited** to comply with Indian GST/accounting laws.

| # | Method | Endpoint | Name | Why & Purpose | Risk |
|---|---|---|---|---|:---:|
| 10 | `GET` | `/businesses/` | List All Businesses | Search and filter all registered businesses across India by name, GSTIN, owner email, city, state, industry, and status. | Low |
| 11 | `GET` | `/businesses/{id}/` | Business Full Profile | Returns complete store profile: owner contact, store locations, member staff count, active modules, and monthly sales summary. | Low |
| 12 | `POST` | `/businesses/{id}/suspend/` | Suspend Business | Temporarily blocks store staff from logging in (e.g. for non-payment or compliance review) while keeping all inventory and invoices 100% intact. | High |
| 13 | `POST` | `/businesses/{id}/activate/` | Reactivate Business | Restores a suspended or archived store back to normal active operations immediately. | Medium |
| 14 | `POST` | `/businesses/{id}/archive/` | Archive Business | Soft-deletes a closed store, hiding it from active search while preserving its historical tax records for audit retention. | High |
| 15 | `PATCH`| `/businesses/{id}/features/` | Override Feature Flags | Enables or disables specific modules (e.g. `track_batches`, `has_prescriptions`) for this store without modifying code. Blocks disabling batches if active stock exists. | High |
| 16 | `POST` | `/businesses/{id}/delete-request/`| Request Permanent Deletion | Queues a business for deletion. Requires Four-Eyes approval from a second admin. Data is anonymized/tombstoned, never hard-deleted. | Critical |

---

## 4. Global User Directory (5 APIs)

These endpoints manage user identities across all businesses. A user in Muniim can own one store and work at another; these APIs provide cross-store visibility.

| # | Method | Endpoint | Name | Why & Purpose | Risk |
|---|---|---|---|---|:---:|
| 17 | `GET` | `/users/` | List All Users | Search all registered users platform-wide by name, email, or phone, with filters for active/inactive status and registration date. | Low |
| 18 | `GET` | `/users/{id}/` | User Profile & Security | Returns user profile details, last login timestamp, account creation date, and current account status. | Low |
| 19 | `GET` | `/users/{id}/memberships/` | User Store Affiliations | Shows every store this user belongs to and their specific role (`OWNER`, `MANAGER`, `STAFF`) in each store. | Low |
| 20 | `POST` | `/users/{id}/deactivate/` | Deactivate User | Instantly disables a user account across all stores and revokes their active JWT tokens (used for suspicious actors or terminated employees). | Medium |
| 21 | `POST` | `/users/{id}/activate/` | Reactivate User | Restores an inactive user's login access across their stores. | Medium |

---

## 5. Platform RBAC & Admin Roles (6 APIs)

These endpoints manage privileged Super Admin accounts and enforce least-privilege access using 7 dedicated platform roles.

| # | Method | Endpoint | Name | Why & Purpose | Risk |
|---|---|---|---|---|:---:|
| 22 | `GET` | `/rbac/admins/` | List Platform Admins | Lists all super admin accounts, their assigned platform roles, MFA status, and last login. | Low |
| 23 | `POST` | `/rbac/admins/invite/` | Invite Platform Admin | Invites a new team member as an admin with a specific assigned role (e.g. Support Admin or Security Admin). | High |
| 24 | `GET` | `/rbac/roles/` | List Platform Roles | Returns the 7 pre-defined platform roles (`Platform Owner`, `Security`, `Operations`, `Support`, `Finance`, `Analytics`, `Read-Only`) and their capabilities. | Low |
| 25 | `GET` | `/rbac/permissions/` | Permission Catalog | Lists all system permissions (`business.suspend`, `user.deactivate`, etc.) grouped by resource and risk level. | Low |
| 26 | `POST` | `/rbac/admins/{id}/assign-role/`| Assign Role | Grants a specific platform role to an admin user (automatically logged in audit records). | High |
| 27 | `POST` | `/rbac/admins/{id}/revoke-role/` | Revoke Role | Removes a platform role from an admin, instantly restricting their administrative access. | High |

---

## 6. Immutable Audit Logs & Retention (3 APIs)

These endpoints expose the append-only audit trail. Every state-changing action taken by any super admin is recorded automatically.

| # | Method | Endpoint | Name | Why & Purpose | Risk |
|---|---|---|---|---|:---:|
| 28 | `GET` | `/audit/logs/` | Query Audit Trail | Searchable ledger of all platform actions. Filterable by category (Auth, Admin, Data, Config), admin name, business, and date range. | Low |
| 29 | `GET` | `/audit/logs/{id}/` | View Audit State Diff | Shows the exact before-and-after JSON changes of a specific action, along with the admin's IP address, user-agent, and submitted reason. | Low |
| 30 | `GET` | `/audit/retention-policies/`| View Retention Schedules | Displays statutory data retention schedules (e.g. 6-year invoice retention per Indian CGST Act, 90-day login attempts). | Low |

---

## 7. Four-Eyes Approvals / Dual Control (4 APIs)

These endpoints implement dual-control approval for `Critical` actions. One admin requests the action; a different admin must review and approve it before execution.

| # | Method | Endpoint | Name | Why & Purpose | Risk |
|---|---|---|---|---|:---:|
| 31 | `GET` | `/approvals/` | List Pending Approvals | Displays the queue of critical actions awaiting approval (e.g. permanent deletion, bulk user deactivation). | Low |
| 32 | `GET` | `/approvals/{id}/` | View Approval Request | Inspects request details: who submitted it, what action is being performed, the target store/user, and the submitted justification. | Low |
| 33 | `POST` | `/approvals/{id}/approve/` | Approve Request | Second admin authorizes the action (`approver != requester`). The action executes automatically, and the approval is logged in the audit trail. | Critical |
| 34 | `POST` | `/approvals/{id}/reject/` | Reject Request | Rejects the requested action with mandatory feedback explaining why it was denied. | Medium |

---

## 8. Operations & System Health (6 APIs)

These endpoints monitor live server components, track platform-wide outages, and schedule maintenance notifications.

| # | Method | Endpoint | Name | Why & Purpose | Risk |
|---|---|---|---|---|:---:|
| 35 | `GET` | `/operations/health/` | Subsystem Health Probes | Returns real-time health and response latency for PostgreSQL Database, Redis Cache, Cloudinary Storage, and Celery background queues. | Low |
| 36 | `GET` | `/operations/incidents/` | List Platform Incidents | Displays active and resolved platform outages/incidents (`SEV1`–`SEV4`) and affected services. | Low |
| 37 | `POST` | `/operations/incidents/` | Create Incident | Declares an operational incident and links affected stores so support teams can respond collectively. | High |
| 38 | `POST` | `/operations/incidents/{id}/update/`| Post Incident Update | Adds a timeline update to an ongoing incident (e.g. "Fix deployed, monitoring latency") or marks it resolved. | Medium |
| 39 | `GET` | `/operations/maintenance/` | List Maintenance Windows | Lists all scheduled upcoming downtime and historical maintenance windows. | Low |
| 40 | `POST` | `/operations/maintenance/` | Schedule Maintenance | Schedules a platform maintenance window and broadcasts a live notification banner on merchant POS screens with the planned downtime hours. | High |

---

## 9. Alert Center (4 APIs)

These endpoints aggregate and deduplicate system, security, and infrastructure warnings.

| # | Method | Endpoint | Name | Why & Purpose | Risk |
|---|---|---|---|---|:---:|
| 41 | `GET` | `/alerts/` | List Active Alerts | Returns deduplicated active warnings sorted by severity (`CRITICAL`, `WARNING`, `NOTICE`) across security, billing, and performance. | Low |
| 42 | `POST` | `/alerts/{id}/acknowledge/` | Acknowledge Alert | Marks an alert as acknowledged by the current admin, indicating the team is actively investigating. | Low |
| 43 | `POST` | `/alerts/{id}/resolve/` | Resolve Alert | Closes an alert once the root cause is resolved, removing it from the active dashboard feed. | Medium |
| 44 | `POST` | `/alerts/{id}/suppress/` | Suppress / Mute Alert | Silences recurring or expected alerts (e.g. during planned maintenance) so the alert feed isn't flooded with false alarms. | Medium |

---

## 10. Data Export Center (4 APIs)

These endpoints govern data exports. Exports are processed asynchronously in the background, rate-limited, logged, and accessed via temporary signed URLs.

| # | Method | Endpoint | Name | Why & Purpose | Risk |
|---|---|---|---|---|:---:|
| 45 | `POST` | `/exports/request/` | Request Data Export | Requests an export of business lists, users, or audit logs with a stated purpose. Sensitive exports automatically route to Four-Eyes approval. | High |
| 46 | `GET` | `/exports/` | List Export Requests | Shows the history of all requested exports, their current status (`GENERATING`, `READY`, `EXPIRED`), file size, and download counts. | Low |
| 47 | `GET` | `/exports/{id}/status/` | Check Export Progress | Polls the progress of large background export jobs (e.g. row count processed, generation percent) before downloading. | Low |
| 48 | `GET` | `/exports/{id}/download/` | Secure Download | Generates a 5-minute temporary signed download link for the completed export file and logs the download event in the audit trail. | High |

---

## 11. SaaS Plans & Subscriptions (6 APIs)

These endpoints govern subscription tier definitions, merchant plan assignments, trial extensions, and platform-wide resource usage metrics.

| # | Method | Endpoint | Name | Why & Purpose | Risk |
|---|---|---|---|---|:---:|
| 49 | `GET` | `/plans/` | List All Plans | Returns all SaaS plan tiers (Starter, Pro, Enterprise) along with current subscriber counts. | Low |
| 50 | `POST` | `/plans/save/` | Create or Update Plan | Creates a new pricing tier or updates limits, pricing, interval, and feature entitlements. | High |
| 51 | `GET` | `/subscriptions/` | List Subscriptions | Lists store subscriptions filterable by plan and status (`TRIAL`, `ACTIVE`, `PAST_DUE`, `CANCELLED`). | Low |
| 52 | `POST` | `/subscriptions/assign/` | Assign Plan | Changes or assigns a subscription tier to a store (logged in audit trail). | High |
| 53 | `POST` | `/subscriptions/{id}/extend-trial/` | Extend Trial | Grants additional trial days to a prospective business customer. | Medium |
| 54 | `GET` | `/analytics/usage/` | Platform Usage Analytics | Aggregates resource usage across stores (total businesses, catalogued products, invoices, active users). | Low |

