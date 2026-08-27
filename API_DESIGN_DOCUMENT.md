# API Design Document

## 1. Document Information
- **Project Name**: Muniim Backend (Mini ERP Backend)
- **Document Purpose**: Technical API specification detailing backend endpoints, data models, serialization, permissions, validations, database interactions, exception handling, and core business rules.
- **Version**: 1.0.0
- **Date**: August 23, 2026
- **Technology Stack**: 
  - Django 6.0.7
  - Django REST Framework (DRF) 3.17.1
  - Django REST Framework SimpleJWT 5.5.1 (JWT Authentication)
  - PostgreSQL (via `psycopg2-binary` 2.9.12) / SQLite (development fallback)
  - ReportLab 5.0.0 (PDF document generation)
  - WhiteNoise 6.12.0 (static files serving)
  - Python-Decouple 3.8 (environment configurations)
- **API Documentation Standard**: OpenAPI 3.0 via `drf-spectacular` 0.30.0

---

## 2. API Overview
- **Purpose**: The Muniim API provides a comprehensive backend to support a Mini ERP application. It handles user authentication, product catalogs, multi-tenant reports, inventory movements, customer/supplier partner records, and transactional workflows for sales invoices and purchases.
- **Main Responsibilities**:
  - Secure authentication, session management, and brute-force account lockout.
  - CRUD operations on inventory catalog elements (Category, Unit, Product) with tenant isolation.
  - Multi-tenant dashboard reporting for sales metrics and low-stock alerts.
  - Transactional inventory flows with database locks (preventing race conditions and negative inventory counts).
  - Production of downloadable PDF copies of purchases and sales invoices.
- **API Consumers**: Primarily single-page client applications (such as a React/Next.js frontend) and technical/QA engineers interacting with OpenAPI documentation.
- **Overall Architecture**: The backend is built on Django and DRF, applying a decoupled **Service-Repository** pattern for core business transactions. Views coordinate HTTP requests/responses, delegating heavy validation and data logic to transactional services, which utilize repositories for database queries.

---

## 3. API Architecture

```mermaid
graph TD
    Client[Client Browser / App] -->|HTTP / HTTPS Request| CORS[CORS Middleware]
    CORS -->|Allow Origin Check| URL[URL Routing config/urls.py]
    URL -->|Resolve Router Path| Auth[JWT Authentication simplejwt]
    Auth -->|Parse Bearer Token| Perm[Permission Check IsAuthenticated]
    Perm -->|Allow Access| View[View / ViewSet]
    View -->|Restricted Queries / Invocation| Service[Service Layer services.py]
    Service -->|Transaction boundaries & Row locks| Repo[Repository Layer repositories.py]
    Repo -->|ORM Commands| DB[(Database postgresql/sqlite)]
    DB -->|Retrieved Objects| Serializer[DRF Serializer]
    Serializer -->|Format Fields & Validation| Resp[HTTP Response]
    View -.->|Raises Exceptions| Excep[Custom Exception Handler core.exceptions]
    Excep -.->|Structured Error Response| Resp
```

### Request Flow Description
1. **Client**: Issues an HTTP/HTTPS request targeting a specific resource path.
2. **CORS Middleware**: [`corsheaders.middleware.CorsMiddleware`](file:///c:/Users/PC/mini_erp/config/settings.py) validates the request origin against `CORS_ALLOWED_ORIGINS`.
3. **URL Routing**: Resolves the path to the corresponding view inside [`config/urls.py`](file:///c:/Users/PC/mini_erp/config/urls.py).
4. **Authentication**: [`JWTAuthentication`](file:///c:/Users/PC/mini_erp/config/settings.py) parses the HTTP `Authorization` header containing the JWT token.
5. **Permission Check**: Standard DRF permission classes evaluate permissions (typically globally requiring `IsAuthenticated`).
6. **View/ViewSet**: Captures requests. For standard CRUD, catalog viewsets enforce row deactivation (soft delete) and scope queries to `created_by=request.user`. Custom views call service functions.
7. **Service/Business Logic**: Executes business rules (e.g. adjusting stock levels, validating item availability) within atomic database transactions and acquires row locks (`select_for_update`).
8. **Repository Layer**: Coordinates standard database CRUD operations using Django ORM.
9. **Model/Database**: Persists changes to the PostgreSQL/SQLite database.
10. **Serializer**: Formats model output or validates incoming JSON payload structure.
11. **Custom Exception Handler**: In case of exceptions, [`custom_exception_handler`](file:///c:/Users/PC/mini_erp/core/exceptions.py) formats the errors into a standardized response before sending it to the client.

---

## 4. API Architectural Style
The Muniim API follows **REST (Representational State Transfer)** architectural principles:
- **Resource-Oriented URLs**: Nouns represent entities (e.g., `/api/catalog/products/`, `/api/customers/`).
- **HTTP Methods**: Standard operations map directly to HTTP verbs:
  - `GET`: Read lists or individual entities.
  - `POST`: Create entities or execute specific processing workflows.
  - `PUT`: Replace an entire resource structure.
  - `PATCH`: Perform a partial update of a resource.
  - `DELETE`: Deactivate (soft delete) a resource.
- **Stateless Communication**: The server maintains no client session. Every request must present a valid `Authorization: Bearer <token>` header.
- **JSON Request/Response**: Payload data and server responses are serialized as JSON.
- **HTTP Status Codes**: Returns standardized codes to describe execution status (e.g. 200, 201, 204, 400, 401, 409, 429).

---

## 5. API URL Structure
- **Base URL**: Defaults to `http://localhost:8000` (development) or `https://muniim-backend-1.onrender.com` (production).
- **API Prefix**: `/api/` (except Django administration panel at `/admin/`).
- **Versioning**: Not currently implemented in the path or header. The spectacular schema is tagged as version `1.0.0`.
- **Resource Naming**: Pluralized lower-case nouns (e.g. `categories`, `products`, `customers`, `invoices`). Kebab-case is utilized for custom actions (e.g., `stock-adjustment`).
- **Path Parameters**: `/api/customers/<int:pk>/` represents customer ID.
- **Query Parameters**:
  - `search` (for pattern matching names, SKU, emails, or codes)
  - `page` (target page index)
  - `page_size` (items count per page)
  - `product_id` (filter stock transactions)
  - `type` (filter transactions by transaction direction: `IN` or `OUT`)
  - `invoice_id` / `purchase_id` (filter invoice/purchase line items)

---

## 6. HTTP Methods
The Muniim API uses standard HTTP verbs for specific operations:

### GET
- **Purpose**: Fetch list or retrieve detailed view of resources.
- **Typical Use**: `GET /api/catalog/products/` retrieves products; `GET /api/customers/5/` retrieves a customer.
- **Expected Response**: `200 OK` with JSON array (paginated list) or JSON object (resource detail).

### POST
- **Purpose**: Create resources or trigger transactional actions.
- **Typical Use**: `POST /api/auth/login/` logs in; `POST /api/inventory/stock-in/` adds stock.
- **Expected Response**: `201 Created` with created object details, or `200 OK` / `205 Reset Content` (for actions).

### PUT
- **Purpose**: Perform a complete update of a resource instance.
- **Typical Use**: `PUT /api/customers/5/` replaces all customer fields.
- **Expected Response**: `200 OK` containing the updated resource representation.

### PATCH
- **Purpose**: Modify select fields of a resource without submitting the entire model.
- **Typical Use**: `PATCH /api/catalog/products/2/` updates only selling price.
- **Expected Response**: `200 OK` containing the updated resource representation.

### DELETE
- **Purpose**: Deactivate (soft delete) a resource from active views.
- **Typical Use**: `DELETE /api/catalog/categories/1/` soft-deletes a category.
- **Expected Response**: `204 No Content` (invoices, purchase items) or `200 OK` (customers, suppliers, categories).

---

## 7. Authentication Design
Authentication uses JSON Web Tokens (JWT) through simplejwt:
- **Login**: `POST /api/auth/login/`
  - Body: `{"email": "user@example.com", "password": "password123"}`
  - Response:
    ```json
    {
      "access": "<access_token_string>",
      "refresh": "<refresh_token_string>",
      "user": {
        "id": 1,
        "name": "Staff User",
        "email": "user@example.com",
        "role": "staff",
        "is_active": true,
        "created_at": "2026-08-23T12:00:00Z"
      }
    }
    ```
- **Token Refresh**: `POST /api/auth/refresh/`
  - Body: `{"refresh": "<refresh_token_string>"}`
  - Response:
    ```json
    {
      "access": "<new_access_token_string>",
      "refresh": "<new_refresh_token_string>"
    }
    ```
- **Logout**: `POST /api/auth/logout/` (Requires access token in header)
  - Body: `{"refresh": "<refresh_token_string>"}`
  - Response:
    ```json
    {
      "success": true,
      "message": "Logout successful."
    }
    ```
- **Authorization Header**:
  ```http
  Authorization: Bearer <access_token>
  ```
- **Expiration Configuration**:
  - `ACCESS_TOKEN_LIFETIME`: 1 Hour.
  - `REFRESH_TOKEN_LIFETIME`: 7 Days.
  - `ROTATE_REFRESH_TOKENS`: Enabled (`True`).
  - `BLACKLIST_AFTER_ROTATION`: Enabled (`True`).

---

## 8. Authorization and Permissions
Muniim utilizes DRF permission classes alongside application-level query scoping:
- **`AllowAny`**: Applied on registration and login endpoints to support public signup.
- **`IsAuthenticated`**: Applied globally to lock down all other endpoints.
- **User-Level Scoping**: Catalog views ([`catalog/views.py`](file:///c:/Users/PC/mini_erp/catalog/views.py)) restrict retrievals by filtering `created_by=self.request.user`, separating datasets between users.
- **Global Scope (No User Isolation)**: Customer, Supplier, Purchase, and Invoice views query globally across all active records, rather than filtering on `created_by`.

### Endpoint Permissions Table

| Endpoint/Resource | HTTP Methods | Authentication Required | DRF Permission Class | Target Resource Scope / Isolation |
|---|---|---|---|---|
| `/api/auth/register/` | POST | No | `AllowAny` | Public signup |
| `/api/auth/login/` | POST | No | `AllowAny` | Public login (with throttling) |
| `/api/auth/logout/` | POST | Yes | `IsAuthenticated` | Blacklists refresh token |
| `/api/auth/refresh/` | POST | No | SimpleJWT Default | Rotates refresh token |
| `/api/auth/me/` | GET | Yes | `IsAuthenticated` | Returns authenticated user details |
| `/api/catalog/categories/` | GET, POST | Yes | `IsAuthenticated` | Restricted to `created_by=request.user` & `is_active=True` |
| `/api/catalog/categories/<id>/` | GET, PUT, PATCH, DELETE | Yes | `IsAuthenticated` | Restricted to `created_by=request.user` & `is_active=True` |
| `/api/catalog/units/` | GET, POST | Yes | `IsAuthenticated` | Restricted to `created_by=request.user` & `is_active=True` |
| `/api/catalog/units/<id>/` | GET, PUT, PATCH, DELETE | Yes | `IsAuthenticated` | Restricted to `created_by=request.user` & `is_active=True` |
| `/api/catalog/products/` | GET, POST | Yes | `IsAuthenticated` | Restricted to `created_by=request.user` & `is_active=True` |
| `/api/catalog/products/<id>/` | GET, PUT, PATCH, DELETE | Yes | `IsAuthenticated` | Restricted to `created_by=request.user` & `is_active=True` |
| `/api/customers/` | GET, POST | Yes | `IsAuthenticated` | Active customer records globally |
| `/api/customers/<id>/` | GET, PUT, DELETE | Yes | `IsAuthenticated` | Active customer details |
| `/api/suppliers/` | GET, POST | Yes | `IsAuthenticated` | Active supplier records globally |
| `/api/suppliers/<id>/` | GET, PUT, DELETE | Yes | `IsAuthenticated` | Active supplier details |
| `/api/inventory/stock-in/` | POST | Yes | `IsAuthenticated` | Increases product stock |
| `/api/inventory/stock-out/` | POST | Yes | `IsAuthenticated` | Decreases product stock |
| `/api/inventory/current-stock/` | GET | Yes | `IsAuthenticated` | Returns stock status of all active products |
| `/api/inventory/stock-adjustment/` | POST | Yes | `IsAuthenticated` | Manually corrects product stock level |
| `/api/inventory/history/` | GET | Yes | `IsAuthenticated` | Stock transactions history list |
| `/api/inventory/low-stock/` | GET | Yes | `IsAuthenticated` | Products at or below reorder level |
| `/api/purchases/` | GET, POST | Yes | `IsAuthenticated` | Active purchases globally |
| `/api/purchases/<id>/` | GET, PUT, DELETE | Yes | `IsAuthenticated` | Purchase details |
| `/api/purchases/<id>/pdf/` | GET | Yes | `IsAuthenticated` | Downloads generated PDF for purchase invoice |
| `/api/purchase-items/` | GET, POST | Yes | `IsAuthenticated` | Active purchase line items globally |
| `/api/purchase-items/<id>/` | GET, PUT, DELETE | Yes | `IsAuthenticated` | Purchase line item details |
| `/api/invoices/` | GET, POST | Yes | `IsAuthenticated` | Active invoices globally |
| `/api/invoices/<id>/` | GET, PUT, DELETE | Yes | `IsAuthenticated` | Invoice details |
| `/api/invoices/<id>/pdf/` | GET | Yes | `IsAuthenticated` | Downloads generated PDF for sales invoice |
| `/api/invoice-items/` | GET, POST | Yes | `IsAuthenticated` | Active invoice line items globally |
| `/api/invoice-items/<id>/` | GET, PUT, DELETE | Yes | `IsAuthenticated` | Invoice line item details |
| `/api/reports/today-sales/` | GET | Yes | `IsAuthenticated` | Restricts calculations to `created_by=request.user` |
| `/api/reports/monthly-sales/` | GET | Yes | `IsAuthenticated` | Restricts calculations to `created_by=request.user` |
| `/api/reports/top-selling-products/` | GET | Yes | `IsAuthenticated` | Restricts calculations to `invoice__created_by=request.user` |
| `/api/reports/stock-report/` | GET | Yes | `IsAuthenticated` | Restricts calculations to `created_by=request.user` |
| `/api/reports/dashboard-summary/` | GET | Yes | `IsAuthenticated` | Restricts calculations to `created_by=request.user` |
| `/api/reports/recent-invoices/` | GET | Yes | `IsAuthenticated` | Restricts calculations to `created_by=request.user` |

---

## 9. Request Design
Requests sent to the backend API must be structured using standard HTTP conventions:
- **Headers**:
  - `Content-Type: application/json`
  - `Authorization: Bearer <token>`
- **Request Body (JSON)**: Payloads are validated against target serializers. Read-only fields (e.g. `total_amount`, `is_active`, `created_by`, `updated_by`) are ignored during model mutations.
- **Path Parameters**: Integers mapping resource records (e.g., `/api/customers/<id>/`).
- **Query Parameters**:
  - `search` (filters by matching text/digits).
  - `page` / `page_size` (configures offset/limit pagination parameters).
  - `product_id` / `type` (filters inventory history queries).

---

## 10. Response Design
Responses use a standardized JSON wrapper for status changes and custom endpoints, while standard CRUD viewsets return model arrays or structures:

### Standard Paginated Viewset Response (e.g., Categories, Products)
```json
{
  "count": 12,
  "next": "http://127.0.0.1:8000/api/catalog/products/?page=2",
  "previous": null,
  "results": [
    {
      "id": 1,
      "category_name": "Electronics",
      "unit_symbol": "pcs",
      "is_low_stock": false,
      "name": "Smartphone",
      "sku": "SMART-001",
      "purchase_price": "500.00",
      "selling_price": "750.00",
      "current_stock": 25,
      "reorder_level": 5,
      "barcode": "1234567890",
      "description": "Premium mobile smartphone",
      "is_active": true,
      "created_at": "2026-08-23T12:00:00Z",
      "updated_at": "2026-08-23T12:00:00Z",
      "category": 1,
      "unit": 1,
      "created_by": 1,
      "updated_by": null
    }
  ]
}
```

### Manual Paged Response (e.g., Invoices, Purchases, Partners)
```json
{
  "count": 45,
  "total_pages": 5,
  "current_page": 1,
  "next_page": 2,
  "previous_page": null,
  "results": [
    {
      "id": 10,
      "invoice_number": "INV-2026-001",
      "invoice_date": "2026-08-23",
      "total_amount": "1500.00",
      "remarks": "Express Delivery",
      "customer": 2,
      "created_by": 1,
      "updated_by": null,
      "created_at": "2026-08-23T12:00:00Z",
      "updated_at": "2026-08-23T12:00:00Z",
      "is_active": true
    }
  ]
}
```

### Custom Success Wrapper (e.g., Registration)
```json
{
  "success": true,
  "message": "User registered",
  "data": {
    "id": 5,
    "name": "Jane Doe",
    "email": "jane@example.com",
    "role": "staff",
    "is_active": true,
    "created_at": "2026-08-23T12:00:00Z"
  }
}
```

### Structured Error Response
```json
{
  "success": false,
  "message": "Invalid request data.",
  "errors": {
    "email": [
      "User with this email already exists."
    ]
  }
}
```

---

## 11. HTTP Status Code Strategy
The API uses status codes to communicate request results:

| Status Code | Meaning | When Used |
|---|---|---|
| `200 OK` | Succeeded | GET operations, successful resource updates (PUT/PATCH), or custom actions (like partner deletion). |
| `201 Created` | Created successfully | Successful creations (POST) of products, categories, partners, invoices, purchases, and user signups. |
| `204 No Content` | Processed, no body | Successful deletion of a purchase, invoice, or specific line items. |
| `205 Reset Content` | Processed, clear client state | Successful logout (revokes and blacklists refresh token). |
| `400 Bad Request` | Validation or logic error | Payload format errors, validation failures (phone lengths), or negative quantity inputs. |
| `401 Unauthorized` | Invalid/Missing Credentials | Authorization header is missing, malformed, or the token is expired/invalid. |
| `403 Forbidden` | Access Denied | Authenticated user lacks permission to perform the target action. |
| `404 Not Found` | Resource not found | Target record does not exist or has been soft-deleted (`is_active=False`). |
| `409 Conflict` | Conflict with state | Attempting to delete a partner that is linked to active transactions (`ProtectedError`). |
| `429 Too Many Requests` | Rate limit / Lockout | Brute-force lockout triggered (5 login failures within 15 minutes) or DRF throttles triggered. |
| `500 Server Error` | Backend failure | An unexpected exception occurred within the database, ORM, or service layer. |

---

## 12. Validation Strategy
- **Serializer Validation**:
  - Field-level:
    - `validate_name` ([`CategorySerializer`](file:///c:/Users/PC/mini_erp/catalog/serializers.py)): Enforces category name uniqueness among active (`is_active=True`) categories.
    - `validate_phone` ([`CustomerSerializer`](file:///c:/Users/PC/mini_erp/partners/serializers.py) / [`SupplierSerializer`](file:///c:/Users/PC/mini_erp/partners/serializers.py)): Enforces digit-only strings of exactly 10 characters.
    - `validate_gst_number` ([`CustomerSerializer`](file:///c:/Users/PC/mini_erp/partners/serializers.py) / [`SupplierSerializer`](file:///c:/Users/PC/mini_erp/partners/serializers.py)): Enforces strings of exactly 15 characters.
    - `validate_quantity` / `validate_unit_price`: Must be greater than zero.
  - Object-level:
    - Custom checks inside serializers (such as verifying invoice subtotals are non-negative).
- **Database constraints**:
  - `unique=True` on user email, product SKU, barcode, partner phone, and partner GST numbers.
  - `UniqueConstraint` on categories: `unique_active_category_name` targets category name where `is_active=True`.
  - `on_delete=models.PROTECT` blocks deletion of parent records (e.g. Products, Suppliers, Customers) if children reference them.
  - `on_delete=models.CASCADE` deletes invoice and purchase items when their parent invoice/purchase is hard-deleted.

---

## 13. Error Handling
The custom exception handler in [`core/exceptions.py`](file:///c:/Users/PC/mini_erp/core/exceptions.py) formats REST framework exceptions. It wraps errors into a structured response containing:
- `"success": False`
- `"message": "<custom status-specific alert>"`
- `"errors": <underlying DRF validation error fields or array details>`

### Authentication Error Example (401)
```json
{
  "success": false,
  "message": "Authentication credentials are invalid or missing.",
  "errors": {
    "detail": "Given token not valid for any token type",
    "code": "token_not_valid"
  }
}
```

### Lockout/Rate Limit Error Example (429)
```json
{
  "success": false,
  "message": "Too many requests. Please try again later.",
  "errors": {
    "detail": "Request was throttled. Expected available in 55 seconds."
  }
}
```

---

## 14. Pagination
Muniim uses two pagination structures depending on the app:

### 1. DRF standard pagination ([`StandardResultsPagination`](file:///c:/Users/PC/mini_erp/core/pagination.py))
- **Pagination Class**: Inherits from DRF `PageNumberPagination`.
- **Default Page Size**: 10.
- **Max Page Size**: 100.
- **Query Parameter to Override**: `page_size` (e.g., `?page_size=50`).
- **Scope**: Applied on Catalog models (Category, Unit, Product).

### 2. Manual pagination via Django `Paginator`
- **Scope**: Applied in Customer, Supplier, Purchase, Invoice, and Purchase/Invoice Item views.
- **Query Parameters**: `page` (default 1) and `page_size` (default 10).
- **Validation**: If `page` or `page_size` are not positive integers, a 400 Bad Request is returned.
- **Response Structure**:
  ```json
  {
    "count": 45,
    "total_pages": 5,
    "current_page": 1,
    "next_page": 2,
    "previous_page": null,
    "results": [...]
  }
  ```

---

## 15. Filtering, Searching and Sorting
- **DRF Search/Ordering Filter**:
  - Enforced in Product viewsets: supports search on `name`, `sku`, and `barcode`, with ordering choices on `name`, `selling_price`, `current_stock`, and `created_at`.
- **Custom Repository Searching**:
  - **Customer Search**: Performs case-insensitive matching (`__icontains`) on `name`, `customer_code`, `email`, and `phone` joined by logical `OR`.
  - **Supplier Search**: Matches `name`, `supplier_code`, `email`, and `phone`.
  - **Invoice Search**: Case-insensitive search on `invoice_number`.
  - **Purchase Search**: Case-insensitive search on `purchase_number`.
- **Inventory Stock History Filters**:
  - Filter list by `product_id` (e.g., `/api/inventory/history/?product_id=5`).
  - Filter list by direction: `type=IN` or `type=OUT` (e.g., `/api/inventory/history/?type=OUT`).

---

## 16. API Versioning
"API versioning is not currently implemented."

There is no version prefix in the endpoint routes (e.g. `/api/v1/`), making routing resolve directly under `/api/`.

---

## 17. Security Design
- **JWT Session Security**: Access tokens expire in 1 hour; refresh tokens expire in 7 days and use rotation to prevent reuse.
- **Brute-Force Lockout**: Implemented in LoginView ([`accounts/views.py`](file:///c:/Users/PC/mini_erp/accounts/views.py)). Accounts are locked out for 15 minutes after 5 consecutive failed `LoginAttempt` logs.
- **CORS Protection**: The server restricts API requests using `CORS_ALLOWED_ORIGINS` to allow only authorized frontend applications.
- **CSRF Protection**: Default Django `CsrfViewMiddleware` is enabled to protect session-based logins.
- **Database Row Lockings**: Prevents race conditions during stock mutations by locking product rows with `select_for_update()`.
- **Environment Separation**: Sensitive data (database passwords, Django `SECRET_KEY`) is decoupled from code via the `.env` configuration file.

---

## 18. Database Interaction
- **Primary Database**: PostgreSQL (production), SQLite (development).
- **Audit Logging Model (`AuditModel`)**: Abstract base model providing:
  - `is_active` (soft delete indicator)
  - `created_by` (ForeignKey to authenticated User)
  - `updated_by` (ForeignKey to authenticated User)
  - `created_at` / `updated_at` timestamps
- **Foreign Key Deletion Constraints**:
  - `on_delete=models.PROTECT` is used for critical relations (e.g., product categories, suppliers, customers) to prevent deletion when transactions depend on them.
  - `on_delete=models.CASCADE` cascade-deletes line items when an invoice or purchase order is deleted.
- **Atomic Transaction Boundaries**: Core business transactions (sales/purchases) wrap stock modifications, item adjustments, and totals updates in `@transaction.atomic` blocks.

---

## 19. Business Logic Layer
The application architecture divides responsibilities across three key layers:
1. **Views/ViewSets Layer**: Standard DRF view controllers handle authentication, route verification, and serialize incoming/outgoing objects.
2. **Service Layer (`services.py`)**: Centralizes business rules. Contains operations like stock depletions, ReportLab PDF rendering, grand total updates, and transaction rollbacks.
3. **Repository Layer (`repositories.py`)**: Encapsulates ORM logic to query active database tables.

---

## 20. API Documentation Standard
- **OpenAPI Schema**: Auto-generated by `drf-spectacular` into OpenAPI v3 schema format.
- **Exposed Endpoints**:
  - Schema definition file (raw yaml/json): `GET /api/schema/`
  - Interactive web interface (Swagger UI): `GET /api/docs/`

---

## 21. API Design Conventions
- **Routing**: Plural nouns for endpoints, using kebab-case for specific actions (e.g. `/api/inventory/stock-adjustment/`).
- **HTTP Verbs**: Maps standard HTTP verbs to DRF ViewSet/APIView actions (GET=read, POST=create/action, PUT=replace, DELETE=deactivate).
- **Data Isolation**: Scope catalog products and reports to `created_by=request.user`.
- **Soft Deletion**: Sets `is_active=False` rather than calling SQL `DELETE`.
- **Error Formatting**: Standardized JSON wraps for error messages and field validation details.

---

## 22. Design Decisions

### Decoupled Service-Repository Pattern
- **Reason**: Separation of concerns. Keeps views thin and makes business logic easily testable and reusable.
- **Implementation**: Views call services, which execute business logic inside transactions and save models using repositories.
- **Impact**: Clean code structure with clear transactional boundaries.

### Row-level Product Database Locks
- **Reason**: Concurrent sales or purchases could read stale stock values, leading to incorrect inventory counts or negative stock.
- **Implementation**: Uses `Product.objects.select_for_update().get(id=product_id)` in stock modification operations.
- **Impact**: Stock updates are serialized, ensuring database integrity.

### Mixed Pagination Formats
- **Reason**: Not explicitly documented, but probably chosen to simplify frontend integration by returning explicit `total_pages` and `current_page` keys for business transactions, while using standard DRF formats for catalogs.
- **Implementation**: Standard DRF pagination for catalogs; manual Django `Paginator` wrapper in custom views.
- **Impact**: Frontend clients must parse two different pagination structures depending on the endpoint.

### Soft-Deletion via abstract AuditModel
- **Reason**: Prevents loss of historical transactional records while removing entities from active dropdowns and list views.
- **Implementation**: Views and repositories intercept deactivations and set `is_active = False` on models inheriting from `AuditModel`.
- **Impact**: Retains audit trails for reports while keeping active catalog lists clean.

---

## 23. API Flow Examples

### 1. User Registration
`POST /api/auth/register/`

**Request Payload**:
```json
{
  "name": "Test Staff",
  "email": "staff@example.com",
  "password": "securepassword123"
}
```

**Response (201 Created)**:
```json
{
  "success": true,
  "message": "User registered",
  "data": {
    "id": 2,
    "name": "Test Staff",
    "email": "staff@example.com",
    "role": "staff",
    "is_active": true,
    "created_at": "2026-08-23T12:00:00Z"
  }
}
```

---

### 2. User Login
`POST /api/auth/login/`

**Request Payload**:
```json
{
  "email": "staff@example.com",
  "password": "securepassword123"
}
```

**Response (200 OK)**:
```json
{
  "access": "<access_token_string>",
  "refresh": "<refresh_token_string>",
  "user": {
    "id": 2,
    "name": "Test Staff",
    "email": "staff@example.com",
    "role": "staff",
    "is_active": true,
    "created_at": "2026-08-23T12:00:00Z"
  }
}
```

---

### 3. Create Product
`POST /api/catalog/products/`
`Authorization: Bearer <access_token>`

**Request Payload**:
```json
{
  "name": "Wireless Mouse",
  "sku": "MSE-WRLS-01",
  "category": 1,
  "unit": 1,
  "purchase_price": "15.00",
  "selling_price": "25.00",
  "reorder_level": 10,
  "barcode": "9876543210",
  "description": "Ergonomic 2.4GHz wireless mouse"
}
```

**Response (201 Created)**:
```json
{
  "id": 3,
  "category_name": "Electronics",
  "unit_symbol": "pcs",
  "is_low_stock": true,
  "name": "Wireless Mouse",
  "sku": "MSE-WRLS-01",
  "purchase_price": "15.00",
  "selling_price": "25.00",
  "current_stock": 0,
  "reorder_level": 10,
  "barcode": "9876543210",
  "description": "Ergonomic 2.4GHz wireless mouse",
  "is_active": true,
  "created_at": "2026-08-23T12:05:00Z",
  "updated_at": "2026-08-23T12:05:00Z",
  "category": 1,
  "unit": 1,
  "created_by": 2,
  "updated_by": null
}
```

---

### 4. Adjust Inventory Stock
`POST /api/inventory/stock-adjustment/`
`Authorization: Bearer <access_token>`

**Request Payload**:
```json
{
  "product_id": 3,
  "new_stock": 50,
  "remarks": "Initial physical warehouse count"
}
```

**Response (200 OK)**:
```json
{
  "success": true,
  "message": "Stock adjusted",
  "closing_stock": 50
}
```

---

### 5. Create Sales Invoice
`POST /api/invoices/`
`Authorization: Bearer <access_token>`

**Request Payload**:
```json
{
  "invoice_number": "INV-2026-002",
  "invoice_date": "2026-08-23",
  "customer": 1,
  "remarks": "Regular wholesale delivery"
}
```

**Response (201 Created)**:
```json
{
  "id": 4,
  "invoice_number": "INV-2026-002",
  "invoice_date": "2026-08-23",
  "total_amount": "0.00",
  "remarks": "Regular wholesale delivery",
  "customer": 1,
  "created_by": 2,
  "updated_by": null,
  "created_at": "2026-08-23T12:10:00Z",
  "updated_at": "2026-08-23T12:10:00Z",
  "is_active": true
}
```

---

### 6. Create Sales Invoice Line Item (Consumes Stock)
`POST /api/invoice-items/`
`Authorization: Bearer <access_token>`

**Request Payload**:
```json
{
  "invoice": 4,
  "product": 3,
  "quantity": 5,
  "unit_price": "25.00"
}
```

**Response (201 Created)**:
```json
{
  "id": 8,
  "invoice": 4,
  "product": 3,
  "quantity": 5,
  "unit_price": "25.00",
  "subtotal": "125.00",
  "created_by": 2,
  "updated_by": null,
  "created_at": "2026-08-23T12:12:00Z",
  "updated_at": "2026-08-23T12:12:00Z",
  "is_active": true
}
```

---

### 7. Download Invoice PDF
`GET /api/invoices/4/pdf/`
`Authorization: Bearer <access_token>`

**Response Header**:
```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="Invoice_INV-2026-002.pdf"
```
*(Binary stream containing generated ReportLab PDF data is returned)*

---

## 24. API Design Summary
The Muniim API is a production-level RESTful service designed around stateless JWT authentication, tenant isolation rules, and multi-tenant reporting. The architecture separates routing, business processing, and database layers, using row locking to prevent race conditions during concurrent stock updates. Exception handling maps errors into standardized JSON structures, while ReportLab supports document exports.

---

## 25. Known Limitations / Future Improvements

### Existing Limitations Identified in Code
- **Direct Stock Mutation without Audit Trails on Update/Delete**:
  - `InvoiceItemService.create_invoice_item` logs stock changes using `record_stock_movement` (creating a `StockTransaction` record). However, updates and deletions in invoice items modify `current_stock` directly on the product table and do not write a `StockTransaction` audit log. This creates inconsistencies in inventory tracking.
- **Inconsistent Pagination Schemas**:
  - The API uses both DRF's `PageNumberPagination` (for catalog viewsets) and Django's native `Paginator` (for partners, sales, and purchases). Standardizing on a single pagination class would simplify client integrations.
- **No Versioning Protocol**:
  - Endpoints are resolved directly under `/api/` without a version prefix (e.g. `/api/v1/`), making future api updates harder to manage.
- **No Role-Based Authorization Enforcement**:
  - The custom user model defines user roles (`admin` and `staff`), but the viewsets and custom views only check for general authentication (`IsAuthenticated`). Staff users have access to the same resources as admins.

### Recommended Future Improvements
1. **Unify Stock Movements**: Update the update and delete logic for sales invoices and purchases to record stock changes via the `record_stock_movement` service, maintaining a complete transaction history.
2. **Standardize Pagination**: Use a custom DRF pagination class across all list views to ensure a consistent response structure.
3. **Introduce API Versioning**: Prefix routes with `/v1/` (e.g., `/api/v1/catalog/products/`) to support future updates.
4. **Enforce Role-Based Permissions**: Implement permission classes (e.g., `IsAdminUser`) to restrict sensitive administrative actions.
