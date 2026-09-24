# Mini ERP API Reference

**Verified on:** 2026-09-22  
**Framework:** Django 6.0.7 / DRF 3.17.1  
**API prefix:** `/api/`  
**Authentication:** HttpOnly Cookies (`access_token`, `refresh_token`) via `CookieJWTAuthentication` (credentials: "include")

## Request Context

Business-scoped routes require `X-Business-Id: <business_uuid>`. The middleware rejects malformed UUIDs with 400. `IsBusinessMember` then requires an active membership. Business creation and `GET /api/tenants/businesses/` do not require the header. Owner mutations require an active `OWNER` membership. Pharmacy routes additionally require `Business.industry_type=PHARMACY`.

For state-changing HTTP requests (`POST`, `PUT`, `PATCH`, `DELETE`), frontend clients send the CSRF token in the `X-CSRFToken` header (or obtain the initial cookie via `GET /api/auth/csrf/`). All API requests requiring authentication must include `credentials: "include"`.

Default pagination is 10 items with `page_size` up to 100 for DRF paginated ViewSets/generic views. Partners, purchases, and sales use `page`, `page_size`, `count`, `total_pages`, `current_page`, `next_page`, `previous_page`, and `results`. Search/order/filter parameters are listed below.

## Root and authentication routes

| Method | Route | Auth/context | Purpose |
|---|---|---|---|
| POST | `/api/auth/register/` | Public | Create staff user; body `name`, `email`, `password` (min 6) |
| POST | `/api/auth/login/` | Public | Authenticates user; sets HttpOnly `access_token` and `refresh_token` cookies; returns user profile |
| POST | `/api/auth/refresh/` | Cookie | Reads `refresh_token` cookie; rotates tokens and sets new HttpOnly cookies |
| POST | `/api/auth/logout/` | Cookie | Reads `refresh_token` cookie, blacklists it, and clears auth cookies; 200 on success |
| GET | `/api/auth/csrf/` | Public | Sets `csrftoken` cookie for client-side CSRF handling |
| GET | `/api/auth/me/` (or `/profile/`) | Cookie | Return `{success, message, data: {user, business}}` for current user + active business |
| PATCH | `/api/auth/me/` (or `/profile/`) | Cookie | Update allowed user fields (`name`, `email`, `phone`); blocks role/status/security fields |
| POST | `/api/auth/change-password/` | Cookie | Change password; verifies current password, hashes new password, and rotates JWT cookies |
| GET | `/api/schema/` | Project route | OpenAPI schema |
| GET | `/api/docs/` | Project route | Swagger UI |
| GET | `/admin/` | Django admin | Admin site |

Login is throttled by the configured `login` scope. Five failed attempts for an email within 15 minutes produce 429. Registration success is `{success: true, message: "User registered", data: ...}`. Login success is `{success: true, message: "Login successful", data: { user: {...} }}`. Authentication errors and serializer errors use the global `{success:false,message,errors}` envelope.

## Tenant routes

All ViewSet routes support standard DRF list/retrieve/create/update/partial-update/destroy methods where shown. Business update/delete are owner-only; member create/update/delete are owner-only; locations require active membership.

| Resource | Routes | Query/body notes |
|---|---|---|
| Businesses | `/api/tenants/businesses/` and `/<uuid:pk>/` | `BusinessSerializer` fields; create automatically adds owner membership and Main Store |
| My businesses | `GET /api/tenants/my-businesses/` | Active memberships; no business header |
| Business Profile | `GET /api/tenants/business-profile/` | Header selects business; returns full company info, address, GSTIN, website, logo URL |
| Business Profile Update | `PATCH /api/tenants/business-profile/` | Header selects business; owner-only; update name, address, GSTIN, website, phone, email |
| Business Logo Upload | `POST /api/tenants/business-profile/logo/` | Header selects business; owner-only; multipart/form-data with `logo` image (PNG, JPEG, WebP <= 2MB) |
| Business Logo Remove | `DELETE /api/tenants/business-profile/logo/` | Header selects business; owner-only; removes business logo file |
| Members | `/api/tenants/members/` and `/<uuid:pk>/` | Header selects business; body includes user and role |
| Locations | `/api/tenants/locations/` and `/<uuid:pk>/` | Header selects business; `type` is STORE/WAREHOUSE |

## Catalog routes

All require JWT + active business membership. All are soft-deletable. Category supports search `name` and ordering `name`, `created_at`. Unit supports search `name`, `short_name` and ordering those plus `created_at`. Product supports search `name`, `sku`, `barcode` and ordering `name`, `selling_price`, `created_at`.

| Resource | Routes | Serializer/validation |
|---|---|---|
| Categories | `/api/catalog/categories/`, `/<uuid:pk>/` | `CategorySerializer`; active name unique per business |
| Units | `/api/catalog/units/`, `/<uuid:pk>/` | `UnitSerializer`; active short name unique per business |
| Products | `/api/catalog/products/`, `/<uuid:pk>/` | `ProductSerializer`; category/unit must belong to business; active SKU/barcode constraints |

## Partners

All require JWT + membership and use business-scoped service/repository queries. List query parameters: `search`, positive `page`, positive `page_size`. Customer and supplier serializers include all model fields; code is generated when omitted; phone input must contain at least seven digits after digit extraction.

| Method | Route | Purpose |
|---|---|---|
| GET/POST | `/api/customers/` | List/create customers |
| GET/PUT/PATCH/DELETE | `/api/customers/<uuid:pk>/` | Customer detail/update/soft delete |
| GET/POST | `/api/suppliers/` | List/create suppliers |
| GET/PUT/PATCH/DELETE | `/api/suppliers/<uuid:pk>/` | Supplier detail/update/soft delete |

Partner detail not found returns 404. Protected deletes return 409.

## Inventory

All require JWT + membership and a business header. Movement/adjustment request bodies are validated for business-owned active location and product.

| Method | Route | Body/query and response |
|---|---|---|
| POST | `/api/inventory/stock-in/` | `location_id`, `product_id`, optional `batch_id`, positive `quantity`, optional `remarks`; returns success/message/quantity/movement_id |
| POST | `/api/inventory/stock-out/` | Same body; rejects insufficient stock |
| GET | `/api/inventory/current-stock/` | Optional `location_id`, `product_id`; paginated StockBalance |
| POST | `/api/inventory/stock-adjustment/` | `location_id`, `product_id`, non-negative `new_stock`, optional `remarks` |
| GET | `/api/inventory/history/` | Optional `location_id`, `product_id`, `type`; paginated StockMovement |
| GET | `/api/inventory/low-stock/` | Paginated balances where quantity <= product reorder level |

## Purchases

All require JWT + membership. List query parameters are `search` (purchase number), `location_id`, positive `page`, and positive `page_size`.

| Method | Route | Purpose |
|---|---|---|
| GET/POST | `/api/purchases/` | List/create purchase header |
| GET/PUT/PATCH/DELETE | `/api/purchases/<uuid:pk>/` | Read/update/soft-delete purchase; delete reverses active item stock |
| GET | `/api/purchases/<uuid:pk>/pdf/` | ReportLab PDF attachment |
| GET/POST | `/api/purchase-items/` | List/create item; list accepts `purchase_id` |
| GET/DELETE | `/api/purchase-items/<uuid:pk>/` | Read/soft-delete item and reverse stock |

There is no registered purchase-item PUT/PATCH route. Purchase creation validates location/supplier ownership. Item creation validates purchase/product/batch ownership, positive quantity, and non-negative unit price; it computes line total and increases stock.

## Sales

All require JWT + membership. List query parameters are `search` (invoice number), `location_id`, positive `page`, and positive `page_size`.

| Method | Route | Purpose |
|---|---|---|
| GET/POST | `/api/invoices/` | List/create invoice header |
| GET/PUT/PATCH/DELETE | `/api/invoices/<uuid:pk>/` | Read/update/soft-delete invoice; delete reverses active item stock |
| GET | `/api/invoices/<uuid:pk>/pdf/` | ReportLab PDF attachment |
| GET/POST | `/api/invoice-items/` | List/create item; list accepts `invoice_id` |
| GET/DELETE | `/api/invoice-items/<uuid:pk>/` | Read/soft-delete item and reverse stock |

There is no registered invoice-item PUT/PATCH route. Item creation validates invoice/product/batch ownership, positive quantity, and non-negative unit price; it computes line total and decreases stock. Customer and prescription are optional.

## Reports

All require JWT + membership and a business header. Responses are direct JSON objects, not a common `data` wrapper.

| Method | Route | Response |
|---|---|---|
| GET | `/api/reports/today-sales/` | `total_sales`, `total_invoices`, serialized invoices dated today |
| GET | `/api/reports/monthly-sales/` | `month`, `year`, totals, invoices in current month |
| GET | `/api/reports/top-selling-products/` | `total_products`, grouped product id/name/total quantity |
| GET | `/api/reports/stock-report/` | `total_products`, product stock/reorder/low-stock data |
| GET | `/api/reports/dashboard-summary/` | `total_sales`, `total_invoices`, `total_products`, `low_stock_products` |
| GET | `/api/reports/recent-invoices/` | `total_invoices`, newest ten invoices |

## Pharmacy

All routes require JWT + active membership + pharmacy business. ViewSets support list/create/retrieve/update/partial-update/destroy and DRF pagination.

| Resource | Routes | Query/search/order |
|---|---|---|
| Medicine profiles | `/api/pharmacy/medicine-profiles/` and `/api/pharmacy/medicine-profiles/<uuid:pk>/`; alias `/api/pharmacy/medicines/` | Search product name, dosage, composition, schedule; order created |
| Batches | `/api/pharmacy/batches/` and `/<uuid:pk>/` | Search batch/product; optional `product_id`, `location_id`; order expiry/quantity/created |
| Prescriptions | `/api/pharmacy/prescriptions/` and `/<uuid:pk>/` | Search doctor/patient/phone; order prescription date/created; nested read-only items |

## Common status and error behavior

- 201: successful create.
- 200: successful read/update or manual action.
- 204: successful soft-delete/logout-specific reset where applicable.
- 400: serializer, invalid UUID, invalid paging, invalid stock, or invalid token input.
- 401: missing/invalid JWT.
- 403: missing membership, non-owner mutation, or non-pharmacy access.
- 404: object absent from the active business-scoped queryset.
- 409: protected customer/supplier delete.
- 429: login lockout/throttle.

Exact response envelopes differ between global DRF errors and explicit view responses; consult the serializer/view source or generated OpenAPI schema for exact field-level representations.
