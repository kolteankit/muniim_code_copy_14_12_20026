# Mini ERP API Testing Guide

This guide follows the routes and validation currently implemented in the repository. It does not assume fields or endpoints that are absent from the serializers and URL files.

## Prerequisites

1. Activate the repository virtual environment and install `requirements.txt`.
2. Configure `SECRET_KEY` and PostgreSQL through `DATABASE_URL` or the `DB_*` variables.
3. Run migrations and start Django.
4. Use `http://127.0.0.1:8000` as the local base URL.

The global interpreter used during the documentation audit did not have `decouple`; run commands from the project environment.

## Headers

Public authentication routes need `Content-Type: application/json`. Authenticated routes use:

```text
Authorization: Bearer <ACCESS_TOKEN>
X-Business-Id: <BUSINESS_UUID>
```

`X-Business-Id` must be a valid UUID and must identify a business where the user has an active `BusinessMember`. Pharmacy endpoints additionally require `industry_type=PHARMACY`.

## 1. Authentication

### Register

`POST /api/auth/register/`

```json
{"name":"Test User","email":"test@example.com","password":"test1234"}
```

The implementation creates a staff user and returns 201. Passwords are hashed. The request does not create a business.

### Login

`POST /api/auth/login/`

```json
{"email":"test@example.com","password":"test1234"}
```

Store `access` and `refresh` from the response. Failed attempts create `LoginAttempt` rows; five failures for the same email within 15 minutes trigger 429.

### Create a business

`POST /api/tenants/businesses/` with the access token and no business header is the first tenant operation. Send fields accepted by `BusinessSerializer`, such as `name`, `industry_type`, address/contact fields, `currency`, and `timezone`. Verify that the response creates an OWNER membership and a default `Main Store` location.

### Discover/select a business

Use `GET /api/tenants/my-businesses/` or `GET /api/tenants/businesses/`. Send the selected business UUID as `X-Business-Id` for business-scoped tests.

### Verify profile/logout

- `GET /api/auth/me/` with the access token.
- `POST /api/auth/logout/` with `{"refresh":"<REFRESH_TOKEN>"}` and the access token.
- `POST /api/auth/refresh/` with the refresh token before logout, then verify the blacklisted token is rejected after logout.

## 2. Tenant and location checks

With the business header:

- `GET /api/tenants/locations/`
- `POST /api/tenants/locations/` with `name` and optional `type`
- `PATCH /api/tenants/locations/<id>/` with `is_default: true`
- `GET /api/tenants/members/`

Verify staff members can read but only owners can create/update/delete memberships. Verify an inactive member receives 403. Verify a malformed business header receives 400.

## 3. Catalog checks

Create a category, unit, and product using the selected business. Product references must use category and unit from the same business.

- `GET/POST /api/catalog/categories/`
- `GET/PUT/PATCH/DELETE /api/catalog/categories/<id>/`
- `GET/POST /api/catalog/units/`
- `GET/PUT/PATCH/DELETE /api/catalog/units/<id>/`
- `GET/POST /api/catalog/products/`
- `GET/PUT/PATCH/DELETE /api/catalog/products/<id>/`

Verify duplicate active category names, unit short names, product SKUs, and product barcodes are rejected within one business but allowed across businesses. Verify delete hides the row rather than physically deleting it. Use `search`, `ordering`, `page`, and `page_size` as supported by the relevant ViewSet.

## 4. Partners

Create a customer and supplier with `POST /api/customers/` and `POST /api/suppliers/`. The code is generated when omitted. List with `search`, `page`, and `page_size`; verify the custom pagination fields. Verify detail, PUT/PATCH, and soft delete. A phone with fewer than seven digits after digit extraction should fail validation. A protected related customer/supplier delete returns 409.

## 5. Inventory

Use a business-owned active location and product.

- `POST /api/inventory/stock-in/` with `location_id`, `product_id`, `quantity`, optional `batch_id` and `remarks`.
- `GET /api/inventory/current-stock/` with optional `location_id` and `product_id`.
- `POST /api/inventory/stock-out/` with the same movement body.
- `POST /api/inventory/stock-adjustment/` with `new_stock`.
- `GET /api/inventory/history/` with optional `location_id`, `product_id`, and `type`.
- `GET /api/inventory/low-stock/`.

Verify every successful movement changes `StockBalance` and creates `StockMovement`. Verify outbound quantities above balance return 400 without reducing stock. Verify adjustment to the current quantity returns `No adjustment needed`.

## 6. Purchase-to-stock test

1. Create a supplier and location.
2. `POST /api/purchases/` with `location`, `supplier`, and `purchase_date`.
3. `POST /api/purchase-items/` with `purchase`, `product`, `quantity`, and `unit_price`, plus optional discount/tax/batch.
4. Verify stock increases, a `PURCHASE_IN` movement exists, line total is calculated, and purchase totals are recalculated.
5. `GET /api/purchases/<id>/pdf/` and verify an `application/pdf` attachment.
6. Delete the item or purchase and verify stock is reversed and source records become inactive.

The current API has no purchase-item PUT/PATCH route; do not test one as an implemented endpoint.

## 7. Sales-to-stock test

1. Create a customer and seed stock through inventory or a purchase.
2. `POST /api/invoices/` with location, optional customer/prescription, and invoice date.
3. `POST /api/invoice-items/` with invoice, product, quantity, and unit price.
4. Verify stock decreases, a `SALE_OUT` movement exists, line total is calculated, and invoice totals are recalculated.
5. Try a quantity larger than stock and verify 400 with unchanged balance.
6. Test PDF output at `/api/invoices/<id>/pdf/`.
7. Delete item/invoice and verify inbound reversal and soft deletion.

The current API has no invoice-item PUT/PATCH route.

## 8. Reports

With a business header, call:

- `/api/reports/today-sales/`
- `/api/reports/monthly-sales/`
- `/api/reports/top-selling-products/`
- `/api/reports/stock-report/`
- `/api/reports/dashboard-summary/`
- `/api/reports/recent-invoices/`

Verify all results exclude another business. Report responses are direct objects and do not use the same pagination or `data` wrapper as authentication.

## 9. Pharmacy

Create a business with `industry_type=PHARMACY`. Then test:

- `/api/pharmacy/medicine-profiles/` and alias `/api/pharmacy/medicines/`;
- `/api/pharmacy/batches/` with optional `product_id` and `location_id`;
- `/api/pharmacy/prescriptions/`.

Verify a product/location from another business is rejected. Verify a general-retail business receives 403. Batch listing is ordered by expiry; automatic FEFO stock selection is not implemented in the inspected service code.

## 10. Automated tests

Run:

```powershell
python manage.py test
```

The repository includes tests for accounts, tenants, catalog, partners, inventory, purchases, sales, reports, pharmacy, and core isolation/middleware behavior. Do not claim a passing test suite until the command completes in an environment with the configured database dependencies.
