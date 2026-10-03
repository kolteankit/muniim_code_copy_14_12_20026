# Muniim Mini-ERP & Platform Control Center — Comprehensive Database Schema Reference

**Document Version:** 2.0.0  
**Generated Date:** October 2026  
**Target Environment:** Django 6.0 / SQLite / PostgreSQL / Multi-Tenant SaaS  
**Architecture Model:** Multi-Tenant Row-Level Scoped Partitioning (`TenantModel` & `AuditModel`) with Isolated Platform Control Plane  

---

## 1. Architectural Model & Base Entities

The application database is split into two logical layers:
1. **Platform Control Plane (`platform_admin`)**: Global infrastructure, RBAC, audit logging, security sessions, four-eyes approval requests, SaaS subscription plans, operations/incidents, alert deduplication, and export governance.
2. **Tenant Data Plane (`accounts`, `tenants`, `catalog`, `inventory`, `partners`, `purchases`, `sales`, `pharmacy`)**: Tenant-isolated multi-business ERP data.

```
+----------------------------------------------------------------------------------------------------+
|                                    PLATFORM CONTROL PLANE                                          |
|  +-------------------+  +------------------------+  +------------------+  +---------------------+  |
|  |   PlatformAdmin   |  |  PlatformAdminSession  |  | PlatformAuditLog |  |   ApprovalRequest   |  |
|  +-------------------+  +------------------------+  +------------------+  +---------------------+  |
|  +-------------------+  +------------------------+  +------------------+  +---------------------+  |
|  |       Plan        |  |      Subscription      |  | PlatformIncident |  |  MaintenanceWindow  |  |
|  +-------------------+  +------------------------+  +------------------+  +---------------------+  |
|  +-------------------+  +------------------------+                                                 |
|  |   PlatformAlert   |  |   DataExportRequest    |                                                 |
|  +-------------------+  +------------------------+                                                 |
+----------------------------------------------------------------------------------------------------+
                                                  |
                                                  v Governs / Inspects
+----------------------------------------------------------------------------------------------------+
|                                     TENANT DATA PLANE                                              |
|  +-------------------+  +------------------------+  +------------------+  +---------------------+  |
|  |     accounts      |  |        tenants         |  |     catalog      |  |      inventory      |  |
|  | - User            |  | - Business             |  | - Category       |  | - Batch             |  |
|  | - LoginAttempt    |  | - BusinessMember       |  | - Unit           |  | - StockBalance      |  |
|  |                   |  | - Location             |  | - Product        |  | - StockMovement     |  |
|  +-------------------+  +------------------------+  +------------------+  +---------------------+  |
|  +-------------------+  +------------------------+  +------------------+  +---------------------+  |
|  |     partners      |  |       purchases        |  |      sales       |  |      pharmacy       |  |
|  | - Customer        |  | - Purchase             |  | - InvoiceSettings|  | - MedicineProfile   |  |
|  | - Supplier        |  | - PurchaseItem         |  | - Invoice        |  | - Prescription      |  |
|  |                   |  |                        |  | - InvoiceItem    |  | - PrescriptionItem  |  |
|  +-------------------+  +------------------------+  +------------------+  +---------------------+  |
+----------------------------------------------------------------------------------------------------+
```

### 1.1 Base Abstract Classes (`core/models.py`)

#### `AuditModel` (Abstract Base)
All mutable transactional entities inherit from `AuditModel` to enforce tracking and soft-deletion capability.

| Field Name | Type | Constraints | Description & Usage |
| :--- | :--- | :--- | :--- |
| `is_active` | `BooleanField` | `default=True` | Soft-deletion flag. Filtered across all list/detail views (`is_active=True`). |
| `created_by` | `ForeignKey(User)` | `null=True, blank=True, on_delete=SET_NULL, related_name='+'` | Identifies user who instantiated the row. |
| `updated_by` | `ForeignKey(User)` | `null=True, blank=True, on_delete=SET_NULL, related_name='+'` | Identifies user who last modified the row. |
| `created_at` | `DateTimeField` | `auto_now_add=True` | System timestamp of record creation. Used in ordering and audit timeline. |
| `updated_at` | `DateTimeField` | `auto_now=True` | System timestamp of last modification. Used for synchronization and concurrency checks. |

#### `TenantModel` (Abstract Base, inherits `AuditModel`)
Enforces multi-tenant data isolation across all business entities.

| Field Name | Type | Constraints | Description & Usage |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4, editable=False` | Globally unique record identifier preventing enumeration attacks. |
| `business` | `ForeignKey(Business)` | `on_delete=CASCADE, related_name='+'` | Foreign key referencing the owning business tenant. Scoped automatically in all viewsets via `business_id` from request token. |

---

## 2. Module 1: Accounts (`accounts`)

Manages tenant end-users, credentials, and authentication history.

### 2.1 Model: `User` (`accounts.models.User`)
*Extends `AbstractBaseUser` and `PermissionsMixin`.*

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | User unique ID, stored in JWT payload as `user_id`. |
| `name` | `CharField(100)` | `REQUIRED` | Full name displayed across UI, invoices, and audit records. |
| `email` | `EmailField` | `unique=True, db_index=True` | Primary login identity (`USERNAME_FIELD`). Normalized on creation. |
| `password` | `CharField(128)` | Hashed (PBKDF2) | Validated via `check_password()` during user login. |
| `role` | `CharField(20)` | `choices=[('admin','Admin'),('staff','Staff')], default='staff'` | Legacy global role; granular permissions derive from `BusinessMember.role`. |
| `is_active` | `BooleanField` | `default=True` | Account status. If `False`, blocks login and revokes active JWT access. |
| `is_staff` | `BooleanField` | `default=False` | Django admin panel access flag. |
| `phone` | `CharField(15)` | `null=True, blank=True` | Contact phone number for user profile and notifications. |
| `created_at` | `DateTimeField` | `auto_now_add=True` | Registration timestamp. |
| `updated_at` | `DateTimeField` | `auto_now=True` | Last profile update timestamp. |

### 2.2 Model: `LoginAttempt` (`accounts.models.LoginAttempt`)
Records all authentication attempts for security auditing and brute-force detection.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `BigAutoField` | `primary_key=True` | Auto-incrementing attempt ID. |
| `email` | `EmailField` | `null=False` | Email address submitted during login attempt. |
| `user` | `ForeignKey(User)` | `null=True, blank=True, on_delete=SET_NULL` | Linked user instance if email corresponds to an existing account. |
| `is_success` | `BooleanField` | `null=False` | `True` if credentials passed, `False` on failed attempt. |
| `ip_address` | `GenericIPAddressField` | `null=True, blank=True` | Client IP address extracted from `X-Forwarded-For` or `REMOTE_ADDR`. |
| `attempted_at` | `DateTimeField` | `auto_now_add=True` | Exact timestamp of login attempt. Used in security analysis. |

---

## 3. Module 2: Tenants & Multi-Business (`tenants`)

Governs business organizations, store locations, and membership role bindings.

### 3.1 Model: `Business` (`tenants.models.Business`)

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Business tenant ID, passed in JWT claims and `X-Business-ID` header. |
| `owner` | `ForeignKey(User)` | `on_delete=PROTECT, related_name='owned_businesses'` | Primary account owner; protected against deletion while business exists. |
| `name` | `CharField(150)` | `null=False` | Business/Trade name printed on invoices, receipts, and reports. |
| `industry_type` | `CharField(20)` | `choices=IndustryType.choices, default='GENERAL_RETAIL'` | Enforces business industry domain (`GENERAL_RETAIL`, `PHARMACY`, `FMCG_GROCERY`, `APPAREL`, `ELECTRONICS`, `RESTAURANT`). Dictates default feature flags. |
| `features` | `JSONField` | `default=dict, blank=True` | Active feature toggles (`track_batches`, `track_expiry`, `has_prescriptions`, `has_variants`, `track_serials`). |
| `phone` | `CharField(20)` | `null=True, blank=True` | Business phone. Anonymized on statutory deletion. |
| `email` | `EmailField` | `null=True, blank=True` | Business email. Masked on deletion. |
| `website` | `URLField(255)` | `null=True, blank=True` | Website URL printed on invoices if enabled in `InvoiceSettings`. |
| `address_line1` | `CharField(200)` | `null=True, blank=True` | Primary street address for GST/Billing headers. |
| `address_line2` | `CharField(200)` | `null=True, blank=True` | Secondary address / suite / landmark. |
| `city` | `CharField(100)` | `null=True, blank=True` | City for GST place of supply and tax jurisdiction. |
| `state` | `CharField(100)` | `null=True, blank=True` | State name for CGST+SGST vs. IGST calculation logic. |
| `pincode` | `CharField(10)` | `null=True, blank=True` | Postal PIN code. |
| `gstin` | `CharField(20)` | `null=True, blank=True` | 15-character GST identification number. |
| `logo` | `ImageField` | `upload_to='businesses/{id}/logo.*', null=True, blank=True` | Uploaded business brand logo for invoice printing. |
| `logo_url` | `URLField` | `null=True, blank=True` | External or CDN URL for logo rendering. |
| `qr_code` | `ImageField` | `upload_to='businesses/{id}/qr.*', null=True, blank=True` | Dynamic UPI / payment QR image for invoice footers. |
| `qr_code_url` | `URLField` | `null=True, blank=True` | Static/hosted URL for UPI QR. |
| `currency` | `CharField(10)` | `default='INR'` | Currency ISO code formatted across reports and invoices. |
| `timezone` | `CharField(50)` | `default='Asia/Kolkata'` | Timezone for business operational reports. |
| `status` | `CharField(20)` | `choices=BusinessStatus.choices, default='ACTIVE', db_index=True` | Lifecycle state (`ACTIVE`, `SUSPENDED`, `ARCHIVED`, `DELETED`). Checked by middleware on every request. |
| `is_active` | `BooleanField` | `default=True` | Soft-deletion flag. When `False`, cascades deactivation to member locations. |
| `suspended_at` | `DateTimeField` | `null=True, blank=True` | Timestamp when business was locked by platform admin. |
| `suspension_reason` | `TextField` | `null=True, blank=True` | Reason for administrative suspension or deletion. |
| `archived_at` | `DateTimeField` | `null=True, blank=True` | Timestamp when business entered read-only archival. |
| `deleted_at` | `DateTimeField` | `null=True, blank=True` | Timestamp when business underwent statutory tombstoning. |
| `created_at` | `DateTimeField` | `auto_now_add=True` | Tenant creation timestamp. |
| `updated_at` | `DateTimeField` | `auto_now=True` | Timestamp of last metadata update. |

### 3.2 Model: `BusinessMember` (`tenants.models.BusinessMember`)
Maps users to businesses with localized roles.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Membership ID. |
| `business` | `ForeignKey(Business)` | `on_delete=CASCADE, related_name='members'` | Scoped business tenant. |
| `user` | `ForeignKey(User)` | `on_delete=CASCADE, related_name='business_memberships'` | Scoped user account. |
| `role` | `CharField(10)` | `choices=[('OWNER','Owner'),('MANAGER','Manager'),('STAFF','Staff')], default='STAFF'` | Determines authorization level within tenant APIs. |
| `is_active` | `BooleanField` | `default=True` | Revokes membership without deleting user. |
| `joined_at` | `DateTimeField` | `auto_now_add=True` | Joining date. |

*Constraints:* `UniqueConstraint(fields=['business', 'user'], name='unique_business_member')`.

### 3.3 Model: `Location` (`tenants.models.Location`)
Physical or logical branch (store/warehouse) belonging to a business.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Location ID used in stock balance and movement records. |
| `business` | `ForeignKey(Business)` | `on_delete=CASCADE, related_name='locations'` | Owning business tenant. |
| `name` | `CharField(150)` | `null=False` | Name of branch (e.g. "Main Store", "Central Warehouse"). |
| `type` | `CharField(20)` | `choices=[('STORE','Store'),('WAREHOUSE','Warehouse')], default='STORE'` | Categorizes location for inventory handling. |
| `address_line1` | `CharField(200)` | `null=True, blank=True` | Physical branch address. |
| `city` | `CharField(100)` | `null=True, blank=True` | Branch city. |
| `state` | `CharField(100)` | `null=True, blank=True` | Branch state. |
| `pincode` | `CharField(10)` | `null=True, blank=True` | Branch postal code. |
| `is_default` | `BooleanField` | `default=False` | Primary billing/dispatch location. Automatically selected if omitted in POS. |
| `is_active` | `BooleanField` | `default=True` | Soft-deletion flag. |
| `created_at` | `DateTimeField` | `auto_now_add=True` | Location creation timestamp. |
| `updated_at` | `DateTimeField` | `auto_now=True` | Last update timestamp. |

*Constraints:* `UniqueConstraint(fields=['business'], condition=Q(is_default=True, is_active=True), name='unique_active_default_location_per_business')`.

---

## 4. Module 3: Catalog & Products (`catalog`)

Governs item categorization, units of measurement, and SKU master records.

### 4.1 Model: `Category` (`catalog.models.Category`)
*Inherits `TenantModel`.*

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `name` | `CharField(150)` | `null=False` | Category title (e.g., "Antibiotics", "Dairy", "Apparel"). |
| `description` | `TextField` | `null=True, blank=True` | Detailed category description. |

*Constraints:* `UniqueConstraint(fields=['business', 'name'], condition=Q(is_active=True), name='unique_active_category_per_business')`.

### 4.2 Model: `Unit` (`catalog.models.Unit`)
*Inherits `TenantModel`.*

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `name` | `CharField(50)` | `null=False` | Full unit name (e.g. "Piece", "Strip", "Kilogram", "Bottle"). |
| `short_name` | `CharField(20)` | `null=False` | UOM abbreviation printed on receipts (e.g. "PCS", "STRIP", "KG"). |

*Constraints:* `UniqueConstraint(fields=['business', 'short_name'], condition=Q(is_active=True), name='unique_active_unit_per_business')`.

### 4.3 Model: `Product` (`catalog.models.Product`)
*Inherits `TenantModel`.*

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `category` | `ForeignKey(Category)` | `on_delete=PROTECT, related_name='products'` | Parent product category. Cannot delete category if products exist. |
| `unit` | `ForeignKey(Unit)` | `on_delete=PROTECT, related_name='products'` | Unit of measurement. |
| `name` | `CharField(150)` | `null=False` | Item trade name. Searched in POS/Billing barcode scan and autocomplete. |
| `sku` | `CharField(50)` | `null=False` | Stock Keeping Unit code. Auto-generated as `PRD-XXXXXX` if not provided. |
| `barcode` | `CharField(50)` | `null=True, blank=True` | EAN/UPC barcode string for instant POS laser scanning. |
| `purchase_price`| `DecimalField(12,2)`| `null=False` | Default purchase cost used in margin calculation and Purchase Orders. |
| `selling_price` | `DecimalField(12,2)`| `null=False` | Standard base selling price (exclusive/inclusive of tax). |
| `mrp` | `DecimalField(12,2)`| `default=0` | Maximum Retail Price printed on consumer packages. |
| `reorder_level` | `PositiveIntegerField`| `default=10` | Threshold stock quantity triggering low-stock alerts in reports. |
| `tracking_type` | `CharField(20)` | `choices=['STANDARD','BATCH_EXPIRY','SERIAL'], default='STANDARD'` | Controls inventory logic: standard FIFO vs. batch/expiry allocation vs. serial tracking. |
| `description` | `TextField` | `null=True, blank=True` | Detailed product specifications. |
| `attributes` | `JSONField` | `default=dict, blank=True` | Dynamic attributes (size, color, brand, HSN code, GST tax slab %). |

*Constraints:* 
- `UniqueConstraint(fields=['business', 'sku'], condition=Q(is_active=True), name='unique_active_product_sku_per_business')`
- `UniqueConstraint(fields=['business', 'barcode'], condition=Q(is_active=True, barcode__isnull=False), name='unique_active_product_barcode_per_business')`

---

## 5. Module 4: Inventory & Stock Control (`inventory`)

Tracks physical stock levels, pharmaceutical batches, expiry dates, and movement ledger.

### 5.1 Model: `Batch` (`inventory.models.Batch`)
*Inherits `TenantModel`.* Represents individual manufacturing/purchase lots.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `product` | `ForeignKey(Product)` | `on_delete=PROTECT, related_name='batches'` | Linked catalog product. |
| `location` | `ForeignKey(Location)` | `on_delete=PROTECT, related_name='batches'` | Store/warehouse where batch physical units reside. |
| `batch_number` | `CharField(50)` | `null=False` | Manufacturer batch/lot code (e.g. "BAT-2026-09"). |
| `manufacture_date` | `DateField` | `null=True, blank=True` | Manufacturing date. |
| `expiry_date` | `DateField` | `null=False` | Expiry date. Used in FEFO (First Expired First Out) stock selection and pharmacy compliance checks. |
| `purchase_price` | `DecimalField(12,2)` | `null=False` | Inward purchase price for this batch lot. |
| `selling_price` | `DecimalField(12,2)` | `null=False` | Outward retail price for this batch lot. |
| `mrp` | `DecimalField(12,2)` | `default=0` | Maximum Retail Price specific to this batch. |
| `initial_quantity` | `PositiveIntegerField` | `null=False` | Total units received when batch was created. |
| `current_quantity` | `PositiveIntegerField` | `null=False` | Real-time available units remaining in this batch. Decremented on sale. |

*Constraints:* `UniqueConstraint(fields=['business', 'product', 'location', 'batch_number'], condition=Q(is_active=True), name='unique_active_batch_per_location')`.

### 5.2 Model: `StockBalance` (`inventory.models.StockBalance`)
*Inherits `TenantModel`.* Maintains aggregated on-hand inventory per product per location.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `location` | `ForeignKey(Location)` | `on_delete=PROTECT, related_name='stock_balances'` | Branch location. |
| `product` | `ForeignKey(Product)` | `on_delete=PROTECT, related_name='stock_balances'` | Catalog product. |
| `quantity` | `IntegerField` | `default=0` | Total physical on-hand quantity. |
| `reserved_quantity` | `IntegerField` | `default=0` | Quantity locked in pending draft orders or carts. |

*Constraints:* `UniqueConstraint(fields=['business', 'location', 'product'], name='unique_stock_balance')`.

### 5.3 Model: `StockMovement` (`inventory.models.StockMovement`)
*Inherits `AuditModel`.* Immutable double-entry inventory audit ledger.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Movement transaction ID. |
| `business` | `ForeignKey(Business)` | `on_delete=CASCADE, related_name='stock_movements'` | Owning business tenant. |
| `location` | `ForeignKey(Location)` | `on_delete=PROTECT, related_name='stock_movements'` | Location where inventory moved. |
| `product` | `ForeignKey(Product)` | `on_delete=PROTECT, related_name='stock_movements'` | Product moved. |
| `batch` | `ForeignKey(Batch)` | `null=True, blank=True, on_delete=SET_NULL, related_name='stock_movements'` | Linked batch lot if product is batch-tracked. |
| `movement_type`| `CharField(30)` | `choices=StockMovementType.choices` | Direction/type (`PURCHASE_IN`, `SALE_OUT`, `ADJUSTMENT_IN`, `ADJUSTMENT_OUT`, `TRANSFER_IN`, `TRANSFER_OUT`, `RETURN_IN`). |
| `quantity` | `PositiveIntegerField` | `null=False` | Units moved in this transaction. |
| `before_quantity` | `IntegerField` | `null=False` | Balance quantity immediately prior to transaction. |
| `after_quantity` | `IntegerField` | `null=False` | Balance quantity immediately following transaction. |
| `source_type` | `CharField(50)` | `null=False` | Originating document entity (e.g., `PURCHASE`, `SALE`, `ADJUSTMENT`, `TRANSFER`). |
| `source_id` | `UUIDField` | `null=True, blank=True` | ID of originating invoice, purchase bill, or adjustment voucher. |
| `reason` | `TextField` | `null=True, blank=True` | Justification note (e.g. "Physical audit shrinkage", "Damaged goods return"). |

---

## 6. Module 5: Partners (`partners`)

Maintains customer and supplier directories.

### 6.1 Abstract Base: `BasePartner` (`partners.models.BasePartner`)
*Inherits `TenantModel`.*

| Field Name | Type | Constraints | Description & Usage |
| :--- | :--- | :--- | :--- |
| `name` | `CharField(150)` | `null=False` | Contact / Company name. |
| `email` | `EmailField` | `null=True, blank=True` | Email address for digital invoices / Purchase Orders. |
| `phone` | `CharField(20)` | `null=True, blank=True` | Phone/Mobile number for SMS alerts and customer lookup. |
| `gst_number` | `CharField(20)` | `null=True, blank=True` | GSTIN of customer/vendor for B2B tax compliance. |
| `address` | `TextField` | `null=True, blank=True` | Street address. |
| `city` | `CharField(100)` | `null=True, blank=True` | City. |
| `state` | `CharField(100)` | `null=True, blank=True` | State for inter-state GST tax determination. |
| `country` | `CharField(100)` | `default='India'` | Country. |
| `pincode` | `CharField(10)` | `null=True, blank=True` | Postal PIN code. |

### 6.2 Model: `Customer` (`partners.models.Customer`)
*Inherits `BasePartner`.*

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `customer_code` | `CharField(30)` | `blank=True` | Sequential identifier (e.g. `CUST-000001`). Auto-generated on save. |

*Constraints:* `UniqueConstraint(fields=['business', 'customer_code'], condition=Q(is_active=True), name='unique_active_customer_code_per_business')`.

### 6.3 Model: `Supplier` (`partners.models.Supplier`)
*Inherits `BasePartner`.*

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `supplier_code` | `CharField(30)` | `blank=True` | Sequential vendor ID (e.g. `SUP-000001`). Auto-generated on save. |

*Constraints:* `UniqueConstraint(fields=['business', 'supplier_code'], condition=Q(is_active=True), name='unique_active_supplier_code_per_business')`.

---

## 7. Module 6: Purchases (`purchases`)

Handles inward procurement from suppliers and automatic stock/batch creation.

### 7.1 Model: `Purchase` (`purchases.models.Purchase`)
*Inherits `TenantModel`.*

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `location` | `ForeignKey(Location)` | `on_delete=PROTECT, related_name='purchases'` | Receiving branch location. |
| `supplier` | `ForeignKey(Supplier)` | `on_delete=PROTECT, related_name='purchases'` | Vendor from whom stock was procured. |
| `purchase_number` | `CharField(50)` | `blank=True` | Unique purchase bill code (e.g. `PUR-000001`). Auto-generated on save. |
| `purchase_date` | `DateField` | `null=False` | Inward billing date. |
| `subtotal` | `DecimalField(12,2)` | `default=0` | Sum of item lines before discount and tax. |
| `discount_amount`| `DecimalField(12,2)` | `default=0` | Header-level discount deduction. |
| `tax_amount` | `DecimalField(12,2)` | `default=0` | Total Input Tax Credit (ITC) GST amount. |
| `total_amount` | `DecimalField(12,2)` | `default=0` | Final payable procurement cost (`subtotal - discount + tax`). |
| `status` | `CharField(20)` | `choices=['DRAFT','RECEIVED','CANCELLED'], default='RECEIVED'` | If `RECEIVED`, automatically increments stock balances and creates batches. |
| `notes` | `TextField` | `null=True, blank=True` | Vendor remarks / shipment consignment number. |
| `metadata` | `JSONField` | `default=dict, blank=True` | Custom procurement metadata (e.g. e-way bill number, transport details). |

*Constraints:* `UniqueConstraint(fields=['business', 'purchase_number'], condition=Q(is_active=True), name='unique_active_purchase_number_per_business')`.

### 7.2 Model: `PurchaseItem` (`purchases.models.PurchaseItem`)
*Inherits `AuditModel`.*

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Line item unique ID. |
| `purchase` | `ForeignKey(Purchase)` | `on_delete=CASCADE, related_name='items'` | Parent purchase order bill. |
| `product` | `ForeignKey(Product)` | `on_delete=PROTECT, related_name='purchase_items'` | Inward catalog product. |
| `batch` | `ForeignKey(Batch)` | `null=True, blank=True, on_delete=SET_NULL, related_name='purchase_items'` | Created or selected batch for received goods. |
| `quantity` | `PositiveIntegerField` | `null=False` | Units received. |
| `unit_price` | `DecimalField(12,2)` | `null=False` | Rate per unit purchase cost. |
| `discount_amount`| `DecimalField(12,2)` | `default=0` | Line-item discount. |
| `tax_amount` | `DecimalField(12,2)` | `default=0` | Line-item GST tax amount. |
| `line_total` | `DecimalField(12,2)` | `null=False` | Net line total (`(quantity * unit_price) - discount + tax`). |
| `metadata` | `JSONField` | `default=dict, blank=True` | Additional item details (expiry date, MRP, lot number passed during inward). |

---

## 8. Module 7: Sales & Invoicing (`sales`)

Governs POS billing, GST invoice generation, custom print settings, and payment tracking.

### 8.1 Model: `InvoiceSettings` (`sales.models.InvoiceSettings`)
Configures print and template styling per business tenant.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Settings record ID. |
| `business` | `OneToOneField(Business)`| `on_delete=CASCADE, related_name='invoice_settings'` | Owning business tenant. |
| `show_logo` | `BooleanField` | `default=True` | Enables/disables logo on generated PDF/thermal receipts. |
| `logo_position` | `CharField(10)` | `choices=['LEFT','CENTER','RIGHT'], default='LEFT'` | Alignment of logo on invoice header. |
| `logo_size` | `CharField(10)` | `choices=['SMALL','MEDIUM','LARGE'], default='MEDIUM'` | Scale dimension of header logo. |
| `show_business_name` | `BooleanField` | `default=True` | Toggles business title visibility. |
| `show_address` | `BooleanField` | `default=True` | Toggles store address visibility. |
| `show_phone` | `BooleanField` | `default=True` | Toggles contact phone on receipt header. |
| `show_email` | `BooleanField` | `default=True` | Toggles contact email. |
| `show_website` | `BooleanField` | `default=True` | Toggles website URL. |
| `show_gstin` | `BooleanField` | `default=True` | Toggles GSTIN display (statutory requirement for tax invoices). |
| `invoice_prefix` | `CharField(20)` | `default='INV'` | Custom prefix used in generating sequential bill numbers (e.g. `MUM-2026-XXXX`). |
| `footer_message` | `CharField(255)` | `default='Thank you for doing business with us.'` | Custom thank-you / return policy tagline. |
| `terms_and_conditions` | `TextField` | `null=True, blank=True` | Legal warranty/return conditions printed at bottom of PDF. |
| `is_active` | `BooleanField` | `default=True` | Soft-deletion flag. |

### 8.2 Model: `Invoice` (`sales.models.Invoice`)
*Inherits `TenantModel`.* Represents sales bills and tax invoices.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `location` | `ForeignKey(Location)` | `on_delete=PROTECT, related_name='invoices'` | Selling store location. |
| `customer` | `ForeignKey(Customer)` | `null=True, blank=True, on_delete=PROTECT, related_name='invoices'` | Linked customer (optional for walk-in retail sales). |
| `invoice_number` | `CharField(50)` | `blank=True` | Unique bill code (e.g. `INV-2026-000001`). Auto-generated sequentially based on `InvoiceSettings.invoice_prefix`. |
| `invoice_date` | `DateField` | `null=False` | Date of billing. Used in sales analytics and monthly GST returns. |
| `subtotal` | `DecimalField(12,2)` | `default=0` | Sum of item lines before discount and tax. |
| `discount_amount`| `DecimalField(12,2)` | `default=0` | Bill-level promotional discount. |
| `tax_amount` | `DecimalField(12,2)` | `default=0` | Output GST liability collected from customer. |
| `total_amount` | `DecimalField(12,2)` | `default=0` | Final payable amount (`subtotal - discount + tax`). |
| `payment_status` | `CharField(20)` | `choices=['PAID','UNPAID','PARTIAL'], default='PAID'` | Tracks accounts receivable. |
| `sale_status` | `CharField(20)` | `choices=['COMPLETED','DRAFT','CANCELLED'], default='COMPLETED'` | If `COMPLETED`, deducts stock from batches and updates inventory ledger. |
| `remarks` | `TextField` | `null=True, blank=True` | Cashier/Doctor remarks. |
| `logo_source` | `CharField(10)` | `choices=['BUSINESS','CUSTOM','NONE'], default='BUSINESS'` | Logo rendering strategy for this individual invoice. |
| `custom_logo` | `ImageField` | `upload_to='invoices/{biz}/{id}/logo.*', null=True, blank=True` | Specific logo uploaded just for this invoice. |
| `metadata` | `JSONField` | `default=dict, blank=True` | Payment mode breakdown (e.g. `{"cash": 500, "upi": 1200}`), doctor prescription links, etc. |

*Constraints:* `UniqueConstraint(fields=['business', 'invoice_number'], condition=Q(is_active=True), name='unique_active_invoice_number_per_business')`.

### 8.3 Model: `InvoiceItem` (`sales.models.InvoiceItem`)
*Inherits `AuditModel`.* Line items attached to an invoice.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Line item ID. |
| `invoice` | `ForeignKey(Invoice)` | `on_delete=CASCADE, related_name='items'` | Parent sales invoice. |
| `product` | `ForeignKey(Product)` | `on_delete=PROTECT, related_name='invoice_items'` | Billed product. |
| `batch` | `ForeignKey(Batch)` | `null=True, blank=True, on_delete=SET_NULL, related_name='invoice_items'` | Specific batch depleted for this line item. |
| `quantity` | `PositiveIntegerField` | `null=False` | Units sold. |
| `unit_price` | `DecimalField(12,2)` | `null=False` | Rate per unit charged. |
| `discount_amount`| `DecimalField(12,2)` | `default=0` | Discount deducted for this line item. |
| `tax_amount` | `DecimalField(12,2)` | `default=0` | GST tax collected for this line item. |
| `line_total` | `DecimalField(12,2)` | `null=False` | Net payable line total (`(quantity * unit_price) - discount + tax`). |
| `metadata` | `JSONField` | `default=dict, blank=True` | Item-specific metadata (HSN code, tax slab rates, prescription dosage instructions). |

---

## 9. Module 8: Pharmacy (`pharmacy`)

Specialized clinical compliance, Schedule H/H1/X tracking, and doctor prescription records.

### 9.1 Model: `MedicineProfile` (`pharmacy.models.MedicineProfile`)
*Inherits `TenantModel`.* Extends standard `Product` with pharmaceutical compliance metadata.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `product` | `OneToOneField(Product)` | `on_delete=CASCADE, related_name='medicine_profile'` | Linked catalog product item. |
| `dosage_form` | `CharField(50)` | `null=False` | Formulation (e.g. "Tablet", "Syrup", "Injection", "Ointment", "Capsule"). |
| `strength` | `CharField(50)` | `null=True, blank=True` | Active potency (e.g. "500 mg", "10 ml", "250 mcg"). |
| `composition` | `TextField` | `null=True, blank=True` | Active Pharmaceutical Ingredients (API) / chemical formula (e.g. "Paracetamol IP 500mg"). |
| `schedule_type`| `CharField(20)` | `choices=['NONE','SCHEDULE_H','SCHEDULE_H1','SCHEDULE_X','NARCOTIC'], default='NONE'` | Drugs and Cosmetics Act schedule category. Governs mandatory prescription attachment and statutory register generation. |
| `requires_prescription` | `BooleanField` | `default=False` | If `True`, blocks sales checkout unless linked to a valid `Prescription`. |
| `storage_temperature` | `CharField(50)` | `null=True, blank=True` | Cold chain / temperature instructions (e.g. "Store between 2°C and 8°C"). |

### 9.2 Model: `Prescription` (`pharmacy.models.Prescription`)
*Inherits `TenantModel`.* Medical prescription header.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `invoice` | `ForeignKey(Invoice)` | `null=True, blank=True, on_delete=SET_NULL, related_name='prescriptions'` | Sales invoice generated against this prescription. |
| `doctor_name` | `CharField(150)` | `null=False` | Prescribing medical practitioner's name. |
| `doctor_registration_no` | `CharField(50)` | `null=True, blank=True` | Medical Council Registration No. (statutory requirement for Schedule H1/X). |
| `patient_name` | `CharField(150)` | `null=False` | Patient full name. |
| `patient_phone` | `CharField(20)` | `null=True, blank=True` | Patient contact number. |
| `patient_age` | `PositiveIntegerField`| `null=True, blank=True` | Patient age. |
| `patient_gender` | `CharField(10)` | `null=True, blank=True` | Gender (`Male`, `Female`, `Other`). |
| `prescription_date` | `DateField` | `null=False` | Date written on physical prescription. |
| `notes` | `TextField` | `null=True, blank=True` | Diagnosis notes or doctor instructions. |

### 9.3 Model: `PrescriptionItem` (`pharmacy.models.PrescriptionItem`)
*Inherits `AuditModel`.* Prescribed medicine line items.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Prescription line ID. |
| `prescription` | `ForeignKey(Prescription)`| `on_delete=CASCADE, related_name='items'` | Parent prescription record. |
| `product` | `ForeignKey(Product)` | `on_delete=PROTECT, related_name='prescription_items'` | Prescribed medicine product. |
| `dosage` | `CharField(100)` | `null=True, blank=True` | Dosage pattern (e.g. "1-0-1 after meals"). |
| `frequency` | `CharField(50)` | `null=True, blank=True` | Frequency (e.g. "Twice daily", "Every 8 hours"). |
| `duration_days`| `PositiveIntegerField`| `null=True, blank=True` | Course duration in days. |
| `quantity` | `PositiveIntegerField`| `null=False` | Total units authorized for dispensing. |

---

## 10. Module 9: Platform Control Center (`platform_admin`)

Global governance, SaaS billing, security, session management, four-eyes approvals, operations, and export tracking.

### 10.1 Model: `PlatformAdmin` (`platform_admin.models.PlatformAdmin`)
Super admin operator accounts completely isolated from tenant user accounts.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Platform admin unique ID, encoded in `muniim_admin_access` cookie JWT. |
| `email` | `EmailField` | `unique=True, db_index=True` | Admin login identity. |
| `full_name` | `CharField(150)` | `null=False` | Admin operator name displayed in audit logs and approval records. |
| `password_hash` | `CharField(255)`| PBKDF2 hashed | Password verified via `check_password()`. |
| `role` | `CharField(30)` | `choices=PlatformRole.choices, default='READ_ONLY_ADMIN', db_index=True` | Platform role (`PLATFORM_OWNER`, `SECURITY_ADMIN`, `OPERATIONS_ADMIN`, `SUPPORT_ADMIN`, `FINANCE_ADMIN`, `ANALYTICS_ADMIN`, `READ_ONLY_ADMIN`). |
| `is_active` | `BooleanField` | `default=True` | Account enablement flag. |
| `mfa_enabled` | `BooleanField` | `default=False` | If `True`, login requires TOTP verification step before issuing final access token. |
| `mfa_secret` | `CharField(128)` | `null=True, blank=True` | Base32 TOTP secret key evaluated by `MFAService`. |
| `failed_login_count` | `PositiveIntegerField` | `default=0` | Incremented on bad password. Exceeding threshold triggers temporary lock. |
| `locked_until` | `DateTimeField` | `null=True, blank=True` | Lockout expiration timestamp. Checked on every authenticated request. |
| `last_login_at`| `DateTimeField` | `null=True, blank=True` | Timestamp of last successful authentication. |
| `last_login_ip`| `GenericIPAddressField` | `null=True, blank=True` | Client IP of last successful session. |
| `created_by` | `ForeignKey('self')` | `null=True, blank=True, on_delete=SET_NULL, related_name='created_admins'` | Sponsoring super admin who created this account. |
| `created_at` | `DateTimeField` | `auto_now_add=True` | Operator creation timestamp. |
| `updated_at` | `DateTimeField` | `auto_now=True` | Last operator update timestamp. |

### 10.2 Model: `PlatformAdminSession` (`platform_admin.models.PlatformAdminSession`)
Active admin login sessions tracked for remote revocation.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Session ID. |
| `admin` | `ForeignKey(PlatformAdmin)` | `on_delete=CASCADE, related_name='sessions'` | Logged-in admin operator. |
| `session_token_hash` | `CharField(128)` | `unique=True, db_index=True` | Cryptographic SHA-256 hash of the issued JWT session identifier. |
| `ip_address` | `GenericIPAddressField` | `null=True, blank=True` | Client IP from which session was initiated. |
| `user_agent` | `TextField` | `blank=True, default=''` | Browser / OS user agent string. |
| `is_active` | `BooleanField` | `default=True` | When set to `False` via session termination API, invalidates access immediately. |
| `created_at` | `DateTimeField` | `auto_now_add=True` | Session issuance timestamp. |
| `last_active_at` | `DateTimeField` | `auto_now=True` | Timestamp of latest API interaction. |
| `expires_at` | `DateTimeField` | `db_index=True` | Session expiration deadline. |

### 10.3 Model: `PlatformAuditLog` (`platform_admin.models.PlatformAuditLog`)
Append-only tamper-evident compliance audit journal.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Audit log record ID. |
| `actor` | `ForeignKey(PlatformAdmin)` | `null=True, blank=True, on_delete=SET_NULL, related_name='audit_logs'` | Admin operator who executed the action. |
| `actor_email` | `CharField(254)` | `db_index=True` | Immutable snapshot of actor's email. |
| `actor_role` | `CharField(50)` | `blank=True, default=''` | Immutable snapshot of actor's role. |
| `category` | `CharField(20)` | `choices=AuditCategory.choices, default='ADMIN', db_index=True` | Category (`AUTH`, `ADMIN`, `DATA`, `CONFIG`, `SECURITY`, `BILLING`). |
| `action` | `CharField(100)` | `db_index=True` | Action verb (e.g. `BUSINESS_SUSPEND`, `FEATURE_OVERRIDE`, `PLAN_UPDATE`). |
| `outcome` | `CharField(20)` | `choices=['SUCCESS','DENIED','FAILED'], default='SUCCESS', db_index=True` | Execution result. |
| `risk_level` | `CharField(20)` | `choices=['LOW','MEDIUM','HIGH','CRITICAL'], default='LOW', db_index=True` | Security risk assessment score. |
| `target_type` | `CharField(60)` | `db_index=True` | Target entity model name (e.g. `Business`, `User`, `Plan`). |
| `target_id` | `CharField(100)` | `null=True, blank=True, db_index=True` | Target entity primary key UUID. |
| `business` | `ForeignKey(Business)` | `null=True, blank=True, on_delete=SET_NULL, related_name='platform_audit_logs'` | Affected tenant organization if applicable. |
| `reason` | `TextField` | `blank=True, default=''` | Mandatory explanation provided by admin operator for high-risk actions. |
| `before_state` | `JSONField` | `null=True, blank=True` | JSON snapshot of entity state prior to mutation. Used for diff visualization. |
| `after_state` | `JSONField` | `null=True, blank=True` | JSON snapshot of entity state following mutation. |
| `ip_address` | `GenericIPAddressField` | `null=True, blank=True` | Originating IP address of request. |
| `user_agent` | `TextField` | `blank=True, default=''` | HTTP user agent string. |
| `occurred_at` | `DateTimeField` | `auto_now_add=True, db_index=True` | Exact timestamp of event. |

*Indexes:* `['category', '-occurred_at']`, `['action', '-occurred_at']`, `['business', '-occurred_at']`.

### 10.4 Model: `ApprovalRequest` (`platform_admin.models.ApprovalRequest`)
Implements Four-Eyes Principle (Dual-Custody) for critical destructive actions.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Request ID. |
| `action_type` | `CharField(100)` | `db_index=True` | Guarded action (e.g. `BUSINESS_PERMANENT_DELETE`, `BULK_TENANT_SUSPEND`). |
| `risk_level` | `CharField(20)` | `choices=RiskLevel.choices, default='CRITICAL'` | Risk level classification. |
| `target_type` | `CharField(60)` | `null=False` | Target entity type. |
| `target_id` | `CharField(100)` | `null=True, blank=True` | Target entity UUID. |
| `business` | `ForeignKey(Business)` | `null=True, blank=True, on_delete=SET_NULL, related_name='approval_requests'` | Associated business tenant. |
| `payload` | `JSONField` | `default=dict` | Parameters to be applied upon execution. |
| `reason` | `TextField` | `null=False` | Submitter's justification for requesting high-risk operation. |
| `status` | `CharField(20)` | `choices=['PENDING','APPROVED','REJECTED','CANCELLED','EXECUTED','FAILED'], default='PENDING', db_index=True` | Workflow state. |
| `requested_by` | `ForeignKey(PlatformAdmin)` | `on_delete=PROTECT, related_name='approval_requests_submitted'` | Submitting admin. *Enforced: `requested_by != approver`.* |
| `requested_at` | `DateTimeField` | `auto_now_add=True` | Submission timestamp. |
| `approver` | `ForeignKey(PlatformAdmin)` | `null=True, blank=True, on_delete=SET_NULL, related_name='approval_requests_decided'` | Deciding second admin. |
| `decided_at` | `DateTimeField` | `null=True, blank=True` | Decision timestamp. |
| `decision_note`| `TextField` | `blank=True, default=''` | Approver's or Rejecter's commentary. |
| `expires_at` | `DateTimeField` | `null=True, blank=True` | Auto-expiration cutoff time. |
| `executed_at` | `DateTimeField` | `null=True, blank=True` | Timestamp when action executed. |
| `execution_result` | `JSONField` | `null=True, blank=True` | JSON return output / error traceback of execution. |

### 10.5 Model: `Plan` (`platform_admin.models.Plan`)
SaaS billing tiers and quota limits.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Plan ID. |
| `code` | `CharField(50)` | `unique=True, db_index=True` | Unique plan slug (e.g. `STARTER`, `GROWTH`, `ENTERPRISE_PHARMA`). |
| `name` | `CharField(100)` | `null=False` | Commercial plan name. |
| `description` | `TextField` | `blank=True, default=''` | Feature marketing summary. |
| `status` | `CharField(20)` | `choices=['DRAFT','ACTIVE','RETIRED'], default='ACTIVE', db_index=True` | If `RETIRED`, prevents new subscriptions. |
| `billing_interval` | `CharField(20)` | `choices=['MONTHLY','YEARLY'], default='MONTHLY'` | Billing cadence. |
| `price_amount` | `DecimalField(10,2)` | `default=0` | Price per interval in standard currency. |
| `currency` | `CharField(10)` | `default='INR'` | Currency code. |
| `trial_days` | `PositiveIntegerField` | `default=14` | Default trial duration granted upon signup. |
| `limits` | `JSONField` | `default=dict, blank=True` | Quota thresholds (e.g. `{"max_users": 5, "max_locations": 2, "max_invoices_per_month": 1000}`). |
| `entitlements` | `JSONField` | `default=dict, blank=True` | Feature gates (e.g. `{"advanced_reports": true, "whatsapp_alerts": false}`). |
| `sort_order` | `PositiveIntegerField` | `default=0` | Display rank in pricing tables. |
| `created_at` | `DateTimeField` | `auto_now_add=True` | Plan creation timestamp. |
| `updated_at` | `DateTimeField` | `auto_now=True` | Plan update timestamp. |

### 10.6 Model: `Subscription` (`platform_admin.models.Subscription`)
Active subscription binding a tenant business to a SaaS plan.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Subscription ID. |
| `business` | `OneToOneField(Business)` | `on_delete=PROTECT, related_name='subscription'` | Bound business tenant. |
| `plan` | `ForeignKey(Plan)` | `on_delete=PROTECT, related_name='subscriptions'` | Assigned pricing plan tier. |
| `status` | `CharField(20)` | `choices=['TRIAL','ACTIVE','PAST_DUE','CANCELLED','EXPIRED'], default='TRIAL', db_index=True` | Subscription lifecycle state. Verified on tenant API execution. |
| `trial_starts_at` | `DateTimeField` | `null=True, blank=True` | Trial start timestamp. |
| `trial_ends_at` | `DateTimeField` | `null=True, blank=True` | Trial expiration timestamp. Extended via `ExtendTrialView`. |
| `current_period_start` | `DateTimeField` | `null=True, blank=True` | Start of active billing cycle. |
| `current_period_end` | `DateTimeField` | `null=True, blank=True` | End of active billing cycle. |
| `cancel_reason` | `CharField(255)` | `null=True, blank=True` | Cancellation reason. |
| `cancelled_at` | `DateTimeField` | `null=True, blank=True` | Timestamp of subscription termination. |
| `changed_by` | `ForeignKey(PlatformAdmin)` | `null=True, blank=True, on_delete=SET_NULL, related_name='subscriptions_changed'` | Super admin who modified or assigned plan. |
| `created_at` | `DateTimeField` | `auto_now_add=True` | Subscription creation timestamp. |
| `updated_at` | `DateTimeField` | `auto_now=True` | Last update timestamp. |

### 10.7 Model: `PlatformIncident` (`platform_admin.models.PlatformIncident`)
Tracks system outages, degradations, and post-mortem resolutions.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Incident ID. |
| `incident_number` | `CharField(30)` | `unique=True, db_index=True` | Auto-formatted code (e.g. `INC-2026-001`). |
| `title` | `CharField(200)` | `null=False` | Short incident summary (e.g. "Payment Gateway Webhook Timeout"). |
| `description` | `TextField` | `null=False` | Detailed technical symptoms and impact. |
| `severity` | `CharField(10)` | `choices=['SEV1','SEV2','SEV3','SEV4'], default='SEV3', db_index=True` | Outage severity level. |
| `status` | `CharField(20)` | `choices=['OPEN','INVESTIGATING','MITIGATED','RESOLVED','CLOSED'], default='OPEN', db_index=True` | Resolution state. |
| `commander` | `ForeignKey(PlatformAdmin)` | `null=True, blank=True, on_delete=SET_NULL, related_name='incidents_commanded'` | Incident response lead admin. |
| `affected_services` | `JSONField` | `default=list, blank=True` | List of impacted components (e.g. `["pos_checkout", "reports_engine"]`). |
| `updates` | `JSONField` | `default=list, blank=True` | Chronological list of timestamped operator status updates. |
| `opened_at` | `DateTimeField` | `auto_now_add=True` | Incident declaration timestamp. |
| `resolved_at` | `DateTimeField` | `null=True, blank=True` | Incident resolution timestamp. |

### 10.8 Model: `MaintenanceWindow` (`platform_admin.models.MaintenanceWindow`)
Schedules maintenance alerts and platform downtime banners.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Window ID. |
| `title` | `CharField(200)` | `null=False` | Maintenance headline (e.g. "Database Migration & Upgrade"). |
| `description` | `TextField` | `blank=True, default=''` | Internal operator notes. |
| `scope` | `CharField(30)` | `choices=['FULL_PLATFORM','PHARMACY','GENERAL_RETAIL','BUSINESS'], default='FULL_PLATFORM'` | Targeted tenant segment. |
| `target_business`| `ForeignKey(Business)` | `null=True, blank=True, on_delete=SET_NULL, related_name='maintenance_windows'` | Target tenant if scope is `BUSINESS`. |
| `starts_at` | `DateTimeField` | `db_index=True` | Scheduled downtime start. |
| `ends_at` | `DateTimeField` | `null=False` | Scheduled downtime end. |
| `user_message` | `TextField` | `blank=True, default=''` | Public banner notification text broadcast to tenant dashboards. |
| `is_active` | `BooleanField` | `default=False` | Activation toggle. |
| `created_by` | `ForeignKey(PlatformAdmin)` | `null=True, blank=True, on_delete=SET_NULL, related_name='maintenance_windows_created'` | Sponsoring operator. |

### 10.9 Model: `PlatformAlert` (`platform_admin.models.PlatformAlert`)
Centralized real-time anomaly detection and alert deduplication.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Alert record ID. |
| `severity` | `CharField(20)` | `choices=['CRITICAL','WARNING','NOTICE'], default='NOTICE', db_index=True` | Alert urgency level. |
| `category` | `CharField(30)` | `choices=['SECURITY','INFRASTRUCTURE','BILLING','PERFORMANCE','SYSTEM'], default='SYSTEM', db_index=True` | Subsystem origin. |
| `title` | `CharField(200)` | `null=False` | Short alert headline. |
| `message` | `TextField` | `null=False` | Detailed payload / traceback / metrics. |
| `status` | `CharField(20)` | `choices=['OPEN','ACKNOWLEDGED','RESOLVED','SUPPRESSED'], default='OPEN', db_index=True` | Operational state. |
| `source` | `CharField(100)` | `default='system'` | Alert producer (e.g., `rate_limiter`, `disk_probe`, `auth_guard`). |
| `dedupe_key` | `CharField(150)` | `blank=True, db_index=True` | Hash/key used to deduplicate recurring alerts; increments `occurrence_count`. |
| `occurrence_count`| `PositiveIntegerField`| `default=1` | Frequency of duplicate alerts received. |
| `business` | `ForeignKey(Business)` | `null=True, blank=True, on_delete=SET_NULL, related_name='platform_alerts'` | Affected tenant if alert is localized. |
| `first_seen_at` | `DateTimeField` | `auto_now_add=True` | First occurrence timestamp. |
| `last_seen_at` | `DateTimeField` | `auto_now=True` | Most recent occurrence timestamp. |
| `acknowledged_by` | `ForeignKey(PlatformAdmin)` | `null=True, blank=True, on_delete=SET_NULL, related_name='alerts_acknowledged'` | Operator who acknowledged alert. |
| `acknowledged_at` | `DateTimeField` | `null=True, blank=True` | Acknowledgment timestamp. |

### 10.10 Model: `DataExportRequest` (`platform_admin.models.DataExportRequest`)
Governs asynchronous enterprise bulk data extraction with security approvals.

| Field Name | Type | Constraints | Where & How Used |
| :--- | :--- | :--- | :--- |
| `id` | `UUIDField` | `primary_key=True, default=uuid.uuid4` | Export job ID. |
| `requested_by` | `ForeignKey(PlatformAdmin)` | `on_delete=PROTECT, related_name='data_exports_requested'` | Requesting admin operator. |
| `export_type` | `CharField(30)` | `choices=['BUSINESSES','USERS','AUDIT_LOGS','INVOICES','PRODUCTS'], db_index=True` | Extracted dataset category. |
| `scope_business`| `ForeignKey(Business)` | `null=True, blank=True, on_delete=SET_NULL, related_name='data_exports'` | Optional tenant scope filter. |
| `filters` | `JSONField` | `default=dict, blank=True` | Date range, industry, or status filters applied. |
| `purpose` | `TextField` | `null=False` | Mandatory justification for data access. |
| `format` | `CharField(10)` | `choices=['CSV','JSON','XLSX'], default='CSV'` | Target export file format. |
| `is_sensitive` | `BooleanField` | `default=False` | If `True` (e.g. exporting PII or global financial ledgers), triggers mandatory Four-Eyes approval. |
| `status` | `CharField(20)` | `choices=['REQUESTED','PENDING_APPROVAL','APPROVED','GENERATING','READY','DOWNLOADED','EXPIRED','FAILED'], default='REQUESTED', db_index=True` | Extraction pipeline state. |
| `approval_request` | `ForeignKey(ApprovalRequest)`| `null=True, blank=True, on_delete=SET_NULL, related_name='export_requests'` | Linked dual-custody approval record if sensitive. |
| `file_path` | `CharField(500)` | `blank=True, default=''` | Local or object storage path to generated archive. |
| `record_count` | `PositiveIntegerField` | `default=0` | Total records extracted. |
| `file_size_bytes`| `BigIntegerField` | `default=0` | Binary file size in bytes. |
| `download_count` | `PositiveIntegerField` | `default=0` | Number of times downloaded. |
| `expires_at` | `DateTimeField` | `null=True, blank=True` | Auto-deletion timestamp for generated archive. |
| `created_at` | `DateTimeField` | `auto_now_add=True` | Request timestamp. |
| `updated_at` | `DateTimeField` | `auto_now=True` | Last status update timestamp. |

---

## 11. Database Indexing & Constraint Summary

| Table Name | Index / Constraint Name | Type | Indexed Columns / Fields | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `accounts_user` | `unique_email` | Unique Index | `email` | Fast O(1) user lookups and login authentication. |
| `tenants_business` | `idx_biz_status` | Standard Index | `status` | Filter active tenants in tenant middleware. |
| `tenants_businessmember` | `unique_business_member` | Unique Constraint | `(business_id, user_id)` | Prevents duplicate user memberships in same tenant. |
| `tenants_location` | `unique_active_default_loc` | Conditional Unique | `(business_id)` WHERE `is_default=True AND is_active=True` | Enforces exactly one active default branch per business. |
| `catalog_category` | `unique_active_category` | Conditional Unique | `(business_id, name)` WHERE `is_active=True` | Prevents duplicate active category names within tenant. |
| `catalog_unit` | `unique_active_unit` | Conditional Unique | `(business_id, short_name)` WHERE `is_active=True` | Prevents duplicate active UOM abbreviations per tenant. |
| `catalog_product` | `unique_active_sku` | Conditional Unique | `(business_id, sku)` WHERE `is_active=True` | Unique SKU per business tenant. |
| `catalog_product` | `unique_active_barcode` | Conditional Unique | `(business_id, barcode)` WHERE `is_active=True AND barcode IS NOT NULL` | Instant barcode scanning without cross-product collisions. |
| `inventory_batch` | `unique_active_batch` | Conditional Unique | `(business_id, product_id, location_id, batch_number)` WHERE `is_active=True` | Enforces unique batch number per product per location. |
| `inventory_stockbalance` | `unique_stock_balance` | Unique Constraint | `(business_id, location_id, product_id)` | Single balance row per product/location pair. |
| `purchases_purchase` | `unique_active_pur_num` | Conditional Unique | `(business_id, purchase_number)` WHERE `is_active=True` | Sequential purchase bill numbering per tenant. |
| `sales_invoice` | `unique_active_inv_num` | Conditional Unique | `(business_id, invoice_number)` WHERE `is_active=True` | Sequential tax invoice numbering per tenant. |
| `platform_admin_auditlog` | `idx_audit_cat_time` | Composite Index | `(category, -occurred_at)` | Ultra-fast compliance filtering by category & date. |
| `platform_admin_auditlog` | `idx_audit_action_time` | Composite Index | `(action, -occurred_at)` | Fast forensic search by action verb. |
| `platform_admin_auditlog` | `idx_audit_biz_time` | Composite Index | `(business_id, -occurred_at)` | Instant tenant-specific audit trail retrieval. |
| `platform_admin_alert` | `idx_alert_dedupe` | Standard Index | `dedupe_key` | Real-time alert deduplication lookup. |
