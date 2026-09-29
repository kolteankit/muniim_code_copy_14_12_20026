# User Profile, Capabilities & Access Control Guide

This document provides a comprehensive breakdown of what an authenticated user in the Mini ERP system can **see**, **access**, and **perform**, covering personal account management, multi-business tenancy, and role-based permissions (`OWNER`, `MANAGER`, `STAFF`).

---

## 1. User Identity & Account Structure

In Mini ERP, identity is strictly separated into two layers:

1. **Global User Account (`accounts.User`)**:
   - The user's individual identity across the platform.
   - Identified by a unique `email` and UUID `id`.
   - Authenticated securely via **HttpOnly JWT cookies** (`access_token` and `refresh_token`).

2. **Tenant Membership (`tenants.BusinessMember`)**:
   - The link between a User and a specific Business.
   - A single user can own multiple businesses and belong to multiple other businesses as an employee or manager.
   - Grants a specific **Membership Role** within that business: `OWNER`, `MANAGER`, or `STAFF`.

```text
┌────────────────────────────────────────────────────────┐
│                      Global User                       │
│           (Email: user@example.com, Name)              │
└──────────────────────────┬─────────────────────────────┘
                           │
         ┌─────────────────┼─────────────────┐
         ▼                                   ▼
┌──────────────────┐               ┌──────────────────┐
│   Business A     │               │   Business B     │
│ (Role: OWNER)    │               │ (Role: STAFF)    │
│ Full Admin Power │               │ POS Billing Only │
└──────────────────┘               └──────────────────┘
```

---

## 2. What the User Can See & Do in Their Own Profile

### A. What the User Can See (`GET /api/auth/me/`)

When a user calls `GET /api/auth/me/`, the system returns two key data objects:

#### 1. Personal Identity Data (`data.user`)
Every authenticated user can see:
* **`id`**: Unique UUID identifier.
* **`name`**: Full name of the user.
* **`email`**: Registered login email address.
* **`phone`**: Contact mobile/phone number.
* **`role`**: System account type (`admin` or `staff`).
* **`is_active`**: Account status (active/deactivated).
* **`created_at`**: Date and time when the account was registered.

#### 2. Active Business Context (`data.business`)
* **When `X-Business-Id` header is omitted or no business is selected**:
  - `"business": null`
* **When `X-Business-Id: <uuid>` is sent**:
  - **`id`**: Active business UUID.
  - **`name`**: Business/Company name.
  - **`industry_type`**: Industry sector (`PHARMACY`, `GENERAL_RETAIL`, etc.).
  - **`member_role`**: User's role inside this specific business (`OWNER`, `MANAGER`, or `STAFF`).
  - **`phone`**, **`email`**, **`gstin`**, **`city`**, **`state`**: Business contact details.
  - **`logo_url`**: URL to the official business logo for printouts.

---

### B. What the User Can Edit in Their Profile (`PATCH /api/auth/me/`)

A user has full control over their personal contact information:

| Allowed to Edit | Blocked / Protected (Read-Only) |
|---|---|
| `name` (Full Name) | `id` (System UUID cannot change) |
| `phone` (Phone Number) | `role` (Cannot self-escalate role) |
| `email` (Must be unique across system) | `is_active` / `is_staff` (Security fields) |
| | `created_at` / `updated_at` (System timestamps) |

---

### C. Security & Credential Operations

* **Change Password (`POST /api/auth/change-password/`)**:
  - User submits `old_password`, `new_password`, and `confirm_password`.
  - System verifies old password, validates password strength, hashes the new password with PBKDF2, and rotates JWT tokens.
* **Session Termination (`POST /api/auth/logout/`)**:
  - Blacklists the active `refresh_token` in the database.
  - Completely clears both `access_token` and `refresh_token` HttpOnly cookies from the client browser.
* **CSRF Token Retrieval (`GET /api/auth/csrf/`)**:
  - Provides CSRF cookie for client applications to securely perform state-changing HTTP methods (`POST`, `PUT`, `PATCH`, `DELETE`).

---

## 3. Account-Level Actions (Without Selecting a Business)

Before selecting any specific business, an authenticated user can:

1. **View All My Businesses (`GET /api/tenants/my-businesses/`)**:
   - Returns a complete list of all businesses the user is currently an active member of.
   - Shows the business name, industry type, and the user's role in each business.
2. **Create a Brand New Business (`POST /api/tenants/businesses/`)**:
   - Any user can create a new business entity (e.g., a new pharmacy or retail shop).
   - Upon creation, the system automatically:
     - Sets the user as the **Legal Owner** (`business.owner = request.user`).
     - Adds a `BusinessMember` record with **`role: OWNER`**.
     - Creates the default store location (`"Main Store"`).

---

## 4. Role-Based Permissions Inside a Business

Once an `X-Business-Id: <uuid>` is passed, operations are governed by the user's role in that business:

```text
 ┌────────────────────────────────────────────────────────┐
 │                      OWNER                             │
 │   - Full Business Settings, Deletion & Legal Profile   │
 │   - Staff Invitations, Role Changes & Removal          │
 │   - Invoice Print Customization & Layouts              │
 │   └────────────────────────┬───────────────────────────┘
                              │ Includes all capabilities of
 ┌────────────────────────────▼───────────────────────────┐
 │                     MANAGER                            │
 │   - Invoice Branding & Layout Configuration            │
 │   - Inventory Adjustments & Stock Management           │
 │   - Master Catalog (Products, Categories, Units)       │
 │   - Purchases & Inward Procurement Orders              │
 │   - Financial & Stock Reports Analytics                │
 │   └────────────────────────┬───────────────────────────┘
                              │ Includes all capabilities of
 ┌────────────────────────────▼───────────────────────────┐
 │                      STAFF                             │
 │   - Point of Sale (POS) Billing & Invoicing            │
 │   - Customer Creation & Directory                      │
 │   - View Stock Balances & Product Catalog              │
 │   - Print Tax Invoices & Order PDFs                    │
 └────────────────────────────────────────────────────────┘
```

---

## 5. Detailed Capabilities Matrix by Module

### A. Business & Profile Management

| Action / Capability | Endpoint | `OWNER` | `MANAGER` | `STAFF` |
|---|---|:---:|:---:|:---:|
| View Business Profile & Contact info | `GET /api/tenants/business-profile/` | **YES** | **YES** | **YES** |
| Update Business Profile (GSTIN, Address, Phone) | `PATCH /api/tenants/business-profile/` | **YES** | NO | NO |
| Upload / Replace Official Company Logo | `POST /api/tenants/business-profile/logo/` | **YES** | NO | NO |
| Delete Business Logo | `DELETE /api/tenants/business-profile/logo/` | **YES** | NO | NO |
| Update Core Business Metadata | `PUT/PATCH /api/tenants/businesses/<id>/` | **YES** | NO | NO | (All fields editable EXCEPT `industry_type`, which is permanently locked) |
| Soft-Delete / Deactivate Business | `DELETE /api/tenants/businesses/<id>/` | **NO** | NO | NO | (Blocked for all users) |

---

### B. Team & Member Management

| Action / Capability | Endpoint | `OWNER` | `MANAGER` | `STAFF` |
|---|---|:---:|:---:|:---:|
| View Staff & Member Directory | `GET /api/tenants/members/` | **YES** | **YES** | **YES** |
| Invite / Add New Staff to Business | `POST /api/tenants/members/` | **YES** | NO | NO |
| Promote / Demote Member Role | `PUT/PATCH /api/tenants/members/<id>/` | **YES** | NO | NO |
| Revoke Staff Access (Remove Member) | `DELETE /api/tenants/members/<id>/` | **YES** | NO | NO |

---

### C. Store & Warehouse Locations

| Action / Capability | Endpoint | `OWNER` | `MANAGER` | `STAFF` |
|---|---|:---:|:---:|:---:|
| View Store / Warehouse Locations | `GET /api/tenants/locations/` | **YES** | **YES** | **YES** |
| Create New Store / Warehouse Location | `POST /api/tenants/locations/` | **YES** | **YES** | **YES** |
| Update Location Details | `PUT/PATCH /api/tenants/locations/<id>/` | **YES** | **YES** | **YES** |
| Soft-Delete Location | `DELETE /api/tenants/locations/<id>/` | **YES** | **YES** | **YES** |

---

### D. Master Catalog (Categories, Units, Products)

| Action / Capability | Endpoint | `OWNER` | `MANAGER` | `STAFF` |
|---|---|:---:|:---:|:---:|
| Search & Browse Product Catalog | `GET /api/catalog/products/` | **YES** | **YES** | **YES** |
| Create Master Product (SKU, Barcode, Pricing) | `POST /api/catalog/products/` | **YES** | **YES** | **YES** |
| Update Master Product Information | `PUT/PATCH /api/catalog/products/<id>/` | **YES** | **YES** | **YES** |
| Delete Product (Auto-clears stock balances) | `DELETE /api/catalog/products/<id>/` | **YES** | **YES** | **YES** |
| Manage Categories & Units of Measure | `/api/catalog/categories/`, `/units/` | **YES** | **YES** | **YES** |

---

### E. Inventory & Stock Control

| Action / Capability | Endpoint | `OWNER` | `MANAGER` | `STAFF` |
|---|---|:---:|:---:|:---:|
| Check Current Stock per Location | `GET /api/inventory/current-stock/` | **YES** | **YES** | **YES** |
| View Low Stock Alert Items | `GET /api/inventory/low-stock/` | **YES** | **YES** | **YES** |
| View Complete Stock Movement Audit Ledger | `GET /api/inventory/history/` | **YES** | **YES** | **YES** |
| Manual Stock Inward / Outward Entry | `/api/inventory/stock-in/`, `/stock-out/` | **YES** | **YES** | **YES** |
| Physical Stock Count Adjustment | `POST /api/inventory/stock-adjustment/` | **YES** | **YES** | **YES** |
| View & Manage Batches (Lots & Expiry) | `/api/inventory/batches/` | **YES** | **YES** | **YES** |

---

### F. Procurement & Purchases

| Action / Capability | Endpoint | `OWNER` | `MANAGER` | `STAFF` |
|---|---|:---:|:---:|:---:|
| List & Search Purchase Orders | `GET /api/purchases/` | **YES** | **YES** | **YES** |
| Create Purchase Order Header | `POST /api/purchases/` | **YES** | **YES** | **YES** |
| Add Inward Line Items (Auto-increments stock) | `POST /api/purchase-items/` | **YES** | **YES** | **YES** |
| Download Formatted Purchase Order PDF | `GET /api/purchases/<id>/pdf/` | **YES** | **YES** | **YES** |
| Delete Purchase Item (Reverses added stock) | `DELETE /api/purchase-items/<id>/` | **YES** | **YES** | **YES** |
| Cancel Purchase (Reverses all stock) | `DELETE /api/purchases/<id>/` | **YES** | **YES** | **YES** |

---

### G. Point of Sale (POS) & Sales Invoicing

| Action / Capability | Endpoint | `OWNER` | `MANAGER` | `STAFF` |
|---|---|:---:|:---:|:---:|
| Browse & Search Sales Invoices | `GET /api/invoices/` | **YES** | **YES** | **YES** |
| Create Invoice Header | `POST /api/invoices/` | **YES** | **YES** | **YES** |
| Add Sale Items (Auto-deducts inventory) | `POST /api/invoice-items/` | **YES** | **YES** | **YES** |
| Download Branded Tax Invoice PDF | `GET /api/invoices/<id>/pdf/` | **YES** | **YES** | **YES** |
| Delete Invoice Item (Restores stock) | `DELETE /api/invoice-items/<id>/` | **YES** | **YES** | **YES** |
| Cancel / Delete Invoice | `DELETE /api/invoices/<id>/` | **NO** | NO | NO | (Blocked for all users to protect tax & audit trail) |
| View Invoice Print Settings | `GET /api/invoice-settings/` | **YES** | **YES** | **YES** |
| Customize Invoice Branding & Layout | `PUT/PATCH /api/invoice-settings/` | **YES** | **YES** | NO |

---

### H. Customers & Suppliers (CRM & Vendors)

| Action / Capability | Endpoint | `OWNER` | `MANAGER` | `STAFF` |
|---|---|:---:|:---:|:---:|
| Search & List Customers / Suppliers | `/api/customers/`, `/api/suppliers/` | **YES** | **YES** | **YES** |
| Create Customer / Supplier Record | `POST /api/customers/`, `/api/suppliers/` | **YES** | **YES** | **YES** |
| Update Partner Information | `PUT/PATCH /api/customers/<id>/`, ... | **YES** | **YES** | **YES** |
| Soft-Delete Partner (Protected if invoices/POs exist) | `DELETE /api/customers/<id>/`, ... | **YES** | **YES** | **YES** |

---

### I. Business Analytics & Reports

| Action / Capability | Endpoint | `OWNER` | `MANAGER` | `STAFF` |
|---|---|:---:|:---:|:---:|
| Dashboard Summary KPIs (Sales, Revenue, Items) | `GET /api/reports/dashboard-summary/` | **YES** | **YES** | **YES** |
| Today's Sales Revenue & Invoices | `GET /api/reports/today-sales/` | **YES** | **YES** | **YES** |
| Monthly Sales Analytics Breakdown | `GET /api/reports/monthly-sales/` | **YES** | **YES** | **YES** |
| Top-Selling Products Performance | `GET /api/reports/top-selling-products/` | **YES** | **YES** | **YES** |
| Stock Valuation & Reorder Analysis | `GET /api/reports/stock-report/` | **YES** | **YES** | **YES** |
| Recent Invoices Feed | `GET /api/reports/recent-invoices/` | **YES** | **YES** | **YES** |

---

### J. Pharmacy Vertical (`industry_type == PHARMACY`)

> **Access Rule**: All routes under `/api/pharmacy/` enforce `IsPharmacyBusiness`. If the selected business has `industry_type = GENERAL_RETAIL`, requests will be rejected with `HTTP 403 Forbidden` regardless of the user's role.

| Action / Capability | Endpoint | `OWNER` | `MANAGER` | `STAFF` |
|---|---|:---:|:---:|:---:|
| View Medicine Profiles (Dosage, Schedule H/X) | `GET /api/pharmacy/medicine-profiles/` | **YES** | **YES** | **YES** |
| Create / Edit Medicine Clinical Metadata | `POST /api/pharmacy/medicine-profiles/` | **YES** | **YES** | **YES** |
| Track Batches by Earliest Expiry (FEFO Rule) | `GET /api/pharmacy/batches/` | **YES** | **YES** | **YES** |
| Register Clinical Batches (MRP, Expiry) | `POST /api/pharmacy/batches/` | **YES** | **YES** | **YES** |
| Record & Search Doctor Prescriptions | `/api/pharmacy/prescriptions/` | **YES** | **YES** | **YES** |

---

## 6. What Causes Access Errors? (Quick Troubleshooting)

| Error Code | Error Message / Reason | Solution |
|---|---|---|
| **401 Unauthorized** | Missing or expired JWT cookie | Call `POST /api/auth/login/` or `POST /api/auth/refresh/` |
| **403 Forbidden** | `"You are not a member of this business, or no business was specified."` | Add header `X-Business-Id: <business_uuid>` of a business you belong to |
| **403 Forbidden** | `"You must be an owner of this business to perform this action."` | Action requires `OWNER` role (e.g. member invitations, logo updates, business profile edit) |
| **403 Forbidden** | `"Pharmacy endpoints are only accessible to businesses registered with industry type 'PHARMACY'."` | Select or create a business with `industry_type = PHARMACY` |
| **404 Not Found** | Object not found in this business | Entities (products, customers, invoices) are isolated per business. Verify you are using the correct `X-Business-Id` |
| **409 Conflict** | `"Cannot delete customer/supplier with existing transactions."` | Customer or supplier has active sales invoices or purchases and cannot be removed |
