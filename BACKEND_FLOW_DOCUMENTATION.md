# Mini ERP Backend Flow Documentation

## 1. Backend Architecture

The project is a modular monolith. `config.urls` mounts Django app URL configurations under `/api/`; each app owns its models, serializers, views, and tests. Business logic is split pragmatically:

- views/APIViews/ViewSets receive HTTP requests and choose responses;
- serializers validate shape, field values, and cross-business foreign keys;
- services coordinate transactions, stock effects, totals, PDFs, or report calculations;
- repositories encapsulate common ORM queries and CRUD for partners, purchases, sales, and reports;
- models define persistence, choices, constraints, generated codes, and small computed properties;
- permissions enforce authentication, membership, owner, and pharmacy-business rules;
- PostgreSQL stores the resulting records.

## 2. Complete Request Lifecycle

```mermaid
flowchart TD
    A[Client] --> B[HTTP request]
    B --> C[Django security/CORS/session middleware]
    C --> D[CurrentBusinessResolver]
    D -->|valid UUID or absent| E[Root URL router]
    D -->|invalid UUID| X[400 direct JSON]
    E --> F[DRF JWT authentication]
    F --> G[Permission classes]
    G -->|denied| Y[401 or 403]
    G --> H[View or ViewSet]
    H --> I[Serializer validation]
    I -->|invalid| Z[400 response]
    I --> J[Service/repository/ORM]
    J --> K[(PostgreSQL)]
    K --> L[Serializer or explicit response]
    L --> A
```

`CurrentBusinessResolver` sets `request.business_id` from `X-Business-Id`; it only validates UUID syntax. `IsBusinessMember` checks active membership. Router lists use DRF pagination; partner/purchase/sales list views use Django `Paginator`. The global DRF exception handler wraps handled exceptions but manually returned responses keep their local format.

## 3. Authentication Flow

### Registration

`POST /api/auth/register/` is public. `RegisterSerializer` requires `name`, unique email, and a password of at least six characters. `UserManager.create_user` normalizes email and calls `set_password`; the serializer forces role `staff`. `RegisterView` returns status 201 with `{success, message, data}` and `UserSerializer` data.

### Login

`POST /api/auth/login/` is public. `LoginView` lowercases the submitted email, checks five failed `LoginAttempt` rows within 15 minutes, and returns 429 when locked. Otherwise SimpleJWT validates credentials. Successful and failed attempts are logged with email, optional user, IP, and outcome. Success sets HttpOnly `access_token` and `refresh_token` cookies and returns `{success: true, message: "Login successful", data: { user: {...} }}` with no tokens exposed in the JSON response body.

### Authenticated Request, Refresh, and Logout

- **Access Token**: Sent automatically by the browser as an HttpOnly cookie (`access_token`, path `/`). `CookieJWTAuthentication` extracts and validates the token.
- **Refresh**: `POST /api/auth/refresh/` reads `refresh_token` from the HttpOnly cookie (path `/api/auth/`). It validates and rotates the refresh token using SimpleJWT, blacklists the old token, and sets new HttpOnly cookies for both access and refresh tokens.
- **Logout**: `POST /api/auth/logout/` reads `refresh_token` from the cookie, blacklists it, and clears both `access_token` and `refresh_token` cookies.
- **CSRF Token**: Non-HttpOnly `csrftoken` cookie is provided (`GET /api/auth/csrf/` or initial GET response) and sent in the `X-CSRFToken` header for state-changing requests.

## 4. Authorization Flow

```mermaid
flowchart TD
    A[Request] --> B{JWT valid?}
    B -->|no| C[401]
    B -->|yes| D{Business header needed?}
    D -->|no| E[View permission]
    D -->|yes| F{UUID valid?}
    F -->|no| G[400 middleware response]
    F -->|yes| H{Active BusinessMember?}
    H -->|no| I[403]
    H -->|yes| E
    E --> J{Owner or pharmacy rule?}
    J -->|fail| I
    J -->|pass| K[View executes]
```

`IsBusinessOwner` checks active OWNER membership or object ownership. `IsPharmacyBusiness` checks the selected active business has industry `PHARMACY`. `User.role` values exist but do not drive the inspected operational permission classes.

## 5. Module Flows

### Accounts

Registration creates a hashed-password user. Login validates credentials, logs the attempt, and creates JWTs. Profile GET returns the authenticated user. Logout blacklists a submitted refresh token. No separate registration verification or email workflow was found.

### Tenants

Business list and `my-businesses` return active memberships without requiring a business header. Business create runs atomically: save Business with current owner, create OWNER membership, create default Main Store. Business update/delete require owner; delete is soft. Member list/retrieve needs active membership; member create/update/delete needs owner. Location CRUD needs membership and is business scoped; deletion is soft. Setting a location default clears other active defaults in `Location.save()`.

### Catalog

Category, unit, and product ViewSets require membership and a business header. Create assigns business and creator. Reads filter `is_active=True` and selected business. Search/order query parameters are configured per ViewSet. Update records `updated_by`; delete sets `is_active=False`. Product validates category and unit belong to the selected business.

### Partners

Customer/supplier list requests accept `search`, `page`, and `page_size`. Services call repositories that filter active rows by business and search name/code/email/phone. Create delegates to model `save()`, which generates a sequential code. Update changes validated fields and `updated_by`; delete soft-deletes. Protected related records can produce 409.

### Inventory

Manual stock-in/out and adjustment endpoints validate location/product business ownership. `record_stock_movement` runs atomically, validates optional batch, locks/creates the `StockBalance`, computes before/after quantity, updates batch quantity if present, and appends `StockMovement`. Current stock supports `location_id` and `product_id`; history additionally supports `type`; low stock compares balance quantity to `product.reorder_level`.

### Purchases

```mermaid
flowchart LR
    S[Supplier] --> P[Purchase header]
    L[Location] --> P
    P --> I[PurchaseItem]
    I --> M[record_stock_movement PURCHASE_IN]
    M --> B[StockBalance increases]
    M --> H[StockMovement ledger]
    I --> T[Purchase totals]
```

Creating a purchase only creates the header. Creating an item calculates `(quantity * unit_price) - discount_amount + tax_amount`, writes the item, adds stock, and recalculates header subtotal/discount/tax/total inside a transaction. Deleting an item or purchase records an adjustment-out reversal, soft-deletes items, and recalculates where applicable. Purchase update changes header fields only; current item routes have no PUT/PATCH.

### Sales

```mermaid
flowchart LR
    C[Optional Customer] --> N[Invoice header]
    L[Location] --> N
    N --> I[InvoiceItem]
    I --> M[record_stock_movement SALE_OUT]
    M --> B[StockBalance decreases]
    M --> H[StockMovement ledger]
    I --> T[Invoice totals]
```

Creating an invoice only creates the header. Creating an item calculates the line total, deducts stock, writes the item, and recalculates totals atomically. Insufficient stock raises validation and rolls back. Deleting an item or invoice records an adjustment-in reversal and soft-deletes records. PDF output labels a missing customer as Walk-in Customer.

### Reports

Reports use services and repositories, not models. Today/month reports query active invoices by `invoice_date`; top-selling groups active invoice items; stock report sums active stock balances by product; dashboard aggregates sales, invoice count, product count, and low-stock product count; recent invoices returns ten active invoices ordered by creation.

### Pharmacy

Pharmacy ViewSets require the selected business to be a pharmacy. Medicine profiles validate product ownership. Batches validate product/location ownership and support `product_id` and `location_id` filters, ordered by expiry. Prescriptions are business scoped and include read-only nested items. Product-batch quantities are changed by inventory service operations when a batch is supplied.

## 6. CRUD Flow

### Create

```text
Request -> URL -> middleware -> JWT -> permission -> serializer
  -> service/repository or perform_create -> model save -> database
  -> serializer/explicit response
```

Create operations assign business from the request rather than trusting a writable client business field. Audit creator is assigned for tenant and transaction records. Related objects are validated against the selected business.

### Read

```text
Request -> authentication/permission -> business-scoped queryset
  -> search/filter/query parameters -> paginator if configured
  -> serializer -> response
```

Inactive rows are normally hidden. A cross-business object is therefore generally not found, producing 404 rather than leaking data.

### Update

The object is found from an active business-scoped queryset. Serializers validate incoming fields; ViewSets/repositories assign `updated_by`. Header updates do not recalculate purchase/sales totals or adjust stock. Item update repositories exist, but item update URL methods are not registered for purchases or sales.

### Delete

Catalog, tenants, partners, purchases, sales, and pharmacy records use soft deletion by setting `is_active=False`. Purchase and invoice delete flows also reverse stock for active items in an atomic transaction. Foreign-key protection can block partner/product/location deletion at the database level.

## 7. Stock Management Flow

Stock is stored in `StockBalance.quantity` for each business/location/product. `reserved_quantity` is stored and `available_quantity` is computed as `max(0, quantity-reserved_quantity)`, but reservation workflows were not found. Each movement creates an append-only `StockMovement` with movement type, quantity, before/after quantities, source metadata, optional batch, and reason.

Inbound types containing `_IN` increase balance; outbound types containing `_OUT` decrease it. The service rejects quantity <= 0 and outbound quantity above balance. Manual adjustment calculates the difference between requested count and current balance, then records adjustment in/out. Low stock uses `quantity <= product.reorder_level`.

Purchase item creation increases stock. Sale item creation decreases stock. Purchase deletion/item deletion decrease stock to reverse receipt. Invoice deletion/item deletion increase stock to reverse sale. All these service operations are transactional. There is no separate stock-transfer API implementation in the inspected URL files.

## 8. Error Handling Flow

```mermaid
flowchart TD
    A[Failure] --> B{Middleware failure?}
    B -->|invalid business UUID| C[400 success false/message/errors]
    B -->|no| D{DRF authentication/permission?}
    D -->|authentication| E[401 global handler]
    D -->|permission| F[403 global handler]
    D -->|no| G{Serializer/service failure?}
    G -->|serializer| H[400 validation response]
    G -->|service| I[400 explicit error/message]
    G -->|missing object| J[404 explicit message]
    G -->|protected delete| K[409 explicit error]
```

The custom exception handler maps 400, 401, 403, 404, 405, and 429 to messages and returns `{success: false, message, errors}` when DRF produced a response. Views often return direct `{message}`, `{error}`, or `{success, message}` objects, so clients must handle both global and local formats. Unexpected non-DRF exceptions are not converted by this handler when DRF returns no response.

## 9. Important Services and Repositories

- `inventory.services.record_stock_movement`: atomic stock/batch validation, balance update, and ledger insert.
- `partners.CustomerService`/`SupplierService`: thin orchestration over matching repositories.
- `partners.CustomerRepository`/`SupplierRepository`: business-scoped query, create, update, and soft delete.
- `purchases.PurchaseService`: purchase CRUD delegation, stock reversal, totals, and ReportLab PDF.
- `purchases.PurchaseItemService`: item create/delete, line totals, stock in/reversal, header totals.
- `purchases` repositories: business-scoped header/item query and CRUD helpers.
- `sales.InvoiceService`: invoice CRUD delegation, stock reversal, totals, and PDF.
- `sales.InvoiceItemService`: item create/delete, line totals, stock out/reversal, invoice totals.
- `sales` repositories: business-scoped invoice/item query and CRUD helpers.
- `reports.ReportRepository`: ORM aggregation/query operations.
- `reports.ReportService`: report totals and response dictionaries.

## 10. End-to-End Scenario

A user registers and logs in, creates a business, and receives an owner membership plus Main Store. With the JWT and business UUID, the user creates a category, unit, product, and supplier. A purchase header is created, then a purchase item: `StockBalance` is increased and a `PURCHASE_IN` movement is recorded. The user creates a customer and invoice, then an invoice item: stock is checked and decreased with a `SALE_OUT` movement. Invoice and dashboard report endpoints aggregate the active business data. Deleting the invoice reverses the stock through `ADJUSTMENT_IN` and soft-deletes the invoice and its items.

The pharmacy-specific flow is conditional: the selected business must have `industry_type=PHARMACY` before medicine profiles, batches, or prescriptions can be accessed.

## 11. Verified Gaps

- No purchase-item or invoice-item PUT/PATCH route is registered.
- No explicit reservation, transfer, or FEFO selection service was found; batch lists are ordered by expiry, but automatic FEFO selection is not implemented in the inspected services.
- The response envelope is inconsistent across manually implemented endpoints.
- Test execution requires the repository environment because the active global interpreter did not have `decouple` installed.
