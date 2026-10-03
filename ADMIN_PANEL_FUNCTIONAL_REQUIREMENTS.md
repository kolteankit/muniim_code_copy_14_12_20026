# Muniim ERP – Admin Panel Functional Requirements Document

**Document Title:** Muniim ERP – Admin Panel Functional Requirements Document  
**Version:** 2.0.0  
**Target Architecture:** Django 6.0 REST Framework / Multi-Tenant SaaS ERP  
**Target Audience:** Development Leads, Backend/Frontend Engineers, QA Engineers, Product Managers  
**Status:** Approved Functional Baseline Specification  

---

## 1. Document Overview

### 1.1 Purpose
This Functional Requirements Document (FRD) defines the complete specifications, business logic, authorization boundaries, and data contracts for the **Muniim ERP Admin Panel**. It serves as the primary technical specification for engineering teams implementing the admin interface and integrating with the Django REST Framework backend.

### 1.2 Scope
This document covers both administrative planes of the system:
1. **Platform Control Center (Platform Super Admin)**: Global governance across all multi-tenant businesses, global user directories, platform RBAC, subscription billing, operational telemetry, Four-Eyes approval mechanisms, and statutory compliance audit trails.
2. **Tenant ERP Admin (Business Admin & Staff)**: Tenant-isolated daily commercial operations, including product master catalogs, multi-branch inventory balances, batch & expiry monitoring, procurement purchases, customer/supplier CRM, fast POS invoicing, GST calculations, thermal/A4 invoice template customization, and business analytics.

### 1.3 Target Users & Personas
* **Platform Super Admin (`PLATFORM_OWNER`, `SECURITY_ADMIN`, etc.)**: Operates the multi-tenant platform infrastructure, monitors global system health, manages subscription plans, reviews dual-custody requests, and performs forensic audits.
* **Business Owner / Store Admin (`OWNER`)**: Legal administrator of a store tenant. Configures business profile, GSTIN, legal name, official logo/UPI QR codes, multi-branch store locations, invites staff, assigns roles, configures invoice print templates, and reviews financial statements.
* **Store Manager (`MANAGER`)**: Manages master catalog items, performs physical stock audit reconciliations, handles procurement purchase bills, manages vendor relations, and reviews inventory/sales analytics.
* **Store Staff / Cashier (`STAFF`)**: Conducts front-desk POS billing, looks up product barcodes, registers walk-in retail customers, and prints tax invoices.

### 1.4 Admin Panel Objective
To provide a reliable, role-governed, audit-compliant ERP interface that guarantees data isolation across businesses, enforces strict double-entry inventory integrity, ensures GST compliance, and prevents stock/tax anomalies.

---

## 2. Admin Roles & Permissions

Muniim ERP enforces a two-layer security model:
1. **Global Identity (`accounts.User`)**: System-wide authentication entity.
2. **Tenant Membership (`tenants.BusinessMember`)**: Contextual role binding within an active business tenant (`X-Business-Id` header).

```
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

### 2.1 Role Definitions & Capabilities

| Role Level | Role Code | Scope | Primary Capabilities & Boundaries |
| :--- | :--- | :--- | :--- |
| **Super Admin** | `PLATFORM_OWNER`, `SECURITY_ADMIN`, `OPERATIONS_ADMIN`, etc. | Global Platform | Full visibility across all businesses, tenant lifecycle management (suspend, reactivate, trial extension), platform RBAC, system alerts, dual-custody approvals, global audit trails. Cannot alter tenant sales ledger directly. |
| **Business Owner** | `OWNER` | Tenant-Scoped | Complete ownership of the business profile, GSTIN, legal name, official logo/QR uploads, branch locations, staff invitation & role assignment, invoice print templates, and full financial reporting. |
| **Business Manager** | `MANAGER` | Tenant-Scoped | Catalog CRUD (products, categories, units), inventory adjustments, stock reconciliation, purchase bills, supplier management, customer management, invoice template styling, and financial reports. |
| **Store Staff** | `STAFF` | Tenant-Scoped | POS invoice generation, customer registration, catalog browsing, stock level queries, invoice PDF generation. Cannot modify business profile, delete products, adjust master stock balances, or invite team members. |

### 2.2 Granular Permissions Matrix

| Module / Action | Super Admin | Business Owner (`OWNER`) | Store Manager (`MANAGER`) | Store Staff (`STAFF`) |
| :--- | :---: | :---: | :---: | :---: |
| **View Global Businesses** | ✅ | ❌ | ❌ | ❌ |
| **Suspend / Reactivate Tenant** | ✅ | ❌ | ❌ | ❌ |
| **Manage SaaS Plans / Subscriptions** | ✅ | ❌ | ❌ | ❌ |
| **View Tenant Business Profile** | ✅ | ✅ | ✅ (Read-Only) | ✅ (Read-Only) |
| **Edit Business Profile & GSTIN** | ❌ | ✅ | ❌ | ❌ |
| **Upload / Delete Store Logo & QR** | ❌ | ✅ | ❌ | ❌ |
| **Invite / Edit / Remove Staff** | ❌ | ✅ | ❌ | ❌ |
| **Manage Branch Locations** | ❌ | ✅ | ✅ | ✅ (Read-Only) |
| **Product & Category CRUD** | ❌ | ✅ | ✅ | ✅ (Read-Only) |
| **Stock Adjustments & Write-Offs** | ❌ | ✅ | ✅ | ❌ |
| **Batch / Expiry Management** | ❌ | ✅ | ✅ | ✅ (Read-Only) |
| **Create Purchase Inward Bills** | ❌ | ✅ | ✅ | ✅ |
| **Create POS Invoices** | ❌ | ✅ | ✅ | ✅ |
| **Cancel Invoice (Reverses Stock)** | ❌ | ❌ (Hard Blocked) | ❌ (Hard Blocked) | ❌ (Hard Blocked) |
| **Customize Invoice Print Branding** | ❌ | ✅ | ✅ | ❌ |
| **View Financial & Sales Reports** | ❌ | ✅ | ✅ | ✅ (Basic) |

---

## 3. Admin Panel Navigation / Sidebar Structure

```
TENANT ERP ADMIN SIDEBAR                    PLATFORM SUPER ADMIN SIDEBAR
├── 📊 Dashboard                            ├── 🌐 Global Dashboard
├── 📦 Catalog                              ├── 🏢 Businesses (Tenants)
│   ├── Products                            ├── 👥 Global User Directory
│   ├── Categories                          ├── 🛡️ Platform RBAC & Operators
│   └── Units of Measure                    ├── 📜 Compliance Audit Logs
├── 🏬 Inventory                            ├── 🔐 Four-Eyes Approvals
│   ├── Current Stock Balance               ├── 💳 SaaS Plans & Subscriptions
│   ├── Batch & Expiry Tracker              ├── 🩺 System Health & Incidents
│   ├── Stock Adjustments                   └── 📥 Data Export Center
│   └── Stock Ledger (History)
├── 📥 Purchases (Procurement)
│   ├── Purchase Bills
│   └── Suppliers
├── 🛒 Sales & POS
│   ├── Sales Invoices
│   └── Customers
├── 🧾 Invoices & Templates
├── 📈 Reports & Analytics
├── 💊 Pharmacy Compliance (Conditional)
├── 🏢 Business Profile
└── ⚙️ Settings
```

### 3.1 Sidebar Module Details

| Sidebar Module | Purpose | Allowed Roles | Main Actions | API / Backend Dependency | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Dashboard** | Executive operational summary | `OWNER`, `MANAGER`, `STAFF` | Date filtering, KPI review, low-stock drill-down | `GET /api/reports/dashboard-summary/`, `/today-sales/` | **Implemented** |
| **Products / Catalog** | Master SKU & barcode management | `OWNER`, `MANAGER`, `STAFF` | Product CRUD, barcode scan, pricing, UOM binding | `GET/POST /api/catalog/products/`, `/categories/`, `/units/` | **Implemented** |
| **Categories** | Product taxonomy classification | `OWNER`, `MANAGER` | Add/Edit taxonomy categories | `GET/POST /api/catalog/categories/` | **Implemented** |
| **Units (UOM)** | Units of measurement | `OWNER`, `MANAGER` | Configure PCS, KG, STRIP, BOX | `GET/POST /api/catalog/units/` | **Implemented** |
| **Inventory Stock** | Multi-location physical inventory | `OWNER`, `MANAGER`, `STAFF` | Stock lookup, low-stock warning, branch balance | `GET /api/inventory/current-stock/`, `/low-stock/` | **Implemented** |
| **Stock Adjustments** | Audit count variance reconciliation | `OWNER`, `MANAGER` | Manual stock count adjustments with audit reasons | `POST /api/inventory/stock-adjustment/`, `/stock-in/` | **Implemented** |
| **Batch & Expiry** | Lot number & expiry tracking | `OWNER`, `MANAGER`, `STAFF` | Expiry monitoring, FEFO batch inspection | `GET/POST /api/inventory/batches/` | **Implemented** |
| **Stock Ledger** | Double-entry stock audit trail | `OWNER`, `MANAGER` | Trace all inward/outward inventory transactions | `GET /api/inventory/history/` | **Implemented** |
| **Purchases** | Inward vendor procurement | `OWNER`, `MANAGER`, `STAFF` | Inward bill entry, PDF download, auto-stocking | `GET/POST /api/purchases/`, `/api/purchases/{id}/pdf/` | **Implemented** |
| **Suppliers** | Vendor CRM directory | `OWNER`, `MANAGER`, `STAFF` | Supplier CRUD, GSTIN check, purchase history | `GET/POST /api/suppliers/` | **Implemented** |
| **Sales / POS** | Point-of-Sale billing engine | `OWNER`, `MANAGER`, `STAFF` | Bill checkout, barcode lookup, auto-deplete stock | `GET/POST /api/invoices/`, `/api/invoice-items/` | **Implemented** |
| **Customers** | Client CRM directory | `OWNER`, `MANAGER`, `STAFF` | Customer CRUD, contact info, sales history | `GET/POST /api/customers/` | **Implemented** |
| **Invoices & Print** | Invoice history & branding | `OWNER`, `MANAGER`, `STAFF` | Download A4/Thermal PDF, configure headers/UPI | `GET /api/invoices/`, `/api/invoice-settings/` | **Implemented** |
| **Pharmacy Module** | Clinical schedule & Rx registry | `OWNER`, `MANAGER`, `STAFF` | Schedule H1/X drug tracking, doctor prescription entry | `GET/POST /api/pharmacy/medicine-profiles/`, `/prescriptions/` | **Implemented** *(Active if `features.has_prescriptions=True`)* |
| **Reports** | Business financial intelligence | `OWNER`, `MANAGER` | Export sales, inventory valuation, monthly trends | `GET /api/reports/monthly-sales/`, `/stock-report/` | **Implemented** |
| **Team / Users** | Staff accounts & memberships | `OWNER` | Invite staff, role change, revoke access | `GET/POST /api/tenants/members/` | **Implemented** |
| **Business Profile** | Legal entity, GSTIN & branding | `OWNER` (Edit), Others (View) | Update address, GSTIN, upload logo & UPI QR | `GET/PATCH /api/tenants/business-profile/`, `/logo/`, `/qr-code/` | **Implemented** |
| **Locations / Stores** | Multi-branch store management | `OWNER`, `MANAGER` | Add warehouse/store, toggle default store | `GET/POST /api/tenants/locations/` | **Implemented** |
| **Audit Logs** | Tenant-level activity timeline | `OWNER` | View user activity diffs and actions | *Future Scope / To Be Confirmed for Tenant ERP* *(Implemented in Platform Admin)* | **Future Scope** |
| **GST Return Filing** | Direct GSTR-1 / GSTR-3B JSON | `OWNER` | Download GST summary report & tax JSON | *Future Scope / To Be Confirmed* | **Future Scope** |

---

## 4. Dashboard Specifications

### 4.1 Implemented Functionality
* **Today's Sales KPI Card**: Shows total gross sales and bill count for current calendar day (`GET /api/reports/today-sales/`).
* **Monthly Sales Performance Card**: Aggregates month-to-date gross sales and total invoice count (`GET /api/reports/monthly-sales/`).
* **Top-Selling Products Widget**: Lists top 10 products sorted by revenue generation (`GET /api/reports/top-selling-products/`).
* **Stock Valuation Metric**: Real-time total active product count and inventory balance values (`GET /api/reports/stock-report/`).
* **Low-Stock Alert Feed**: Products where current on-hand quantity $\le$ configured `reorder_level` (`GET /api/inventory/low-stock/`).
* **Recent Invoices Stream**: Real-time tabular stream of last 10 generated sales invoices (`GET /api/reports/recent-invoices/`).
* **Location Filter**: Filters all dashboard metrics by specific branch location (`location_id`).

### 4.2 Future Dashboard Functionality (Marked as Future Scope)
* **Gross Profit Margin KPI Widget**: `(Selling Price - Purchase Cost) / Revenue` calculation.
* **Accounts Receivable Aging Card**: Breakdown of unpaid/partial bills by age bucket (0-30, 31-60, 61-90+ days).
* **Live WebSocket Event Stream**: Instant push updates on new bill generation without manual refresh.

---

## 5. Business / Tenant Management

### 5.1 Business Lifecycle & Switching
* **List Accessible Businesses**: `GET /api/tenants/my-businesses/` returns all businesses where the user has active membership.
* **Create New Business**: `POST /api/tenants/businesses/` automatically:
  1. Instantiates `Business` with `owner = request.user`.
  2. Creates `BusinessMember` with role `OWNER`.
  3. Creates default primary location (`"Main Store"`).
  4. Creates default `InvoiceSettings`.
* **Tenant Isolation**: Every tenant API call requires `X-Business-Id: <UUID>` header. The backend validates user membership via `IsBusinessMember` permission class.

### 5.2 Business Entity Fields

| Field Name | Type | Required | Validation / Rules | Description |
| :--- | :--- | :---: | :--- | :--- |
| `name` | String (150) | Yes | 2–150 chars | Legal/Trade name printed on invoices |
| `industry_type` | Choice | Yes | `GENERAL_RETAIL`, `PHARMACY`, `FMCG_GROCERY`, `APPAREL`, `ELECTRONICS`, `RESTAURANT` | Permanent sector; configures default feature toggles |
| `phone` | String (20) | No | Valid phone format | Store contact number |
| `email` | Email | No | Valid email format | Business email address |
| `website` | URL (255) | No | Valid URL | Company website URL |
| `address_line1` | String (200) | No | Max 200 chars | Street address |
| `address_line2` | String (200) | No | Max 200 chars | Suite / Landmark |
| `city` | String (100) | No | Max 100 chars | City |
| `state` | String (100) | No | Max 100 chars | Place of Supply state (CGST+SGST vs IGST) |
| `pincode` | String (10) | No | 6-digit postal code | Postal PIN code |
| `gstin` | String (20) | No | 15-character GSTIN | Goods & Services Tax Identification Number |
| `currency` | String (10) | Yes | Default: `'INR'` | Currency ISO code |
| `timezone` | String (50) | Yes | Default: `'Asia/Kolkata'` | Timezone for reporting schedules |
| `logo` | File / URL | No | Image file ($\le 5\text{MB}$) | Official logo for invoice printing |
| `qr_code` | File / URL | No | Image file ($\le 5\text{MB}$) | Dynamic UPI QR code for invoice footer |
| `features` | JSON | No | Key-value booleans | Feature flags: `track_batches`, `track_expiry`, `has_prescriptions` |

---

## 6. User & Staff Management

### 6.1 Team Directory & Roles
* **List Members**: `GET /api/tenants/members/` lists all active staff members in the current business.
* **Invite / Add Member**: `POST /api/tenants/members/` associates an existing user to the business with role `MANAGER` or `STAFF`.
* **Update Member Role**: `PATCH /api/tenants/members/{id}/` promotes or demotes a member's role (`OWNER` only).
* **Revoke Member Access**: `DELETE /api/tenants/members/{id}/` soft-deactivates membership (`is_active=False`).

### 6.2 User Profile & Security Settings
* **Inspect Current Profile**: `GET /api/auth/me/` returns user identity (`name`, `email`, `phone`) and active business context.
* **Edit Profile**: `PATCH /api/auth/me/` updates personal `name`, `phone`, and `email`.
* **Change Password**: `POST /api/auth/change-password/` validates `old_password`, hashes new password with PBKDF2, and rotates JWT tokens.

---

## 7. Product / Catalog Management

### 7.1 Catalog Architecture
The catalog contains **Categories**, **Units of Measure (UOM)**, and **Products**.

```
┌────────────────────────────────────────────────────────┐
│                        Category                        │
│             (e.g., "Pharmaceuticals / Tablets")        │
└──────────────────────────┬─────────────────────────────┘
                           │
                           ▼
┌──────────────────┐               ┌──────────────────┐
│       Unit       │               │     Product      │
│ (e.g., "STRIP")  │◄──────────────┤ Name: Dolo 650mg │
└──────────────────┘               │ SKU: PRD-000042  │
                                   │ Barcode: 8901234 │
                                   │ Price: ₹ 30.00   │
                                   └──────────────────┘
```

### 7.2 Product Data Specifications

| Field Name | Type | Mandatory | Default | Validation & Rules |
| :--- | :--- | :---: | :---: | :--- |
| `name` | String (150) | Yes | — | Product trade name (e.g. "Dolo 650 Tablet") |
| `category` | FK (Category) | Yes | — | Must reference an active category within the same business |
| `unit` | FK (Unit) | Yes | — | Must reference an active unit within the same business |
| `sku` | String (50) | No | `PRD-XXXXXX` | Auto-generated sequentially if omitted; unique per business |
| `barcode` | String (50) | No | `null` | Scannable EAN/UPC barcode; unique per business |
| `purchase_price` | Decimal(12,2) | Yes | `0.00` | Default cost rate used in Purchase Orders and margin analytics |
| `selling_price` | Decimal(12,2) | Yes | `0.00` | Standard retail rate charged during POS checkout |
| `mrp` | Decimal(12,2) | No | `0.00` | Maximum Retail Price printed on packaging |
| `reorder_level` | Integer | No | `10` | Minimum threshold triggering low-stock warnings |
| `tracking_type` | Choice | Yes | `STANDARD` | `STANDARD`, `BATCH_EXPIRY`, `SERIAL` |
| `description` | Text | No | `null` | Specifications, package details, or instructions |
| `attributes` | JSON | No | `{}` | Extensible attributes (e.g., HSN code, GST tax slab %, brand, size) |

---

## 8. Inventory Management

### 8.1 Dual-Entry Inventory Architecture
Every inventory quantity modification writes an immutable `StockMovement` entry and updates aggregated `StockBalance`.

```
                    ┌─────────────────────────┐
                    │      Stock Action       │
                    │  (Purchase / POS / Adj) │
                    └────────────┬────────────┘
                                 │
                 ┌───────────────┴───────────────┐
                 ▼                               ▼
     ┌───────────────────────┐       ┌───────────────────────┐
     │     StockMovement     │       │     StockBalance      │
     │   (Immutable Ledger)  │       │  (On-Hand Per Branch) │
     │  - Before / After Qty │       │  - Real-time Qty      │
     │  - Source Entity ID   │       │  - Reserved Qty       │
     └───────────────────────┘       └───────────────────────┘
```

### 8.2 Inventory Operations
1. **Current Stock Inquiry (`GET /api/inventory/current-stock/`)**: Returns real-time on-hand stock per product and branch location.
2. **Batch & Expiry Management (`GET/POST /api/inventory/batches/`)**:
   * Tracks `batch_number`, `expiry_date`, `manufacture_date`, `purchase_price`, `selling_price`, `mrp`, and `current_quantity`.
   * Enforces **FEFO (First Expired, First Out)** allocation during billing.
3. **Manual Stock Inward (`POST /api/inventory/stock-in/`)**: Adds quantity with type `ADJUSTMENT_IN`.
4. **Manual Stock Outward (`POST /api/inventory/stock-out/`)**: Depletes quantity with type `ADJUSTMENT_OUT`.
5. **Stock Count Reconciliation (`POST /api/inventory/stock-adjustment/`)**: Takes `new_stock` count, computes delta ($\pm\Delta$), and writes reconciliation ledger entry.
6. **Stock Movement Ledger (`GET /api/inventory/history/`)**: Filterable timeline of all stock changes by date, product, location, and movement type.

### 8.3 Pharmacy-Specific Inventory vs General Inventory

| Capability | General Retail Inventory | Pharmacy & Healthcare Inventory |
| :--- | :--- | :--- |
| **Tracking Model** | Standard SKU balance | Batch lot number + Expiry date mandatory |
| **Stock Allocation** | FIFO or General Quantity decrement | Strict FEFO (First Expired First Out) |
| **Drug Schedule** | N/A | Schedule H, H1, X, Narcotic classification |
| **Prescription Binding** | N/A | Mandatory Doctor Rx linked to invoice before checkout |
| **Near-Expiry Warning** | Configurable (e.g. 90 days) | Critical quarantine ($<30$ days) alert blocks POS sale |

---

## 9. Purchase Management (Procurement)

### 9.1 Purchase Flow & Auto-Stocking
1. **Create Purchase Bill (`POST /api/purchases/`)**:
   * Header captures `supplier`, `location`, `purchase_date`, `notes`, and invoice discounts.
   * Line items capture `product`, `batch_number` (optional/auto-created), `expiry_date`, `quantity`, `unit_price`, and `tax_amount`.
2. **Automatic Stock Inward**:
   * When `status: "RECEIVED"`, the system automatically creates or updates the `Batch` and records `StockMovement(movement_type='PURCHASE_IN')`.
   * The receiving branch `StockBalance` increments immediately.
3. **Purchase Order PDF (`GET /api/purchases/{id}/pdf/`)**: Generates a formatted procurement voucher with vendor GSTIN, line-item tax details, and total payable amount.
4. **Cancellation (`DELETE /api/purchases/{id}/`)**: Soft-deletes the purchase and reverses the inward stock.

---

## 10. Supplier Management

* **CRUD Endpoints**: `/api/suppliers/`
* **Auto Code**: Auto-generated as `SUP-000001` if omitted.
* **Fields**: `name`, `supplier_code`, `email`, `phone`, `gst_number`, `address`, `city`, `state`, `pincode`, `country`.
* **Purchase History**: Drill-down lists all procurement bills generated against this vendor.
* **Outstanding Balances**: *Future Scope / To Be Confirmed (Accounts Payable module)*.

---

## 11. Sales Management & Point-of-Sale (POS)

### 11.1 Sales Checkout Flow
1. **Cashier / Staff initiates sale** via POS interface.
2. **Barcode Scan / Search**: Finds item by barcode, SKU, or name.
3. **Batch Selection**: If batch-tracked, the system selects the earliest expiring batch (FEFO) with available stock.
4. **Prescription Verification**: If the item has `requires_prescription=True`, cashier must link a valid `Prescription` record.
5. **Invoice Creation (`POST /api/invoices/`)**:
   * Header: `customer` (optional for walk-ins), `location`, `invoice_date`, `payment_status` (`PAID`, `PARTIAL`, `UNPAID`).
   * Items: `product`, `batch`, `quantity`, `unit_price`, `discount_amount`, `tax_amount`.
6. **Automatic Stock Depletion**:
   * The system validates that `current_quantity >= sale_quantity`.
   * Batches are decremented and `StockMovement(movement_type='SALE_OUT')` is recorded.
   * `StockBalance` is decremented in the selling store.

---

## 12. Customer Management

* **CRUD Endpoints**: `/api/customers/`
* **Auto Code**: Auto-generated as `CUST-000001`.
* **Fields**: `name`, `customer_code`, `email`, `phone`, `gst_number` (for B2B buyers), `address`, `city`, `state`, `pincode`.
* **Sales Ledger**: All invoices linked to the customer are retrievable for statements.
* **Credit Ledger / Outstanding**: *Future Scope / To Be Confirmed*.

---

## 13. Invoice Management & Custom Branding

### 13.1 Invoice Settings & Print Layout Customization
Each business can customize its invoice layout via `GET/PUT /api/invoice-settings/`:

| Configuration Key | Allowed Values | Default | Purpose |
| :--- | :--- | :---: | :--- |
| `show_logo` | `true`, `false` | `true` | Toggle company logo in invoice header |
| `logo_position` | `LEFT`, `CENTER`, `RIGHT` | `LEFT` | Logo header alignment |
| `logo_size` | `SMALL`, `MEDIUM`, `LARGE` | `MEDIUM` | Scale of logo on PDF ($60\times 40$ to $130\times 75$) |
| `show_business_name` | `true`, `false` | `true` | Show business legal trade name |
| `show_address` | `true`, `false` | `true` | Include store street address |
| `show_phone` / `show_email`| `true`, `false` | `true` | Show contact info |
| `show_website` | `true`, `false` | `true` | Show web address |
| `show_gstin` | `true`, `false` | `true` | Show 15-digit GSTIN (statutory for tax invoices) |
| `invoice_prefix` | String (20) | `INV` | Prefix for sequential invoice codes (`INV-2026-000001`) |
| `footer_message` | String (255) | `'Thank you...'` | Custom thank-you / return policy tagline |
| `terms_and_conditions` | Text | `null` | Legal warranty/disclaimer printed in footer |

### 13.2 Invoice PDF Generation (`GET /api/invoices/{id}/pdf/`)
The backend generates downloadable PDF tax invoices featuring:
* Official business logo (loaded from Cloudinary CDN).
* Dynamic UPI QR Code for instant mobile payments.
* Complete line-item breakdown (HSN, Batch, Expiry, Rate, Disc, Tax, Total).
* Full CGST + SGST or IGST tax table.

---

## 14. GST / Tax Management

### 14.1 Current GST Implementation
* **Product-Level GST Rate**: Stored inside `Product.attributes` JSON (e.g. `{"gst_rate": 18, "hsn_code": "300490"}`).
* **Invoice-Level Calculation**:
  $$\text{Line Taxable Value} = (\text{Quantity} \times \text{Unit Price}) - \text{Discount Amount}$$
  $$\text{Line Tax Amount} = \text{Line Taxable Value} \times \left(\frac{\text{GST \%}}{100}\right)$$
  $$\text{Line Total} = \text{Line Taxable Value} + \text{Line Tax Amount}$$
* **Intra-State vs Inter-State Tax Determination**:
  * **Intra-State Sale** (Store State == Customer State): Split evenly into **CGST** ($\frac{1}{2}$ rate) and **SGST** ($\frac{1}{2}$ rate).
  * **Inter-State Sale** (Store State $\ne$ Customer State): Applied as full **IGST** rate.
  * **Unregistered Walk-in Retail**: Treated as Intra-State CGST + SGST.

### 14.2 Future Scope / To Be Confirmed
* Direct NIC e-Way Bill and e-Invoice API integration (IRN generation).
* Direct GST portal filing export (GSTR-1 JSON schema).

---

## 15. Business Profile Management

* **Inspect Profile**: `GET /api/tenants/business-profile/`
* **Update Profile**: `PATCH /api/tenants/business-profile/` (Restricted to `OWNER`).
* **Logo Management**:
  * `POST /api/tenants/business-profile/logo/` (multipart upload).
  * `DELETE /api/tenants/business-profile/logo/` (clears logo).
* **UPI QR Management**:
  * `POST /api/tenants/business-profile/qr-code/` (multipart upload).
  * `DELETE /api/tenants/business-profile/qr-code/` (clears QR).
* **Editable Fields**: `name`, `phone`, `email`, `website`, `address_line1`, `address_line2`, `city`, `state`, `pincode`, `gstin`, `currency`, `timezone`.
* **Permanent Non-Editable Field**: `industry_type` (permanently locked upon creation).

---

## 16. Reports & Analytics

| Report Name | Endpoint | Key Filters | Primary Data Columns | Export Formats |
| :--- | :--- | :--- | :--- | :--- |
| **Today's Sales Report** | `GET /api/reports/today-sales/` | Location | Total Revenue, Bill Count, Invoices list (Number, Customer, Amount, Status) | PDF, CSV *(Future)* |
| **Monthly Sales Report** | `GET /api/reports/monthly-sales/` | Month, Year, Location | Month, Year, Total Sales, Total Invoices, Invoices Breakdown | PDF, CSV *(Future)* |
| **Top-Selling Products** | `GET /api/reports/top-selling-products/` | Date Range, Location | Product Name, SKU, Category, Total Quantity Sold, Total Revenue | CSV *(Future)* |
| **Stock Valuation Report** | `GET /api/reports/stock-report/` | Location, Category, Low-Stock | Product Name, SKU, Current Stock, Purchase Value, Retail Value, Reorder Status | CSV *(Future)* |
| **Recent Invoices Report** | `GET /api/reports/recent-invoices/` | Location | Invoice Number, Customer, Total Amount, Date, Payment Status | View Only |
| **GST Tax Summary Report** | *To Be Mapped* | Month, Quarter, Year | Taxable Value, CGST Amount, SGST Amount, IGST Amount, Total Tax Collected | CSV, JSON *(Future)* |

---

## 17. Search, Filter & Pagination Standards

### 17.1 Standard Search Behavior
* Search inputs trigger with 300ms debounce.
* Target search fields: `name`, `sku`, `barcode`, `invoice_number`, `purchase_number`, `phone`.

### 17.2 Standard Pagination Schema
Standard pagination parameters: `?page=1&page_size=10` (Default `page_size=10`, Max `page_size=100`).

```json
{
  "count": 142,
  "total_pages": 15,
  "current_page": 1,
  "next_page": 2,
  "previous_page": null,
  "results": [ ... ]
}
```

### 17.3 Filter & Sort Rules
* **Status Filter**: Standard dropdown (`ALL`, `ACTIVE`, `INACTIVE`, `PAID`, `UNPAID`).
* **Date Range Picker**: `from_date=YYYY-MM-DD&to_date=YYYY-MM-DD`.
* **Clear Filters**: Resets all query parameters to default page 1 without reload.
* **Empty State**: Explicit UI state with a contextual call-to-action button when no records match.

---

## 18. Status & UI States

1. **Loading State**: Skeleton loaders for tables and KPI cards; spinning spinner on buttons during mutation.
2. **Empty State**: Informative icon, friendly headline, description, and primary CTA (e.g. *"No products found. Create your first product"*).
3. **Success State**: Non-blocking toast notification (top-right, auto-dismiss in 4s) with green accent.
4. **Validation Error State**: Form field highlights with red border and micro-copy below the input.
5. **Permission Denied (403)**: Modal or banner stating *"Access Restricted. Contact your Business Owner for permissions."*
6. **Unauthorized (401)**: Intercepted by frontend auth guard $\rightarrow$ redirects to `/login` with return URL.
7. **Destructive Action Confirmation**: Red modal requiring explicit confirmation before deleting or deactivating records.

---

## 19. Audit / Activity Logs

* **Platform Control Plane Audit Logs (`platform_admin.models.PlatformAuditLog`)**:
  * **Status**: **Fully Implemented**.
  * **Captured Data**: `actor_email`, `actor_role`, `category`, `action`, `risk_level`, `target_type`, `target_id`, `before_state` vs `after_state` JSON diff, IP address, user agent, timestamp.
* **Tenant ERP User Activity Feed**:
  * **Status**: **Future Scope / To Be Confirmed**.
  * Planned for tracking staff stock manual adjustments, discount overrides, and price changes.

---

## 20. API / Backend Mapping Table

| Module | Endpoint | Method | Purpose | Auth | Role | Business Header | Request Payload | Response Data |
| :--- | :--- | :---: | :--- | :--- | :--- | :---: | :--- | :--- |
| **Auth** | `/api/auth/login/` | `POST` | User login & cookie set | None | Any | Optional | `{"email", "password"}` | User profile & token cookies |
| **Auth** | `/api/auth/me/` | `GET` | Get logged-in user info | JWT | Any | Optional | None | User details & active business |
| **Tenants** | `/api/tenants/my-businesses/` | `GET` | List user businesses | JWT | Any | No | None | Array of business tenant objects |
| **Tenants** | `/api/tenants/businesses/` | `POST` | Create new business | JWT | Any | No | `{"name", "industry_type", ...}` | Created business object |
| **Profile** | `/api/tenants/business-profile/` | `GET` | View company profile | JWT | Member | `X-Business-Id` | None | Business profile data |
| **Profile** | `/api/tenants/business-profile/` | `PATCH` | Update company profile | JWT | `OWNER` | `X-Business-Id` | `{"name", "gstin", "address", ...}` | Updated profile object |
| **Profile** | `/api/tenants/business-profile/logo/` | `POST` | Upload store logo | JWT | `OWNER` | `X-Business-Id` | `multipart/form-data: logo` | New logo URL |
| **Members** | `/api/tenants/members/` | `GET` | List store staff | JWT | Member | `X-Business-Id` | None | Array of staff memberships |
| **Members** | `/api/tenants/members/` | `POST` | Invite staff member | JWT | `OWNER` | `X-Business-Id` | `{"user_id", "role"}` | Created membership object |
| **Catalog** | `/api/catalog/products/` | `GET` | List products with stock | JWT | Member | `X-Business-Id` | Query: `search`, `location_id` | Paginated product list with stock |
| **Catalog** | `/api/catalog/products/` | `POST` | Create master product | JWT | `OWNER`, `MGR` | `X-Business-Id` | `{"name", "sku", "price", ...}` | Created product object |
| **Catalog** | `/api/catalog/categories/` | `GET/POST` | Categories CRUD | JWT | `OWNER`, `MGR` | `X-Business-Id` | `{"name", "description"}` | Category objects |
| **Inventory**| `/api/inventory/current-stock/` | `GET` | Real-time stock balance | JWT | Member | `X-Business-Id` | Query: `location_id` | Stock balance per product |
| **Inventory**| `/api/inventory/stock-adjustment/` | `POST` | Reconcile physical stock | JWT | `OWNER`, `MGR` | `X-Business-Id` | `{"location_id", "product_id", "new_stock", "remarks"}` | Adjusted stock balance |
| **Inventory**| `/api/inventory/batches/` | `GET/POST` | Batch & expiry tracker | JWT | Member | `X-Business-Id` | `{"product_id", "batch_number", "expiry_date", ...}` | Batch details & quantities |
| **Inventory**| `/api/inventory/history/` | `GET` | Stock movement ledger | JWT | `OWNER`, `MGR` | `X-Business-Id` | Query: `product_id`, `type` | Audit movement rows |
| **Purchases**| `/api/purchases/` | `GET/POST` | Inward purchase bills | JWT | Member | `X-Business-Id` | `{"supplier", "items": [...]}` | Created purchase & stock update |
| **Purchases**| `/api/purchases/{id}/pdf/` | `GET` | Download Purchase PDF | JWT | Member | `X-Business-Id` | None | Stream: `application/pdf` |
| **Suppliers**| `/api/suppliers/` | `GET/POST` | Supplier CRUD | JWT | Member | `X-Business-Id` | `{"name", "phone", "gst_number"}`| Supplier objects |
| **Sales** | `/api/invoices/` | `GET/POST` | POS Invoice checkout | JWT | Member | `X-Business-Id` | `{"customer", "items": [...]}` | Created invoice & depleted stock |
| **Sales** | `/api/invoices/{id}/pdf/` | `GET` | Download Tax Invoice PDF | JWT | Member | `X-Business-Id` | None | Stream: `application/pdf` |
| **Print** | `/api/invoice-settings/` | `GET/PUT` | Custom print layout | JWT | `OWNER`, `MGR` | `X-Business-Id` | `{"show_logo", "invoice_prefix"}`| Layout settings object |
| **Customers**| `/api/customers/` | `GET/POST` | Customer CRM CRUD | JWT | Member | `X-Business-Id` | `{"name", "phone", "gst_number"}`| Customer objects |
| **Reports** | `/api/reports/dashboard-summary/`| `GET` | Executive dashboard KPI | JWT | Member | `X-Business-Id` | None | KPI summary object |
| **Reports** | `/api/reports/today-sales/` | `GET` | Today's revenue & bills | JWT | Member | `X-Business-Id` | None | Today's sales data |
| **Reports** | `/api/reports/monthly-sales/` | `GET` | Monthly revenue trends | JWT | Member | `X-Business-Id` | None | Monthly sales breakdown |
| **Pharmacy** | `/api/pharmacy/prescriptions/` | `GET/POST` | Doctor Rx Management | JWT | Member | `X-Business-Id` | `{"doctor_name", "patient_name", ...}` | Prescription records |

---

## 21. Security & Compliance Requirements

1. **HttpOnly Cookie Authentication**:
   * Platform Admin uses `muniim_admin_access` cookie.
   * Tenant Users use `muniim_access` cookie (or `Authorization: Bearer <token>`).
2. **Tenant Isolation Verification**:
   * Scoped via `core.permissions.IsBusinessMember`.
   * Enforces that `request.business_id` matches the user's active membership.
3. **Cross-Site Request Forgery (CSRF)**:
   * CSRF protection enforced on all mutating HTTP methods (`POST`, `PUT`, `PATCH`, `DELETE`).
   * CSRF token fetched via `GET /api/auth/csrf/`.
4. **Input Sanitization**:
   * All request payloads validated via DRF serializers against strict schemas.

---

## 22. Future Scope & Roadmap (To Be Confirmed)

1. **Multi-Currency Conversion & International Tax slabs**: Multi-currency valuation outside INR.
2. **Direct GSTN e-Way Bill & IRN Integration**: Direct API handshake with Indian GSTNIC servers.
3. **Automated WhatsApp Invoicing**: Push notification delivery of PDF invoice links via WhatsApp Business API.
4. **Barcode Label Printing Engine**: Direct thermal printer output for product barcode stickers.
5. **Customer Loyalty Points & Credit Ledger**: Store credit and reward points ledger.
6. **Live Kitchen Order Display (KOT)**: For restaurant/F&B businesses.

---

## 23. Final End-to-End Functional Flow

```
[ User Login ]
      │
      ▼
[ GET /api/tenants/my-businesses/ ]
      │
      ├───────────────────────────────┐
      │ (Multiple Businesses)         │ (Single Business)
      ▼                               ▼
[ Select Business Modal ]       [ Auto-Select Active Business ]
      │                               │
      └──────────────┬────────────────┘
                     │
                     ▼ (Store X-Business-Id in Client Context)
[ Dashboard Overview: GET /api/reports/dashboard-summary/ ]
                     │
                     ├───────────────────────────────────────────────┐
                     ▼                                               ▼
         [ Point of Sale Billing ]                       [ Inward Purchase Entry ]
                     │                                               │
         1. Search Product / Barcode                     1. Select Supplier
         2. Select Earliest Batch (FEFO)                 2. Add Items & Batch / Expiry
         3. Verify Prescription (if Rx required)         3. Enter Unit Purchase Price
         4. Calculate CGST + SGST / IGST                 4. Submit Purchase (POST /api/purchases/)
         5. Submit Sale (POST /api/invoices/)            5. Stock Incremented in StockBalance
                     │                                               │
         6. Stock Decremented Automatically                          ▼
         7. Generate Branded Tax Invoice PDF             [ Download Purchase Order PDF ]
```
