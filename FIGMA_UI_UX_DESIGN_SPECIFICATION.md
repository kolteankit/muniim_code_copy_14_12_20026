# MUNIIM Platform Control Center — Figma UI/UX Design Specification

> **Hey Designer! 👋**  
> This document is your complete screen-by-screen blueprint for designing the **Muniim Platform Admin Panel (Super Admin)** in Figma.  
> It tells you **every screen, drawer, modal, card, table, and button** you need to design, what happens when a user clicks something, and which color badges to use.  
> You can follow this guide step-by-step to build the full Figma wireframes and high-fidelity prototype!

---

## Table of Contents

1. [Global Layout & Shell (Navigation & Header)](#1-global-layout--shell)
2. [Design System & UI Tokens (Colors, Badges, Typography)](#2-design-system--ui-tokens)
3. [Screen-by-Screen UI Blueprint](#3-screen-by-screen-ui-blueprint)
   * [Screen 1: Admin Login & MFA Flow](#screen-1-admin-login--mfa-flow)
   * [Screen 2: Executive Dashboard (Command Center)](#screen-2-executive-dashboard)
   * [Screen 3: Business & Tenant Management](#screen-3-business--tenant-management)
   * [Screen 4: Global User Directory](#screen-4-global-user-directory)
   * [Screen 5: Platform RBAC & Team Access Control](#screen-5-platform-rbac--team-access-control)
   * [Screen 6: Active Sessions & Device Security](#screen-6-active-sessions--device-security)
   * [Screen 7: Immutable Audit Logs & State Diffs](#screen-7-immutable-audit-logs--state-diffs)
   * [Screen 8: Four-Eyes Dual Approvals](#screen-8-four-eyes-dual-approvals)
   * [Screen 9: Operations, System Health & Incidents](#screen-9-operations-system-health--incidents)
   * [Screen 10: Alert Center](#screen-10-alert-center)
   * [Screen 11: Data Export Center](#screen-11-data-export-center)
   * [Screen 12: SaaS Plans & Billing Subscriptions](#screen-12-saas-plans--billing-subscriptions)
4. [Role-Based Dynamic UI Rules (What to Show vs. Hide)](#4-role-based-dynamic-ui-rules)
5. [Complete Checklist for Figma Deliverables](#5-complete-checklist-for-figma-deliverables)

---

## 1. Global Layout & Shell

The Admin Panel uses a classic, sleek **left sidebar + top header + main content canvas** layout.

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│  MUNIIM LOGO  │ Top Header: 🔍 Quick Search | 🟢 System: Healthy | 🔔 (3) | ⚖️ (1) | 👤 Profile │
├───────────────┼─────────────────────────────────────────────────────────────────────────────┤
│ 📊 Dashboard  │                                                                             │
│ 🏢 Businesses │                                                                             │
│ 👥 Users      │                                                                             │
│ 🛡️ Team & RBAC│                                                                             │
│ 📜 Audit Logs │                             MAIN CONTENT CANVAS                             │
│ ⚖️ Approvals  │                   (Tables, Metric Cards, Charts, Forms)                     │
│ ⚡ Operations │                                                                             │
│ 🔔 Alerts     │                                                                             │
│ 📦 Data Export│                                                                             │
│ 💳 SaaS Plans │                                                                             │
│               │                                                                             │
│ ⚙️ Settings   │                                                                             │
│ 🚪 Logout     │                                                                             │
└───────────────┴─────────────────────────────────────────────────────────────────────────────┘
```

### 1.1 Left Sidebar Navigation
* **Logo:** Muniim Logo with a clean **"Platform Control"** badge.
* **10 Primary Navigation Links:**
  1. 📊 **Dashboard** (Command Center & KPIs)
  2. 🏢 **Businesses** (Store Directory & Feature Toggles)
  3. 👥 **Users** (Cross-Store Customer & Staff Directory)
  4. 🛡️ **Team & RBAC** (Admin Accounts, Roles & Permissions)
  5. 📜 **Audit Logs** (Compliance Ledger & State Diffs)
  6. ⚖️ **Approvals** (Dual-Control Four-Eyes Requests) — *Show red notification pill if pending approvals exist!*
  7. ⚡ **Operations** (Health Probes, Incidents, Maintenance)
  8. 🔔 **Alerts** (System & Security Warnings) — *Show badge counter for unacknowledged alerts!*
  9. 📦 **Data Export** (Data Download Center)
  10. 💳 **SaaS & Billing** (Plans, Subscriptions & Analytics)
* **Bottom Sidebar:**
  * ⚙️ **Settings / Active Sessions**
  * 🚪 **Sign Out**

### 1.2 Top Header
* **Global Search Input:** "Search stores, GSTIN, users, or audit logs (Ctrl + K)"
* **Live Health Capsule:** Pill showing `🟢 All Systems Operational` (or `🟠 Degraded` / `🔴 Outage`).
* **Alert Bell Icon:** Shows count of active critical alerts.
* **Dual Approval Scale Icon:** Shows count of pending Four-Eyes requests.
* **User Profile Avatar & Menu:** Shows Admin's Name, Role Pill (e.g. `Platform Owner` or `Security Admin`), and dropdown with:
  * "My Profile & Permissions"
  * "Active Logged-in Devices"
  * "Sign Out"

---

## 2. Design System & UI Tokens

Use a clean, modern, enterprise SaaS aesthetic (think Stripe, Vercel, or Datadog). High contrast, crisp borders, subtle shadows, and clear status communication.

### 2.1 Color Palette
* **Brand Primary:** `#4F46E5` (Indigo) or `#2563EB` (Royal Blue)
* **Canvas Background:** `#F8FAFC` (Light Slate) / Dark Mode: `#0F172A`
* **Surface / Card Background:** `#FFFFFF` (White) / Dark Mode: `#1E293B`
* **Text Primary:** `#0F172A` (Slate 900)
* **Text Muted / Secondary:** `#64748B` (Slate 500)
* **Border Lines:** `#E2E8F0` (Slate 200)

### 2.2 Status Badges & Pill Colors

| Category | Status Text | Background Color | Text Color | Dot / Icon |
| :--- | :--- | :--- | :--- | :---: |
| **Store Status** | `ACTIVE` | `#DCFCE7` (Light Green) | `#15803D` (Dark Green) | 🟢 |
| | `SUSPENDED` | `#FEE2E2` (Light Red) | `#B91C1C` (Dark Red) | 🔴 |
| | `ARCHIVED` | `#F1F5F9` (Light Gray) | `#475569` (Slate Gray) | ⚪ |
| | `DELETED (Tombstone)`| `#334155` (Dark Slate) | `#F8FAFC` (White) | ⚫ |
| **Subscriptions** | `TRIAL` | `#F3E8FF` (Light Purple) | `#7E22CE` (Dark Purple) | 🟣 |
| | `ACTIVE` | `#DCFCE7` (Light Green) | `#15803D` (Dark Green) | 🟢 |
| | `PAST DUE` | `#FEF3C7` (Light Amber) | `#B45309` (Dark Amber) | 🟠 |
| | `CANCELLED` | `#FEE2E2` (Light Red) | `#B91C1C` (Dark Red) | 🔴 |
| **Approvals** | `PENDING` | `#FEF3C7` (Light Amber) | `#B45309` (Dark Amber) | ⏳ |
| | `EXECUTED` | `#DCFCE7` (Light Green) | `#15803D` (Dark Green) | ✅ |
| | `REJECTED` | `#FEE2E2` (Light Red) | `#B91C1C` (Dark Red) | ❌ |
| **Incidents** | `SEV1 - Outage` | `#7F1D1D` (Dark Crimson) | `#FEF2F2` (White) | 🚨 |
| | `SEV2 - Major` | `#FEE2E2` (Light Red) | `#B91C1C` (Dark Red) | 🔴 |
| | `SEV3 - Minor` | `#FEF3C7` (Light Amber) | `#B45309` (Dark Amber) | 🟠 |
| | `SEV4 - Low` | `#E0F2FE` (Light Blue) | `#0369A1` (Dark Blue) | 🔵 |
| **Alerts** | `CRITICAL` | `#FEE2E2` (Light Red) | `#B91C1C` (Dark Red) | 🔴 |
| | `WARNING` | `#FEF3C7` (Light Amber) | `#B45309` (Dark Amber) | 🟠 |
| | `NOTICE` | `#E0F2FE` (Light Blue) | `#0369A1` (Dark Blue) | 🔵 |

---

## 3. Screen-by-Screen UI Blueprint

---

### Screen 1: Admin Login & MFA Flow

#### Screen 1A: Primary Login Screen (`/login`)
* **Layout:** Centered login card on a clean, subtle gradient background.
* **Elements:**
  * Logo with title: *"Platform Control Center"*
  * Subtitle: *"Sign in with privileged super admin credentials"*
  * Email input field with icon
  * Password input field with show/hide eye toggle
  * "Remember this device" checkbox
  * Large Primary Button: **"Sign In to Control Center"**
* **Error State to Design:**
  * Red alert banner at top of card: *"Account temporarily locked for 15 minutes due to 5 consecutive failed attempts. Contact Platform Owner."*

#### Screen 1B: Two-Factor Authentication Modal (`/login/mfa`)
* **Layout:** Triggered immediately if the account has MFA enabled.
* **Elements:**
  * Shield / Authenticator Icon
  * Title: *"Two-Factor Authentication"*
  * Description: *"Enter the 6-digit verification code from Google Authenticator or Authy."*
  * **6 Individual OTP Input Boxes** (single-digit boxes with auto-focus).
  * 5-minute expiry countdown timer: *"Code expires in 04:32"*
  * Button: **"Verify & Enter"**
  * Secondary Link: *"Back to Login"*

---

### Screen 2: Executive Dashboard (`/overview`)

#### Layout & Visual Cards:
1. **Top KPI Row (4 Metric Cards):**
   * **Card 1: Registered Businesses**
     * Big number: `142`
     * Sub-chips: `130 Active` (Green), `8 Suspended` (Red), `4 Archived` (Gray)
   * **Card 2: Global Platform Users**
     * Big number: `850`
     * Sub-text: `810 Active Across Stores`
   * **Card 3: 30-Day Platform GMV**
     * Big number: `₹1,48,50,020.50`
     * Micro-trend chip: `+12.4% vs last month`
   * **Card 4: 30-Day Sales Invoices**
     * Big number: `9,420`
     * Sub-text: `Processed across all stores`
2. **Middle Section (2 Columns):**
   * **Left: Industry Vertical Revenue Breakdown Chart**
     * Donut Chart or Horizontal Stacked Bar comparing:
       * `Pharmacy / Chemist` (64% — ₹94.5L)
       * `General Retail` (26% — ₹38.2L)
       * `Grocery Stores` (10% — ₹15.8L)
     * Legend with store counts next to each vertical.
   * **Right: Live Activity Feed (Real-Time Timeline)**
     * Title: *"Live System Telemetry"*
     * List of the last 20 events. Each item has:
       * Risk Level Tag (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`)
       * Action Title (e.g. `business.suspend`, `admin.create`, `approval.execute`)
       * Store name & Actor email
       * Timestamp (e.g. *"2 mins ago"*)

---

### Screen 3: Business & Tenant Management (`/businesses`)

#### 3A: Master Store Table View
* **Top Header & Search Bar:**
  * Search Input: *"Search by Store Name, GSTIN, Owner Email, City, or State..."*
  * Filter Dropdown 1: **Industry** (`All`, `Pharmacy`, `General Retail`, `Grocery`)
  * Filter Dropdown 2: **Status** (`All`, `Active`, `Suspended`, `Archived`)
  * Results count: *"Showing 142 businesses"*
* **Data Table Columns:**
  1. **Business Name** (with store icon and created date beneath)
  2. **GSTIN & Location** (e.g. `27ABCDE1234F1Z5` • Mumbai, MH)
  3. **Industry Vertical** (Badge: `PHARMACY` or `RETAIL`)
  4. **Status** (Color badge: `ACTIVE`, `SUSPENDED`, `ARCHIVED`, `DELETED`)
  5. **Subscription Plan** (e.g. `Pharmacy Pro (Monthly)`)
  6. **Staff Members** (Count chip: `4 Staff`)
  7. **Actions Menu (`...` button):**
     * View Full Profile
     * Suspend Store
     * Reactivate Store
     * Archive Store
     * Request Permanent Deletion

#### 3B: Store Detail Slide-Over Drawer (Opens on clicking a store row)
* **Width:** 600px right-side drawer.
* **Drawer Header:**
  * Store Name, Status Badge, Industry Tag, City, State, GSTIN, and Owner Email.
  * Quick Summary Pill: `₹4,20,500 Sales (30 Days)`
* **Tab 1: Locations & Outlets**
  * Cards showing each branch: Name, Location Type (`STORE` vs `WAREHOUSE`), Address, Default Branch badge.
* **Tab 2: Staff & Memberships**
  * Table of employees in this store: Name, Email, Role (`OWNER`, `MANAGER`, `CASHIER`), Join Date, Status.
* **Tab 3: Feature Modules (The Switches!)**
  * List of feature switches:
    * 🔘 **Batch Tracking (`track_batches`):** Track expiry dates, batch numbers, MRP.
    * 🔘 **Prescription Handling (`has_prescriptions`):** Require doctor prescriptions for sales.
    * 🔘 **Barcode Scanner Support:** POS scanner integration.
  * Button: **"Save Module Changes"**
* **Tab 4: Subscription & Billing**
  * Active Plan name, price, renewal date, trial days remaining.

#### 3C: Modals to Design for this Screen
1. **Modal: Suspend Business**
   * Warning icon
   * Title: *"Suspend Business: Apollo Pharmacy"*
   * Description: *"This will block all staff and cashiers from logging in. Historical invoices and inventory will be safely preserved."*
   * Textarea: *"Mandatory reason for suspension (e.g. Payment default, compliance breach)..."*
   * Button: `[Cancel]` and `[Suspend Business (Danger)]`
2. **Modal: Permanent Deletion Request (Four-Eyes Guard)**
   * Red Hazard Icon
   * Title: *"Request Permanent Deletion & Tombstoning"*
   * Description: *"Under Indian CGST Act Sec 36, sales invoices and ledgers will NOT be destroyed. Customer personal identifiable information (PII) will be anonymized. This action requires approval from a second admin."*
   * Textarea: *"Enter formal justification..."*
   * Button: `[Cancel]` and `[Submit for Four-Eyes Approval]`
3. **Alert Banner: Batch Guard Error (Toast or Inline Alert)**
   * Red warning: *"Cannot disable batch tracking while active stock batches with quantity > 0 exist in this store. Adjust stock to 0 first."*

---

### Screen 4: Global User Directory (`/users`)

#### 4A: Master User Table
* **Search & Filters:**
  * Search: *"Search by user name, email, or phone number..."*
  * Filters: Status (`Active` / `Inactive`), Role (`Admin` / `User`).
* **Table Columns:**
  1. **User Name & Email** (Avatar + Name + Email)
  2. **Phone Number**
  3. **Role & Privileges** (`Staff User` vs `Superuser`)
  4. **Associated Stores Count** (Pill: `3 Stores`)
  5. **Status** (`ACTIVE` Green vs `INACTIVE` Red)
  6. **Registration Date**
  7. **Actions (`...`):**
     * View Store Affiliations
     * Deactivate User (Across all stores)
     * Reactivate User

#### 4B: User Detail & Store Affiliations Drawer
* **User Profile Header:** Avatar, Name, Email, Phone, Status.
* **Store Memberships Table:**
  * Displays every business this user belongs to:
    * Store Name
    * Industry
    * Store Status
    * User's Store Role (`OWNER`, `MANAGER`, `CASHIER`)
    * Join Date
* **Action Buttons at Bottom:**
  * If active: Button: `[Deactivate User Across All Stores (Red)]`
  * If inactive: Button: `[Reactivate User Login (Green)]`

#### 4C: Modal: Deactivate User
* Title: *"Deactivate User Account"*
* Warning: *"This will instantly revoke login access for this user across all 3 stores they are affiliated with."*
* Textarea: *"Reason for deactivation (minimum 5 characters)..."*
* Buttons: `[Cancel]` and `[Deactivate Account]`

---

### Screen 5: Platform RBAC & Team Access Control (`/rbac`)

#### 5A: Admins Directory Table
* **Top Button:** `[+ Invite Platform Admin (Primary)]`
* **Table Columns:**
  1. **Admin Name & Email**
  2. **Platform Role Badge** (e.g. `Platform Owner`, `Security Admin`, `Operations Admin`)
  3. **MFA Status** (Pill: `🟢 MFA Enabled` or `⚪ MFA Disabled`)
  4. **Last Login IP & Timestamp**
  5. **Account Lock Status** (Normal vs `🔒 Locked`)
  6. **Actions (`...`):**
     * Change Role
     * Revoke Role (Downgrade to Read-Only)

#### 5B: Modal: Invite New Admin
* Form Fields:
  * Full Name input
  * Work Email input
  * Role Dropdown (Shows the 7 roles with short description for each)
  * Temporary Password input
* Buttons: `[Cancel]` and `[Send Admin Invitation]`

#### 5C: Screen/Drawer: Role & Permission Catalog (`/rbac/roles`)
* **Role Cards Accordion:**
  * Lists each of the 7 roles. Clicking a role expands its capability list:
    * `Platform Owner` (30 capabilities)
    * `Security Admin` (14 capabilities)
    * `Operations Admin` (10 capabilities)
    * `Support Admin` (5 capabilities)
    * `Finance Admin` (8 capabilities)
    * `Analytics Admin` (5 capabilities)
    * `Read-Only Admin` (9 capabilities)
  * Grouped by tags: `Businesses`, `Users`, `Security`, `Operations`, `Billing`, `Exports`.

---

### Screen 6: Active Sessions & Device Security (`/settings/sessions`)

* **Purpose:** Monitor active devices and terminate compromised sessions.
* **Elements:**
  * Info Card: *"Active Login Sessions"*
  * Table:
    1. **Device & Browser** (Desktop Icon, Chrome on Windows 11)
    2. **Admin Email** (If Security Admin is viewing all)
    3. **IP Address & Location** (e.g. `122.161.45.10`)
    4. **First Login Time & Last Active Time**
    5. **Current Session Tag** (`This Device` green pill)
    6. **Action:** Button `[Terminate Session (Danger Outline)]`

---

### Screen 7: Immutable Audit Logs & State Diffs (`/audit`)

#### 7A: Audit Trail Ledger Table
* **Advanced Multi-Filter Bar:**
  * Category Dropdown (`AUTH`, `ADMIN`, `DATA`, `CONFIG`, `SECURITY`, `BILLING`)
  * Action Search (e.g. `business.suspend`)
  * Actor Email input
  * Risk Level Dropdown (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`)
  * Outcome Dropdown (`SUCCESS`, `DENIED`, `FAILED`)
  * Date Range Picker (`From Date` to `To Date`)
* **Table Columns:**
  1. **Timestamp** (`2026-10-03 09:40:12 IST`)
  2. **Actor** (`security@muniim.internal` • `SECURITY_ADMIN`)
  3. **Category** (Pill: `SECURITY` / `ADMIN`)
  4. **Action** (`business.suspend`)
  5. **Target Store / Entity** (`Apollo Pharmacy`)
  6. **Risk Level** (Badge: `CRITICAL` / `HIGH` / `MEDIUM` / `LOW`)
  7. **Outcome** (Badge: `SUCCESS` Green vs `FAILED` Red)
  8. **Action:** Button `[Inspect Diff]`

#### 7B: Audit State Diff Slide-Over Drawer (The Forensic View!)
* **Header:** Action Name, Timestamp, Actor Name & Email, Risk Badge.
* **Network Forensic Card:**
  * IP Address: `122.161.45.10`
  * User-Agent: `Mozilla/5.0 (Windows NT 10.0; Win64; x64)...`
  * Justification Submitted: *"GST non-compliance check after 60-day notice."*
* **Visual JSON Diff Viewer:**
  * Two-column comparison or inline GitHub-style diff:
    * **Before State (Red background):**
      ```json
      {
        "status": "ACTIVE",
        "is_active": true
      }
      ```
    * **After State (Green background):**
      ```json
      {
        "status": "SUSPENDED",
        "is_active": false,
        "suspended_at": "2026-10-03T09:40:12Z"
      }
      ```

---

### Screen 8: Four-Eyes Dual Approvals (`/approvals`)

* **Concept:** Critical actions requested by one admin must be reviewed and approved by a *second* admin.

#### 8A: Approvals Queue Table
* **Status Tabs:** `Pending (1)` (Amber badge), `Executed`, `Rejected`, `All`.
* **Table Columns:**
  1. **Action Type** (Badge: `BUSINESS_PERMANENT_DELETE` or `BULK_EXPORT`)
  2. **Target Store** (`Apollo Pharmacy Mumbai`)
  3. **Requested By** (`operations@muniim.internal`)
  4. **Time Elapsed** (`Requested 2 hours ago`)
  5. **Risk Level** (`CRITICAL` Red pill)
  6. **Actions:** Button `[Review & Authorize (Primary)]`

#### 8B: Modal: Approval Review & Decision
* **Header:** Hazard Icon + *"Dual Control Authorization"*
* **Request Details Card:**
  * Action: `Permanent Business Deletion (Tombstone)`
  * Target: `Apollo Pharmacy`
  * Initiated by: `operations@muniim.internal`
  * Justification: *"Merchant submitted statutory closure certificate and requested account deletion under privacy rights."*
* **Decision Note Textarea:** *"Enter reviewer verification notes..."*
* **Special Button Logic to Design:**
  * **If Current Admin is the Requester:**
    * `[Approve Request]` button is **DISABLED / GREYED OUT** with an info tooltip: *"Four-Eyes Policy: You cannot approve your own request. A different admin must review this."*
  * **If Current Admin is a Second Admin:**
    * Button `[Reject Request (Red)]`
    * Button `[Approve & Execute (Green Primary)]`

---

### Screen 9: Operations, System Health & Incidents (`/operations`)

#### 9A: System Health Status Cards (Top of page)
* **3 Real-Time Probe Cards:**
  1. **PostgreSQL Database:** Status `🟢 HEALTHY`, Latency: `12 ms`, Message: *"PostgreSQL operational"*
  2. **Redis Cache:** Status `🟢 HEALTHY`, Latency: `4 ms`, Message: *"Cache operational"*
  3. **Cloudinary Media Storage:** Status `🟢 HEALTHY`, Latency: `15 ms`, Message: *"Storage ready"*
* **Refresh Button:** `[Refresh Health (Cached 60s)]`

#### 9B: Incidents War Room Section
* **Header:** Title + Button `[+ Declare Incident (Red Outline)]`
* **Incident Cards List:**
  * Each card has:
    * Incident ID: `INC-20261003-001`
    * Severity Pill: `SEV1 - Outage` (Crimson) or `SEV2 - Major` (Red)
    * Title: *"Payment Webhook Latency"*
    * Status: `INVESTIGATING` / `MITIGATED` / `RESOLVED`
    * Affected Services Chips: `[POS Billing]` `[UPI Webhooks]`
    * Timeline updates expander with button: `[+ Post Update]`

#### 9C: Maintenance Windows Scheduler Section
* **Button:** `[Schedule Maintenance Window]`
* **Modal: Schedule Maintenance:**
  * Maintenance Title input
  * Scope Dropdown (`Full Platform`, `Pharmacy Stores Only`, `Retail Only`, `Single Business`)
  * Starts At date-time picker & Ends At date-time picker
  * POS Banner Preview Box: Displays how the merchant screen banner will look (e.g. *"Scheduled maintenance: Muniim will be read-only tonight from 2 AM to 4 AM IST"*).

---

### Screen 10: Alert Center (`/alerts`)

* **Top Tabs:** `All`, `Critical (2)`, `Warning (5)`, `Notice (1)`
* **Alert Feed (Card Rows):**
  * Each row contains:
    * Severity Icon & Tag (`CRITICAL`, `WARNING`, `NOTICE`)
    * Alert Title: *"Elevated 5xx Error Rate on Pharmacy POS"*
    * Source & Category: `system` • `INFRASTRUCTURE`
    * **Deduplication Counter Badge:** `Seen 42 times` (Purple Pill)
    * First seen & Last seen timestamps
    * **Action Buttons:**
      * `[Acknowledge]` (Moves to Investigating)
      * `[Resolve]` (Closes alert)
      * `[Suppress]` (Opens modal asking for suppression reason to mute false alarm)

---

### Screen 11: Data Export Center (`/exports`)

* **Top Header:** Title + Button `[+ Request New Data Export (Primary)]`
* **Modal: Request Data Export:**
  * Export Type Dropdown: `Business Directory`, `User Directory`, `Sales Invoices`, `Product Catalog`, `Audit Logs`
  * Scope: Radio buttons `[All Businesses]` vs `[Specific Business UUID]`
  * Format: `CSV`
  * Business Purpose Input (Mandatory): *"E.g. Statutory CGST Audit reconciliation"*
  * Button: `[Generate Export]`
* **Export Requests History Table:**
  1. **Export Type** (`SALES_INVOICES`)
  2. **Requested By** (`finance@muniim.internal`)
  3. **Purpose** (`Tax filing audit`)
  4. **Record Count & Size** (`14,200 rows • 2.4 MB`)
  5. **Status** (`READY` Green, `DOWNLOADED` Blue, `EXPIRED` Gray)
  6. **Auto-Purge Expiry** (`Expires in 5 days`)
  7. **Action:** Button `[Download CSV (Icon)]`

---

### Screen 12: SaaS Plans & Billing Subscriptions (`/saas`)

#### 12A: Plans Catalog Tab
* **Cards Grid (3 Pricing Tiers):**
  * **Card: Starter Plan**
    * Price: `₹999 / month`
    * Trial: `14 Days`
    * Limits: `Max 1 Location • Max 3 Users`
    * Subscribers: `42 Stores`
    * Button: `[Edit Plan]`
  * **Card: Pharmacy Pro Plan**
    * Price: `₹1,999 / month`
    * Trial: `14 Days`
    * Entitlements: `Batch Tracking • Prescription OCR`
    * Subscribers: `84 Stores`
    * Button: `[Edit Plan]`
  * **Card: Retail Enterprise Plan**
    * Price: `₹4,999 / month`
    * Limits: `Max 10 Locations • Max 25 Users`
    * Subscribers: `16 Stores`
    * Button: `[Edit Plan]`
* **Button:** `[+ Create New Plan Tier]`

#### 12B: Merchant Subscriptions Table
* **Table Columns:**
  1. **Business Name** (`Apollo Pharmacy`)
  2. **Current Plan** (`Pharmacy Pro`)
  3. **Subscription Status** (`TRIAL` Purple, `ACTIVE` Green, `PAST DUE` Amber)
  4. **Period End / Renewal Date**
  5. **Actions (`...`):**
     * Assign / Change Plan
     * Extend Trial Period

#### 12C: Modal: Extend Trial
* Title: *"Extend Trial: Apollo Pharmacy"*
* Input: **Additional Days to Add** (e.g. `14` days)
* Textarea: **Reason for Extension** (e.g. *"Customer requested more time for hardware installation"*)
* Button: `[Extend Trial]`

---

## 4. Role-Based Dynamic UI Rules (What to Show vs. Hide)

In your Figma prototype, you can show how buttons and tabs look for different roles:

1. **For `SUPPORT_ADMIN` and `READ_ONLY_ADMIN`:**
   * Hide all `[+ Create]`, `[Suspend]`, `[Delete]`, and `[Edit]` buttons.
   * Tables only have a `[View Detail]` action.
2. **For `OPERATIONS_ADMIN`:**
   * Shows `[Suspend Business]` and `[Declare Incident]`.
   * Hides `[Team & RBAC]` navigation link and hides `[Four-Eyes Approvals]` tab.
3. **For `SECURITY_ADMIN`:**
   * Shows `[Team & RBAC]`, `[Terminate Session]`, and `[Four-Eyes Approvals]`.
   * Hides `[Suspend Business]` and `[Declare Incident]`.
4. **For `FINANCE_ADMIN`:**
   * Shows `[SaaS Plans]`, `[Assign Plan]`, and `[Extend Trial]`.
   * Hides `[Team & RBAC]` and `[Operations]`.

---

## 5. Complete Checklist for Figma Deliverables

Make sure your Figma project contains the following frames/components:

- [ ] **Global Navigation Component:** Left Sidebar (with notification badges) & Top Header.
- [ ] **Screen 1:** Admin Login & 6-digit OTP MFA Modal.
- [ ] **Screen 2:** Executive Dashboard with 4 Metric Cards, Donut Chart, and Live Activity Stream.
- [ ] **Screen 3:** Business Directory Table + Store Detail Slide-over Drawer + Suspend Modal + Deletion Modal.
- [ ] **Screen 4:** Global User Directory Table + Store Affiliations Drawer + Deactivate Modal.
- [ ] **Screen 5:** Team & RBAC Table + Invite Admin Modal + Role Catalog Accordion.
- [ ] **Screen 6:** Active Sessions Table with "Terminate Session" button.
- [ ] **Screen 7:** Audit Logs Table + JSON State Diff Drawer (Before vs After comparison).
- [ ] **Screen 8:** Four-Eyes Approvals Queue + Decision Modal (with Disabled button state for self-approvals).
- [ ] **Screen 9:** System Health Latency Cards + Incidents War Room + Schedule Maintenance Modal.
- [ ] **Screen 10:** Alert Center Feed with Deduplication count badges (`Seen x42`).
- [ ] **Screen 11:** Data Export History Table + Request Export Modal.
- [ ] **Screen 12:** SaaS Plans Pricing Cards + Subscriptions Table + Extend Trial Modal.
- [ ] **Design System Sheet:** Typography, Color Palette, and Status Badges Table.
