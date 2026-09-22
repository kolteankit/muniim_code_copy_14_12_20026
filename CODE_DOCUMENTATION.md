# Mini ERP Code Documentation

## 1. Document Information

| Item | Verified value |
|---|---|
| Project | `mini_erp` / Mini ERP Backend |
| Framework | Django 6.0.7 |
| API framework | Django REST Framework 3.17.1 |
| Python | Not pinned or identifiable from repository files; requires runtime verification |
| Database | PostgreSQL via `DATABASE_URL` or individual `DB_*` settings |
| Documentation version | 2.0 |
| Last updated | 2026-09-12 |

## 2. Project Overview

This modular monolithic Django backend supports multi-business retail and pharmacy operations. Users own or join businesses, and operational records are scoped by a `business` foreign key. The active business is selected with `X-Business-Id`; active membership is checked by `core.permissions.IsBusinessMember`.

Capabilities are divided into accounts, tenants, catalog, partners, inventory, purchases, sales, pharmacy, and reports. All modules run in one Django process and use one relational database; this is not a microservice deployment.

## 3. Technology Stack

| Technology | Version/configuration | Role in this project |
|---|---|---|
| Django | 6.0.7 | ORM, routing, admin, middleware, authentication base, migrations |
| Django REST Framework | 3.17.1 | API views, serializers, permissions, pagination, exception integration |
| SimpleJWT | 5.5.1 | JWT access/refresh authentication and token blacklist rotation |
| PostgreSQL | `psycopg2-binary` 2.9.12 | Configured database backend and driver |
| `dj-database-url` | 3.1.2 | Parses `DATABASE_URL` when present |
| `python-decouple` | 3.8 | Reads environment configuration |
| `django-cors-headers` | 4.9.0 | CORS middleware |
| `django-filter` | 26.1 | Installed, but no project filter backend was found in inspected views |
| `drf-spectacular` | 0.30.0 | OpenAPI schema and Swagger UI |
| ReportLab | 5.0.0 | Purchase and invoice PDF generation |
| WhiteNoise | 6.12.0 | Static-file storage |
| Gunicorn | 26.0.0 | Production WSGI server dependency |

Redis, Celery, and SQLite fallback configuration are not present in the current source.

## 4. Project Structure

```text
mini_erp/
├── manage.py
├── requirements.txt
├── db.sqlite3                         # Present, but not selected by settings
├── config/                            # Settings, root URLs, ASGI, WSGI
├── core/                              # Abstract models, middleware, permissions, errors, pagination
├── accounts/                          # User and authentication
├── tenants/                           # Businesses, members, locations, feature capability matrix
├── catalog/                           # Categories, units, products (with dynamic JSON attributes)
├── partners/                          # Customers and suppliers
├── inventory/                         # Stock balances, universal batches, and movement ledger
├── purchases/                         # Purchases and purchase items (with metadata)
├── sales/                             # Invoices and invoice items (with metadata)
├── reports/                           # Reporting queries and response serializers
├── pharmacy/                          # Medicine profiles and prescriptions (vertical pluggable module)
├── static/                            # Static source directory
├── templates/invoice_template.html    # Present template; PDF services use ReportLab directly
└── *.md                               # Documentation
```

Each project app has an initial migration and tests. Services/repositories are used by partners, purchases, sales, and reports; inventory has a service function.

## 5. Architecture and Request Flow

```text
HTTP request
  -> security/CORS/WhiteNoise/session/auth/business middleware
  -> root URL include
  -> JWT authentication
  -> view permission classes
  -> serializer validation
  -> view, service, repository, and Django ORM
  -> PostgreSQL
  -> serializer or explicit Response/FileResponse
```

`CurrentBusinessResolver` validates `X-Business-Id` as a UUID and sets `request.business_id`; it does not authorize membership. `IsBusinessMember` checks an active `BusinessMember`. `TenantModel` supplies UUID identity, business ownership, and audit fields to tenant records. `AuditModel` supplies soft-active and audit fields.

## 6. Module Documentation

### Accounts

`accounts.User` uses email as `USERNAME_FIELD`, supports `admin` and `staff`, and hashes passwords through `UserManager.create_user`. Registration forces `role='staff'`. `LoginView` extends SimpleJWT and adds a scoped throttle, a five-failure/15-minute email-based lockout, and `LoginAttempt` rows; sets HttpOnly `access_token` and `refresh_token` cookies. `CookieJWTAuthentication` authenticates incoming requests via the `access_token` cookie. `TokenRefreshCookieView` rotates tokens via the `refresh_token` cookie. `LogoutView` blacklists the refresh token and clears both cookies. Routes are under `/api/auth/`.

### Tenants

`BusinessViewSet` lists active businesses for active members. Creation atomically creates the owner membership and default `Main Store` location. Owners alone update or soft-delete businesses. `BusinessMemberViewSet` is business-header scoped; owners manage membership, while active members list/retrieve. `LocationViewSet` is member-scoped and soft-deletes locations. Membership roles are `OWNER`, `MANAGER`, and `STAFF`, distinct from `User.role`.

### Catalog

Category, unit, and product ViewSets require authentication and active membership. Querysets are active and business scoped. Create assigns business/user audit data; destroy sets `is_active=False`. Search and ordering are configured per view. Serializers reject cross-business category/unit/product references. Conditional active uniqueness exists for category name, unit short name, product SKU, and product barcode.

### Partners

Customer and supplier list/detail APIViews require authentication and active membership. Services delegate to repositories, which filter by business and active rows, search name/code/email/phone, generate codes through model `save()`, and soft-delete. Lists use `page`, `page_size`, `count`, `total_pages`, `current_page`, `next_page`, `previous_page`, and `results`. Phone validation requires at least seven digits after non-digits are removed.

### Inventory

`StockBalance` stores quantity per business/location/product, `Batch` stores universal batch/expiry tracking for any business with batch tracking enabled, and `StockMovement` is an append-only ledger. `record_stock_movement` is atomic, validates ownership, locks or creates the balance, validates optional batches, rejects non-positive quantities and insufficient outbound stock, updates batch quantity when supplied, and records before/after quantities. APIs support batch CRUD (`/api/inventory/batches/`), manual in/out, count adjustment, current stock, history, and low-stock queries.

### Purchases and Sales

Purchase and invoice headers are business/location scoped with dynamic `metadata` JSONFields for arbitrary vertical tags. Adding a purchase item computes `line_total`, records `PURCHASE_IN`, and recalculates totals. Adding an invoice item computes `line_total`, records `SALE_OUT`, and recalculates totals. Core sales and purchases models are completely decoupled from vertical domains (no foreign keys to pharmacy). Both domains generate ReportLab PDFs.

### Reports

Reports has no database model. Its repository aggregates active, business-scoped invoices, invoice items, products, and stock balances for today/month, top-selling products, stock, dashboard, and recent invoices. Responses are direct JSON objects.

### Pharmacy

Pharmacy is an isolated vertical pluggable module. Pharmacy ViewSets require authentication, active membership, and `IsPharmacyBusiness` (or the `has_prescriptions` feature flag). Medicine profiles provide regulatory data one-to-one with products; prescriptions link to sales invoices and contain prescription items. Generic batch tracking is delegated to core `inventory.Batch`. Non-pharmacy businesses without pharmacy capabilities receive 403 on pharmacy routes.

### Core

`AuditModel` and `TenantModel` define shared persistence fields. `CurrentBusinessResolver` validates the business header. `IsBusinessMember` checks active membership. `custom_exception_handler` wraps DRF-generated errors as `{success: false, message, errors}`. `StandardResultsPagination` defaults to 10 and allows `page_size` up to 100.

## 7. Authentication and Authorization

Registration and login/refresh are public. Normal API defaults use JWT authentication and `IsAuthenticated`. Access tokens last one hour; refresh tokens last seven days, rotate, and blacklist after rotation. Logout requires authentication and blacklists the supplied refresh token.

Business operations require the UUID header plus active `BusinessMember`. Owner-only mutations use `IsBusinessOwner`. Pharmacy routes additionally require `Business.industry_type == PHARMACY`. `User.role` is not used by inspected operational permission classes; membership role is used for owner checks. There is no separate admin/staff permission policy across catalog, inventory, purchases, sales, or reports.

## 8. API Summary

The verified route matrix is in [API_REFERENCE_DOCUMENT.md](API_REFERENCE_DOCUMENT.md). Prefixes are `/api/auth/`, `/api/tenants/`, `/api/catalog/`, `/api/inventory/`, `/api/`, `/api/reports/`, and `/api/pharmacy/`. Swagger and schema are `/api/docs/` and `/api/schema/`.

Catalog, tenant, and pharmacy router lists use DRF pagination. Partner, purchase, and sales lists use the custom paginator object described above. Error envelopes are not uniform because several views return manual responses.

## 9. Business Workflows

1. Register -> login -> receive JWT.
2. Create a business -> owner membership and `Main Store` are created atomically.
3. Send the business UUID -> membership and pharmacy checks run.
4. Create catalog and partner records.
5. Create a purchase header, then items -> stock increases and totals recalculate.
6. Create an invoice header, then items -> stock decreases if sufficient and totals recalculate.
7. Query reports for the active business.
8. Delete purchase/sale records -> soft-delete and reverse associated stock.

## 10. Validation, Errors, and Side Effects

Serializers validate related-object ownership, positive quantities, non-negative unit prices, active uniqueness, and partner phone length. Invalid business UUIDs return direct 400 responses. Permission failures return 403; missing active objects return 404; protected partner deletes return 409; service validation failures return 400. Automatic side effects include sequential codes (`CUST-`, `SUP-`, `PUR-`, `INV-YYYY-`, `PRD-`), soft deletion, stock ledger writes, batch quantity changes, totals, default-location creation, and PDF responses.

## 11. Testing

Tests cover password hashing, login logging and authentication, business/member/location isolation, catalog cross-business protection, partner isolation and code generation, stock movement and insufficient stock, purchase stock increase/reversal, sales stock decrease/rollback, reports, pharmacy gating/batches, and middleware UUID validation. A complete test run was not verified in this session because the active global interpreter lacks `decouple`; use the repository virtual environment.

## 12. Configuration and Deployment

`SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, SSL/cookie/HSTS flags, and database values are environment-driven. `DATABASE_URL` takes precedence; otherwise PostgreSQL uses `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT`. CORS and CSRF trusted origins are configured for local ports and the Render frontend. Static files use `STATIC_URL`, `STATIC_ROOT`, and WhiteNoise. Gunicorn and WSGI/ASGI entry points are present. No deployment manifest or environment example file was found.

## 13. Known Limitations

- Python version is not pinned.
- `db.sqlite3` exists, but settings do not configure SQLite.
- Purchase/sales item update methods exist in repositories but item PUT/PATCH URLs do not.
- `django-filter` is installed but not wired in inspected views.
- Error envelopes differ between global DRF exceptions and manual responses.
- The business middleware validates UUID format only; membership is a permission concern.
- No reports models or data migrations were found.
