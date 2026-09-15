# Mini ERP Database Documentation

## 1. Database Overview

The project uses Django ORM migrations and is configured for PostgreSQL. `DATABASE_URL` is parsed when present; otherwise PostgreSQL is built from `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT`. `db.sqlite3` is present in the repository but is not selected by current settings. Tenant isolation is application-enforced through a `business` foreign key and active `BusinessMember` checks; it is not a separate database/schema-per-tenant design.

Project apps each contain one `0001_initial.py`; no later project migration or data migration was found. Django, SimpleJWT blacklist, session, admin, and content-type migrations also create framework tables.

## 2. Model Inventory

Default Django table names are shown because no `db_table` override was found.

| App/model | Table | Purpose | Primary key | Important relationships |
|---|---|---|---|---|
| accounts.User | `accounts_user` | Email-based user | UUID `id` | Owns businesses; memberships; audit references |
| accounts.LoginAttempt | `accounts_loginattempt` | Login audit | BigAutoField | Optional user |
| tenants.Business | `tenants_business` | Tenant/business | UUID `id` | Owner, members, locations, all tenant records |
| tenants.BusinessMember | `tenants_businessmember` | User membership | UUID `id` | Business and user |
| tenants.Location | `tenants_location` | Store/warehouse | UUID `id` | Business, stock, purchases, invoices, batches |
| catalog.Category | `catalog_category` | Product category | UUID inherited | Business, products |
| catalog.Unit | `catalog_unit` | Measurement unit | UUID inherited | Business, products |
| catalog.Product | `catalog_product` | Sellable product with dynamic JSON attributes | UUID inherited | Category, unit, stock, transactions, pharmacy |
| partners.Customer | `partners_customer` | Sales customer | UUID inherited | Business, invoices |
| partners.Supplier | `partners_supplier` | Purchase supplier | UUID inherited | Business, purchases |
| inventory.StockBalance | `inventory_stockbalance` | Quantity by location/product | UUID inherited | Business, location, product |
| inventory.Batch | `inventory_batch` | Universal batch and expiry tracking | UUID inherited | Business, location, product, movements/items |
| inventory.StockMovement | `inventory_stockmovement` | Stock ledger | UUID | Business, location, product, optional batch |
| purchases.Purchase | `purchases_purchase` | Purchase header with metadata | UUID inherited | Business, location, supplier, items |
| purchases.PurchaseItem | `purchases_purchaseitem` | Purchase line with metadata | UUID | Purchase, product, optional batch |
| sales.Invoice | `sales_invoice` | Sales invoice header with metadata | UUID inherited | Business, location, optional customer, items |
| sales.InvoiceItem | `sales_invoiceitem` | Invoice line with metadata | UUID | Invoice, product, optional batch |
| pharmacy.MedicineProfile | `pharmacy_medicineprofile` | Pharmacy regulatory metadata | UUID inherited | One-to-one product |
| pharmacy.Prescription | `pharmacy_prescription` | Patient prescription | UUID inherited | Business, items, optional invoice |
| pharmacy.PrescriptionItem | `pharmacy_prescriptionitem` | Prescribed product line | UUID | Prescription, product |

`reports.Report` does not exist; reports are query/service outputs. Abstract `core.AuditModel` and `core.TenantModel` do not create tables.

## 3. Shared Abstract Fields

Every `TenantModel` model listed above includes these fields: `id` UUID primary key, `business` foreign key to `tenants_business` with `CASCADE`, `is_active` boolean default `True`, `created_by` nullable/blank foreign key to `accounts_user` with `SET_NULL` and reverse name disabled (`related_name='+'`), `updated_by` with the same options, `created_at` auto-created timestamp, and `updated_at` auto-updated timestamp. `TenantModel` is `AuditModel` plus `id` and `business`.

Every `AuditModel`-derived non-tenant model (`StockMovement`, `PurchaseItem`, and `InvoiceItem`) includes `is_active`, nullable `created_by`/`updated_by` with `SET_NULL`, and `created_at`/`updated_at` as above.

## 4. Field-Level Schema

### accounts.User (`accounts_user`)

| Field | Type/options | Null/blank/default | Key/relationship |
|---|---|---|---|
| `id` | UUIDField, `default=uuid.uuid4`, `editable=False` | no | PK |
| `name` | CharField, `max_length=100` | no | |
| `email` | EmailField | no | unique; login identifier |
| `role` | CharField, `max_length=20`, choices `admin/Admin`, `staff/Staff` | default `staff` | |
| `is_active` | BooleanField | default `True` | |
| `is_staff` | BooleanField | default `False` | Django admin flag |
| `phone` | CharField, `max_length=15` | null/blank allowed | |
| `created_at` | DateTimeField, `auto_now_add=True` | | |
| `updated_at` | DateTimeField, `auto_now=True` | | |
| inherited auth fields | `AbstractBaseUser`/`PermissionsMixin` fields | | password, last login, groups, permissions |

`__str__()` returns email. `UserManager.create_user` normalizes email and hashes the password. `create_superuser` uses role `admin`, `is_staff=True`, and `is_superuser=True`.

### accounts.LoginAttempt (`accounts_loginattempt`)

| Field | Type/options | Null/blank/default | Key/relationship |
|---|---|---|---|
| `id` | Django default BigAutoField | no | PK |
| `email` | EmailField | no | |
| `user` | ForeignKey User, `SET_NULL`, `related_name=login_attempts` | null/blank | optional |
| `is_success` | BooleanField | no | |
| `ip_address` | GenericIPAddressField | null/blank | |
| `attempted_at` | DateTimeField, `auto_now_add=True` | | |

### tenants.Business (`tenants_business`)

| Field | Type/options | Null/blank/default | Key/relationship |
|---|---|---|---|
| `id` | UUIDField, default UUID, non-editable | no | PK |
| `owner` | ForeignKey User, `PROTECT`, `related_name=owned_businesses` | no | required |
| `name` | CharField, max 150 | no | |
| `industry_type` | CharField max 20; `GENERAL_RETAIL`, `PHARMACY` | default `GENERAL_RETAIL` | |
| `phone` | CharField max 20 | null/blank | |
| `email` | EmailField | null/blank | |
| `address_line1`, `address_line2` | CharField max 200 | null/blank | |
| `city`, `state` | CharField max 100 | null/blank | |
| `pincode` | CharField max 10 | null/blank | |
| `gstin` | CharField max 20 | null/blank | |
| `logo_url` | URLField | null/blank | |
| `currency` | CharField max 10 | default `INR` | |
| `timezone` | CharField max 50 | default `Asia/Kolkata` | |
| `is_active` | BooleanField | default `True` | |
| `created_at`, `updated_at` | DateTimeField auto add/auto update | | |

`is_pharmacy` compares `industry_type` with `PHARMACY`; `__str__()` returns name.

### tenants.BusinessMember (`tenants_businessmember`)

| Field | Type/options | Null/blank/default | Key/relationship |
|---|---|---|---|
| `id` | UUIDField, default UUID, non-editable | no | PK |
| `business` | ForeignKey Business, `CASCADE`, `related_name=members` | no | required |
| `user` | ForeignKey User, `CASCADE`, `related_name=business_memberships` | no | required |
| `role` | CharField max 10; `OWNER`, `MANAGER`, `STAFF` | default `STAFF` | |
| `is_active` | BooleanField | default `True` | |
| `joined_at` | DateTimeField auto add | | |

Constraint: unique `(business, user)` named `unique_business_member`.

### tenants.Location (`tenants_location`)

| Field | Type/options | Null/blank/default | Key/relationship |
|---|---|---|---|
| `id` | UUIDField, default UUID, non-editable | no | PK |
| `business` | ForeignKey Business, `CASCADE`, `related_name=locations` | no | required |
| `name` | CharField max 150 | no | |
| `type` | CharField max 20; `STORE`, `WAREHOUSE` | default `STORE` | |
| `address_line1` | CharField max 200 | null/blank | |
| `city`, `state` | CharField max 100 | null/blank | |
| `pincode` | CharField max 10 | null/blank | |
| `is_default` | BooleanField | default `False` | |
| `is_active` | BooleanField | default `True` | |
| `created_at`, `updated_at` | DateTimeField auto add/auto update | | |

Conditional unique constraint: one active default location per business. `save()` clears other defaults atomically.

### catalog.Category (`catalog_category`)

Shared tenant fields plus `name` CharField max 150 and `description` TextField null/blank. Ordered by `name`. Conditional unique constraint `(business, name)` when active, named `unique_active_category_per_business`. `__str__()` includes name and business name.

### catalog.Unit (`catalog_unit`)

Shared tenant fields plus `name` CharField max 50 and `short_name` CharField max 20. Ordered by `name`. Conditional unique constraint `(business, short_name)` when active, named `unique_active_unit_per_business`. `__str__()` includes both names.

### catalog.Product (`catalog_product`)

| Field | Type/options | Null/blank/default | Key/relationship |
|---|---|---|---|
| shared tenant fields | See section 3 | | |
| `category` | ForeignKey Category, `PROTECT`, `related_name=products` | no | required |
| `unit` | ForeignKey Unit, `PROTECT`, `related_name=products` | no | required |
| `name` | CharField max 150 | no | |
| `sku` | CharField max 50 | no | conditionally unique by business when active |
| `barcode` | CharField max 50 | null/blank | conditionally unique by business when non-null and active |
| `purchase_price`, `selling_price`, `mrp` | DecimalField max 12, decimal 2 | `mrp` default 0 | |
| `reorder_level` | PositiveIntegerField | default 10 | |
| `tracking_type` | CharField max 20; `STANDARD`, `BATCH_EXPIRY`, `SERIAL` | default `STANDARD` | |
| `description` | TextField | null/blank | |

Conditional constraints are named `unique_active_product_sku_per_business` and `unique_active_product_barcode_per_business`. `save()` generates a `PRD-####` SKU when blank. `__str__()` returns name and SKU.

### partners.Customer and partners.Supplier

Both use shared tenant fields and these BasePartner fields: `name` CharField 150; `email` EmailField null/blank; `phone` CharField 20 null/blank; `gst_number` CharField 20 null/blank; `address` TextField null/blank; `city` and `state` CharField 100 null/blank; `country` CharField 100 default `India`; `pincode` CharField 10 null/blank.

`Customer` adds `customer_code` CharField max 30, blank allowed. `Supplier` adds `supplier_code` with the same options. Each has an active conditional unique constraint on `(business, code)`, named `unique_active_customer_code_per_business` or `unique_active_supplier_code_per_business`. Model `save()` generates `CUST-####` or `SUP-####`; ordering is `-created_at`; `__str__()` returns code and name. No uniqueness is declared for GST number.

### inventory.StockBalance (`inventory_stockbalance`)

| Field | Type/options | Null/blank/default | Key/relationship |
|---|---|---|---|
| shared tenant fields | See section 3 | | |
| `location` | ForeignKey Location, `PROTECT`, `related_name=stock_balances` | no | |
| `product` | ForeignKey Product, `PROTECT`, `related_name=stock_balances` | no | |
| `quantity` | IntegerField | default 0 | |
| `reserved_quantity` | IntegerField | default 0 | |

Unique `(business, location, product)` named `unique_stock_balance`. `available_quantity` returns `max(0, quantity-reserved_quantity)`.

### inventory.StockMovement (`inventory_stockmovement`)

Audit fields plus: `id` UUID primary key; `business` FK Business `CASCADE` related `stock_movements`; `location` FK Location `PROTECT` related `stock_movements`; `product` FK Product `PROTECT` related `stock_movements`; optional `batch` FK ProductBatch `SET_NULL`; `movement_type` CharField max 30 with `PURCHASE_IN`, `SALE_OUT`, `ADJUSTMENT_IN`, `ADJUSTMENT_OUT`, `TRANSFER_IN`, `TRANSFER_OUT`, `RETURN_IN`; `quantity` PositiveIntegerField; `before_quantity` and `after_quantity` IntegerField; `source_type` CharField max 50; optional `source_id` UUID; optional `reason` TextField. Ordered newest first. There are no model check constraints.

### purchases.Purchase (`purchases_purchase`)

Tenant fields plus: `location` FK Location `PROTECT`; `supplier` FK Supplier `PROTECT`; `purchase_number` CharField 50 blank; `purchase_date` DateField required; `subtotal`, `discount_amount`, `tax_amount`, `total_amount` DecimalField max 12/2 default 0; `status` CharField max 20 choices `DRAFT`, `RECEIVED`, `CANCELLED`, default `RECEIVED`; nullable/blank `notes` TextField. Active unique `(business, purchase_number)` named `unique_active_purchase_number_per_business`. `save()` generates `PUR-####`; ordering is purchase date descending then created date.

### purchases.PurchaseItem (`purchases_purchaseitem`)

Audit fields plus UUID `id`; `purchase` FK Purchase `CASCADE`, related `items`; `product` FK Product `PROTECT`, related `purchase_items`; optional `batch` FK ProductBatch `SET_NULL`; `quantity` PositiveIntegerField; `unit_price` Decimal max 12/2; `discount_amount` and `tax_amount` Decimal max 12/2 default 0; `line_total` Decimal max 12/2 required. Ordered by `created_at`.

### sales.Invoice (`sales_invoice`)

Tenant fields plus: `location` FK Location `PROTECT`; optional `customer` FK Customer `PROTECT`; optional `prescription` FK Prescription `SET_NULL`; `invoice_number` CharField 50 blank; `invoice_date` DateField; `subtotal`, `discount_amount`, `tax_amount`, `total_amount` Decimal max 12/2 default 0; `payment_status` choices `PAID`, `UNPAID`, `PARTIAL`, default `PAID`; `sale_status` choices `COMPLETED`, `DRAFT`, `CANCELLED`, default `COMPLETED`; nullable/blank `remarks` TextField. Active unique `(business, invoice_number)` named `unique_active_invoice_number_per_business`. `save()` generates `INV-<current year>-####`.

### sales.InvoiceItem (`sales_invoiceitem`)

Audit fields plus UUID `id`; `invoice` FK Invoice `CASCADE`, related `items`; `product` FK Product `PROTECT`, related `invoice_items`; optional `batch` FK ProductBatch `SET_NULL`; `quantity` PositiveIntegerField; `unit_price`, `discount_amount`, `tax_amount`, `line_total` Decimal max 12/2, with discount/tax default 0 and line total required. Ordered by `created_at`.

### pharmacy.MedicineProfile (`pharmacy_medicineprofile`)

Tenant fields plus `product` OneToOne Product `CASCADE`, related `medicine_profile`; `dosage_form` CharField 50 required; nullable/blank `strength` CharField 50; nullable/blank `composition` TextField; `schedule_type` CharField 20 choices `NONE`, `SCHEDULE_H`, `SCHEDULE_H1`, `SCHEDULE_X`, `NARCOTIC`, default `NONE`; `requires_prescription` Boolean default `False`; nullable/blank `storage_temperature` CharField 50.

### pharmacy.ProductBatch (`pharmacy_productbatch`)

Tenant fields plus `product` FK Product `PROTECT`; `location` FK Location `PROTECT`; `batch_number` CharField 50; nullable/blank `manufacture_date` DateField; `expiry_date` DateField; `purchase_price`, `selling_price`, `mrp` Decimal max 12/2 with MRP default 0; `initial_quantity` and `current_quantity` PositiveIntegerField. Active unique `(business, product, location, batch_number)` named `unique_active_product_batch_per_location`. `is_expired` compares expiry with current date. Ordered by expiry.

### pharmacy.Prescription (`pharmacy_prescription`)

Tenant fields plus `doctor_name` CharField 150; nullable/blank `doctor_registration_no` CharField 50; `patient_name` CharField 150; nullable/blank `patient_phone` CharField 20; nullable/blank `patient_age` PositiveIntegerField; nullable/blank `patient_gender` CharField 10; `prescription_date` DateField; nullable/blank `notes` TextField. Ordered by prescription date descending.

### pharmacy.PrescriptionItem (`pharmacy_prescriptionitem`)

Audit fields plus UUID `id`; `prescription` FK Prescription `CASCADE`, related `items`; `product` FK Product `PROTECT`, related `prescription_items`; nullable/blank `dosage` CharField 100; nullable/blank `frequency` CharField 50; nullable/blank `duration_days` PositiveIntegerField; `quantity` PositiveIntegerField.

## 5. Relationship Summary

- User -> Business: one-to-many owner, `PROTECT`.
- User <-> Business: many-to-many through BusinessMember, unique per pair.
- Business -> Location and memberships: one-to-many, `CASCADE`.
- Business -> tenant records: one-to-many through TenantModel, `CASCADE`.
- Category/Unit -> Product: one-to-many, `PROTECT` from Product.
- Product -> StockBalance: one-to-many, `PROTECT`.
- Location/Product -> StockBalance: one-to-many, `PROTECT`; balance unique per business/location/product.
- Business/Location/Product -> StockMovement: one-to-many; business cascade, location/product protect.
- Supplier -> Purchase and Customer -> Invoice: one-to-many, protected.
- Purchase/Invoice -> items: one-to-many, cascade; Product -> items protected.
- Product -> MedicineProfile: one-to-one, product deletion cascades.
- Product/Location -> ProductBatch: one-to-many, protected.
- Prescription -> PrescriptionItem: one-to-many, cascade.
- Prescription -> Invoice: optional one-to-many, invoice deletion sets prescription link null.
- ProductBatch -> movement/purchase/sale items: optional one-to-many, set null.

Required relationships are non-null unless explicitly called optional above. Reverse names are listed in the model sections; audit user reverse relations are disabled.

## 6. ER Diagrams

```mermaid
erDiagram
    USER ||--o{ BUSINESS : owns
    USER ||--o{ BUSINESS_MEMBER : joins
    BUSINESS ||--o{ BUSINESS_MEMBER : has
    BUSINESS ||--o{ LOCATION : has
    BUSINESS ||--o{ CATEGORY : scopes
    BUSINESS ||--o{ UNIT : scopes
    BUSINESS ||--o{ PRODUCT : scopes
    CATEGORY ||--o{ PRODUCT : groups
    UNIT ||--o{ PRODUCT : measures
    BUSINESS ||--o{ STOCK_BALANCE : scopes
    LOCATION ||--o{ STOCK_BALANCE : stores
    PRODUCT ||--o{ STOCK_BALANCE : balances
    BUSINESS ||--o{ STOCK_MOVEMENT : records
    LOCATION ||--o{ STOCK_MOVEMENT : occurs_at
    PRODUCT ||--o{ STOCK_MOVEMENT : moves
```

```mermaid
erDiagram
    BUSINESS ||--o{ CUSTOMER : has
    BUSINESS ||--o{ SUPPLIER : has
    SUPPLIER ||--o{ PURCHASE : supplies
    LOCATION ||--o{ PURCHASE : receives_at
    PURCHASE ||--o{ PURCHASE_ITEM : contains
    PRODUCT ||--o{ PURCHASE_ITEM : purchased
    CUSTOMER ||--o{ INVOICE : buys
    LOCATION ||--o{ INVOICE : sells_at
    INVOICE ||--o{ INVOICE_ITEM : contains
    PRODUCT ||--o{ INVOICE_ITEM : sold
    PRODUCT ||--o| MEDICINE_PROFILE : describes
    PRODUCT ||--o{ PRODUCT_BATCH : batched
    LOCATION ||--o{ PRODUCT_BATCH : stores
    PRESCRIPTION ||--o{ PRESCRIPTION_ITEM : contains
    PRODUCT ||--o{ PRESCRIPTION_ITEM : prescribed
    PRESCRIPTION o|--o{ INVOICE : attached_to
```

## 7. Constraints and Integrity

Database constraints include all conditional active uniqueness constraints listed above, unique business membership, unique stock balance, foreign-key delete behaviors, and the one-active-default-location constraint. Quantity positivity is enforced by `PositiveIntegerField` on relevant item/batch fields; `StockBalance.quantity` and `reserved_quantity` are plain integers without database checks. Service-level stock integrity rejects non-positive movement amounts and outbound amounts above available balance. Serializer-level ownership validation prevents cross-business foreign keys through APIs.

## 8. Migration History

The repository contains one initial migration for each project app: accounts, catalog, inventory, partners, pharmacy, purchases, sales, and tenants. `core`, `reports`, and the project configuration have no database migration because core models are abstract and reports has no models. Migration dependencies connect app models to the custom user and related apps. No later schema/data migrations were found. The current applied migration state was not verified because the first management command used a global interpreter missing `decouple`.

## 9. Database Workflows

### Business creation

`Business` is inserted, then an owner `BusinessMember` and default `Location` named `Main Store` are inserted inside one transaction.

### Purchase

```text
Purchase header
  -> PurchaseItem
  -> record_stock_movement(PURCHASE_IN)
  -> StockBalance quantity increases
  -> StockMovement ledger row is appended
  -> Purchase totals are recalculated
```

Deleting a purchase/item performs the reverse adjustment and soft-deletes the source rows.

### Sale

```text
Invoice header
  -> InvoiceItem
  -> record_stock_movement(SALE_OUT)
  -> StockBalance quantity decreases
  -> StockMovement ledger row is appended
  -> Invoice totals are recalculated
```

Insufficient stock raises validation and the atomic transaction prevents the item/stock change. Deleting a sale/item performs an inbound reversal and soft-deletes the source rows.
