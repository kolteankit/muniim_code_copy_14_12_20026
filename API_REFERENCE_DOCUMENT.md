# API Reference Document

## 1. Document Information

| Item | Details |
|------|---------|
| Project Name | Muniim Backend (Mini ERP Backend) |
| Backend Framework | Django 6.0.7 |
| API Framework | Django REST Framework (DRF) 3.17.1 |
| API Specification | OpenAPI 3.0 via `drf-spectacular` 0.30.0 |
| Authentication | JSON Web Token (JWT) via `djangorestframework-simplejwt` 5.5.1 |
| Document Version | 1.0.0 |
| Last Updated | August 23, 2026 |

---

## 2. API Overview
The Muniim Backend API provides a RESTful web interface to manage a Mini ERP application's operations. The system is split into logical modules:
- **Accounts**: Manages user registration, login (with rate limits and locking), logout, profile queries, and token refresh.
- **Catalog**: Handles products, categories, and units of measurement. In catalog views, data is isolated per user (`created_by=request.user`).
- **Partners**: Handles customer and supplier records.
- **Inventory**: Logs stock levels, adjustments, history logs, and low-stock alerts.
- **Purchases**: Tracks purchases and line items, auto-updating stock counts on receipt.
- **Sales**: Tracks sales invoices and line items, deducting stock counts on sale.
- **Reports**: Generates analytical dashboards, sales summaries, and product ranking reports.

The API is built using Django REST Framework and handles business-critical database modifications using services ([`services.py`](file:///c:/Users/PC/purchases/services.py) and [`services.py`](file:///c:/Users/PC/sales/services.py)) backed by transactions and row locks.

---

## 3. Base URL and API Configuration
- **Development Base URL**: `http://localhost:8000` / `http://127.0.0.1:8000`
- **Production Base URL**: `https://muniim-backend-1.onrender.com`
- **API Prefix**: `/api/`
- **API Version**: Not versioned in the URL path.
- **Content-Type**: `application/json`
- **Accept**: `application/json`
- **Authentication Header**: `Authorization: Bearer <access_token>`

---

## 4. Authentication
Muniim utilizes stateless JWT tokens for sessions. State-changing auth requests are throttled at 5 requests/minute.

### 4.1 Registration
- **Endpoint**: `/api/auth/register/`
- **HTTP Method**: POST
- **Authentication**: Not Required (`AllowAny` in [`RegisterView`](file:///c:/Users/PC/mini_erp/accounts/views.py#L21))
- **Request Body**: Validated against [`RegisterSerializer`](file:///c:/Users/PC/mini_erp/accounts/serializers.py#L5)
  - `name` (string, required): Full name of the user.
  - `email` (string, required): Unique email address.
  - `password` (string, required): Min 6 character password (write-only).
- **Response**: `201 Created` on success.
- **Status Codes**: 
  - `201 Created`: User created successfully.
  - `400 Bad Request`: Email already registered or invalid fields.

### 4.2 Login
- **Endpoint**: `/api/auth/login/`
- **HTTP Method**: POST
- **Authentication**: Not Required (`AllowAny` in [`LoginView`](file:///c:/Users/PC/mini_erp/accounts/views.py#L48))
- **Credentials Required**: `email` and `password`.
- **Throttling**: Login requests are throttled at `5/minute`.
- **Brute Force Lockout**: Locked out for 15 minutes if 5 consecutive failed [`LoginAttempt`](file:///c:/Users/PC/mini_erp/accounts/models.py#L42) records are logged in 15 minutes.
- **Response**: Access token (1-hour lifespan), Refresh token (7-day lifespan), and serialized User profile.

### 4.3 Token Refresh
- **Endpoint**: `/api/auth/refresh/`
- **HTTP Method**: POST
- **Authentication**: Not Required.
- **Payload**: `{"refresh": "<refresh_token>"}`
- **Response**: A new pair of rotated access and refresh tokens.

### 4.4 Logout
- **Endpoint**: `/api/auth/logout/`
- **HTTP Method**: POST
- **Authentication**: Required (`IsAuthenticated` in [`LogoutView`](file:///c:/Users/PC/mini_erp/accounts/views.py#L121))
- **Payload**: `{"refresh": "<refresh_token>"}`
- **Response**: `205 Reset Content` (invalidates/blacklists the refresh token).

### 4.5 Authentication Header
Authenticated requests require the access token passed in the Authorization header:
```http
Authorization: Bearer <access_token>
```

---

## 5. API Endpoint Summary

| # | Method | Endpoint | Description | Authentication | Permission |
|---|--------|----------|-------------|----------------|------------|
| 1 | `POST` | `/api/auth/register/` | Register a new staff user | Not Required | `AllowAny` |
| 2 | `POST` | `/api/auth/login/` | User authentication & token delivery | Not Required | `AllowAny` |
| 3 | `POST` | `/api/auth/logout/` | Terminate session & blacklist refresh token | Required | `IsAuthenticated` |
| 4 | `POST` | `/api/auth/refresh/` | Obtain a new rotated JWT access token | Not Required | JWT default |
| 5 | `GET` | `/api/auth/me/` | Fetch current user's profile info | Required | `IsAuthenticated` |
| 6 | `GET` | `/api/catalog/categories/` | List user's active categories | Required | `IsAuthenticated` |
| 7 | `POST` | `/api/catalog/categories/` | Create a new category | Required | `IsAuthenticated` |
| 8 | `GET` | `/api/catalog/categories/{id}/` | Get category details | Required | `IsAuthenticated` |
| 9 | `PUT` | `/api/catalog/categories/{id}/` | Full update on category | Required | `IsAuthenticated` |
| 10 | `PATCH` | `/api/catalog/categories/{id}/` | Partial update on category | Required | `IsAuthenticated` |
| 11 | `DELETE` | `/api/catalog/categories/{id}/` | Soft delete category (`is_active=False`) | Required | `IsAuthenticated` |
| 12 | `GET` | `/api/catalog/units/` | List user's active units | Required | `IsAuthenticated` |
| 13 | `POST` | `/api/catalog/units/` | Create a new unit | Required | `IsAuthenticated` |
| 14 | `GET` | `/api/catalog/units/{id}/` | Get unit details | Required | `IsAuthenticated` |
| 15 | `PUT` | `/api/catalog/units/{id}/` | Full update on unit | Required | `IsAuthenticated` |
| 16 | `PATCH` | `/api/catalog/units/{id}/` | Partial update on unit | Required | `IsAuthenticated` |
| 17 | `DELETE` | `/api/catalog/units/{id}/` | Soft delete unit (`is_active=False`) | Required | `IsAuthenticated` |
| 18 | `GET` | `/api/catalog/products/` | List user's active products | Required | `IsAuthenticated` |
| 19 | `POST` | `/api/catalog/products/` | Create a new product | Required | `IsAuthenticated` |
| 20 | `GET` | `/api/catalog/products/{id}/` | Get product details | Required | `IsAuthenticated` |
| 21 | `PUT` | `/api/catalog/products/{id}/` | Full update on product | Required | `IsAuthenticated` |
| 22 | `PATCH` | `/api/catalog/products/{id}/` | Partial update on product | Required | `IsAuthenticated` |
| 23 | `DELETE` | `/api/catalog/products/{id}/` | Soft delete product (`is_active=False`) | Required | `IsAuthenticated` |
| 24 | `GET` | `/api/customers/` | List active customers globally | Required | `IsAuthenticated` |
| 25 | `POST` | `/api/customers/` | Create a new customer | Required | `IsAuthenticated` |
| 26 | `GET` | `/api/customers/{id}/` | Get customer details | Required | `IsAuthenticated` |
| 27 | `PUT` | `/api/customers/{id}/` | Full update on customer details | Required | `IsAuthenticated` |
| 28 | `DELETE` | `/api/customers/{id}/` | Soft delete customer (`is_active=False`) | Required | `IsAuthenticated` |
| 29 | `GET` | `/api/suppliers/` | List active suppliers globally | Required | `IsAuthenticated` |
| 30 | `POST` | `/api/suppliers/` | Create a new supplier | Required | `IsAuthenticated` |
| 31 | `GET` | `/api/suppliers/{id}/` | Get supplier details | Required | `IsAuthenticated` |
| 32 | `PUT` | `/api/suppliers/{id}/` | Full update on supplier details | Required | `IsAuthenticated` |
| 33 | `DELETE` | `/api/suppliers/{id}/` | Soft delete supplier (`is_active=False`) | Required | `IsAuthenticated` |
| 34 | `POST` | `/api/inventory/stock-in/` | Increase stock of a product | Required | `IsAuthenticated` |
| 35 | `POST` | `/api/inventory/stock-out/` | Decrease stock of a product | Required | `IsAuthenticated` |
| 36 | `GET` | `/api/inventory/current-stock/`| View all products stock status | Required | `IsAuthenticated` |
| 37 | `POST` | `/api/inventory/stock-adjustment/`| Adjust stock to precise physical counts | Required | `IsAuthenticated` |
| 38 | `GET` | `/api/inventory/history/` | View stock transaction history | Required | `IsAuthenticated` |
| 39 | `GET` | `/api/inventory/low-stock/` | View products with low stock | Required | `IsAuthenticated` |
| 40 | `GET` | `/api/purchases/` | List active purchases globally | Required | `IsAuthenticated` |
| 41 | `POST` | `/api/purchases/` | Create a new purchase invoice header | Required | `IsAuthenticated` |
| 42 | `GET` | `/api/purchases/{id}/` | Get purchase invoice details | Required | `IsAuthenticated` |
| 43 | `PUT` | `/api/purchases/{id}/` | Full update on purchase invoice | Required | `IsAuthenticated` |
| 44 | `DELETE` | `/api/purchases/{id}/` | Soft delete purchase invoice (reverses stock) | Required | `IsAuthenticated` |
| 45 | `GET` | `/api/purchases/{id}/pdf/` | Download ReportLab generated PDF | Required | `IsAuthenticated` |
| 46 | `GET` | `/api/purchase-items/` | List active purchase items | Required | `IsAuthenticated` |
| 47 | `POST` | `/api/purchase-items/` | Add line item to purchase (increases stock) | Required | `IsAuthenticated` |
| 48 | `GET` | `/api/purchase-items/{id}/` | Get purchase item details | Required | `IsAuthenticated` |
| 49 | `PUT` | `/api/purchase-items/{id}/` | Update purchase item details | Required | `IsAuthenticated` |
| 50 | `DELETE` | `/api/purchase-items/{id}/` | Remove line item (reduces stock) | Required | `IsAuthenticated` |
| 51 | `GET` | `/api/invoices/` | List active sales invoices globally | Required | `IsAuthenticated` |
| 52 | `POST` | `/api/invoices/` | Create a new sales invoice header | Required | `IsAuthenticated` |
| 53 | `GET` | `/api/invoices/{id}/` | Get sales invoice details | Required | `IsAuthenticated` |
| 54 | `PUT` | `/api/invoices/{id}/` | Full update on sales invoice header | Required | `IsAuthenticated` |
| 55 | `DELETE` | `/api/invoices/{id}/` | Soft delete sales invoice (restores stock) | Required | `IsAuthenticated` |
| 56 | `GET` | `/api/invoices/{id}/pdf/` | Download ReportLab generated PDF | Required | `IsAuthenticated` |
| 57 | `GET` | `/api/invoice-items/` | List active sales invoice items | Required | `IsAuthenticated` |
| 58 | `POST` | `/api/invoice-items/` | Add line item to invoice (reduces stock) | Required | `IsAuthenticated` |
| 59 | `GET` | `/api/invoice-items/{id}/` | Get sales invoice item details | Required | `IsAuthenticated` |
| 60 | `PUT` | `/api/invoice-items/{id}/` | Update sales invoice item details | Required | `IsAuthenticated` |
| 61 | `DELETE` | `/api/invoice-items/{id}/` | Remove line item (restores stock) | Required | `IsAuthenticated` |
| 62 | `GET` | `/api/reports/today-sales/` | Sales invoices created today | Required | `IsAuthenticated` |
| 63 | `GET` | `/api/reports/monthly-sales/`| Sales invoices created this month | Required | `IsAuthenticated` |
| 64 | `GET` | `/api/reports/top-selling-products/`| Products sorted by volume sold | Required | `IsAuthenticated` |
| 65 | `GET` | `/api/reports/stock-report/` | Products with inventory tracking parameters| Required | `IsAuthenticated` |
| 66 | `GET` | `/api/reports/dashboard-summary/`| Core metric sums for dashboard | Required | `IsAuthenticated` |
| 67 | `GET` | `/api/reports/recent-invoices/`| Recent 10 sales invoices | Required | `IsAuthenticated` |

---

## 6. Resource-Based API Documentation

### Accounts APIs
Endpoint routes resolving accounts, tokens, and current profiles:
- `POST /api/auth/register/` (public signup)
- `POST /api/auth/login/` (public token acquisition)
- `POST /api/auth/logout/` (session termination)
- `POST /api/auth/refresh/` (token renewal)
- `GET /api/auth/me/` (profile check)

### Catalog APIs
Endpoint routes managing products, units, and categories. Scoped to `created_by=request.user`:
- `GET/POST /api/catalog/categories/`
- `GET/PUT/PATCH/DELETE /api/catalog/categories/{id}/`
- `GET/POST /api/catalog/units/`
- `GET/PUT/PATCH/DELETE /api/catalog/units/{id}/`
- `GET/POST /api/catalog/products/`
- `GET/PUT/PATCH/DELETE /api/catalog/products/{id}/`

### Partners APIs
Endpoint routes managing Customers and Suppliers:
- `GET/POST /api/customers/`
- `GET/PUT/DELETE /api/customers/{id}/`
- `GET/POST /api/suppliers/`
- `GET/PUT/DELETE /api/suppliers/{id}/`

### Inventory APIs
Endpoint routes for stock logs and movements:
- `POST /api/inventory/stock-in/`
- `POST /api/inventory/stock-out/`
- `GET /api/inventory/current-stock/`
- `POST /api/inventory/stock-adjustment/`
- `GET /api/inventory/history/`
- `GET /api/inventory/low-stock/`

### Purchases APIs
Endpoint routes managing incoming orders, bills, and products from suppliers:
- `GET/POST /api/purchases/`
- `GET/PUT/DELETE /api/purchases/{id}/`
- `GET /api/purchases/{id}/pdf/`
- `GET/POST /api/purchase-items/`
- `GET/PUT/DELETE /api/purchase-items/{id}/`

### Sales APIs
Endpoint routes managing outgoing invoices and customer products:
- `GET/POST /api/invoices/`
- `GET/PUT/DELETE /api/invoices/{id}/`
- `GET /api/invoices/{id}/pdf/`
- `GET/POST /api/invoice-items/`
- `GET/PUT/DELETE /api/invoice-items/{id}/`

### Reports APIs
Analytical endpoint summaries restricted to `created_by=request.user` datasets:
- `GET /api/reports/today-sales/`
- `GET /api/reports/monthly-sales/`
- `GET /api/reports/top-selling-products/`
- `GET /api/reports/stock-report/`
- `GET /api/reports/dashboard-summary/`
- `GET /api/reports/recent-invoices/`

---

## 7. DETAILED ENDPOINT REFERENCE

# POST /api/auth/register/

## Description
Registers a new staff user. New users default to `role="staff"`.

## Authentication
- **Authentication**: Not Required
- **Permission Class**: `AllowAny`

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`

## Request Body
```json
{
  "name": "Jane Staff",
  "email": "jane@example.com",
  "password": "<example_password>"
}
```

## Response Body
```json
{
  "success": true,
  "message": "User registered",
  "data": {
    "id": 2,
    "name": "Jane Staff",
    "email": "jane@example.com",
    "role": "staff",
    "is_active": true,
    "created_at": "2026-08-23T12:00:00Z"
  }
}
```

---

# POST /api/auth/login/

## Description
Authenticates staff/admin users using their email and password. Returns access and refresh JWT tokens.

## Authentication
- **Authentication**: Not Required
- **Permission Class**: `AllowAny`

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`

## Request Body
```json
{
  "email": "jane@example.com",
  "password": "<example_password>"
}
```

## Response Body
```json
{
  "access": "<access_token>",
  "refresh": "<refresh_token>",
  "user": {
    "id": 2,
    "name": "Jane Staff",
    "email": "jane@example.com",
    "role": "staff",
    "is_active": true,
    "created_at": "2026-08-23T12:00:00Z"
  }
}
```

---

# POST /api/auth/logout/

## Description
Blacklists the refresh token to terminate the session.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated`

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "refresh": "<refresh_token>"
}
```

## Response Body
```json
{
  "success": true,
  "message": "Logout successful."
}
```

---

# POST /api/auth/refresh/

## Description
Obtains a new rotated JWT access token and refresh token by submitting an unexpired refresh token.

## Authentication
- **Authentication**: Not Required
- **Permission Class**: Inherited from SimpleJWT default

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`

## Request Body
```json
{
  "refresh": "<refresh_token>"
}
```

## Response Body
```json
{
  "access": "<new_access_token>",
  "refresh": "<new_refresh_token>"
}
```

---

# GET /api/auth/me/

## Description
Fetches the profile info of the currently logged-in user.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated`

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "success": true,
  "data": {
    "id": 2,
    "name": "Jane Staff",
    "email": "jane@example.com",
    "role": "staff",
    "is_active": true,
    "created_at": "2026-08-23T12:00:00Z"
  }
}
```

---

# GET /api/catalog/categories/

## Description
Returns a paginated list of active categories created by the authenticated user.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `search` | String | No | Filter categories by name. | `?search=Electronics` |
| `page` | Integer | No | Index of the page. | `?page=2` |
| `page_size` | Integer | No | Number of results per page. | `?page_size=15` |

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 1,
      "name": "Electronics",
      "description": "Electronic gadgets and peripherals",
      "is_active": true,
      "created_at": "2026-08-23T12:00:00Z",
      "updated_at": "2026-08-23T12:00:00Z",
      "created_by": 2,
      "updated_by": null
    }
  ]
}
```

---

# POST /api/catalog/categories/

## Description
Creates a new product category. Ensures the category name is unique among the user's active categories.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "name": "Home Appliances",
  "description": "Kitchen and house cleaning devices"
}
```

## Response Body
```json
{
  "id": 2,
  "name": "Home Appliances",
  "description": "Kitchen and house cleaning devices",
  "is_active": true,
  "created_at": "2026-08-23T13:10:00Z",
  "updated_at": "2026-08-23T13:10:00Z",
  "created_by": 2,
  "updated_by": null
}
```

---

# GET /api/catalog/categories/{id}/

## Description
Retrieves details of a specific category matching the unique `id`. Limited to categories owned by the user.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the category. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "id": 1,
  "name": "Electronics",
  "description": "Electronic gadgets and peripherals",
  "is_active": true,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T12:00:00Z",
  "created_by": 2,
  "updated_by": null
}
```

---

# PUT /api/catalog/categories/{id}/

## Description
Fully updates a specific category. Validates fields against Category rules.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the category. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "name": "Consumer Electronics",
  "description": "Consumer level electronic gadgets"
}
```

## Response Body
```json
{
  "id": 1,
  "name": "Consumer Electronics",
  "description": "Consumer level electronic gadgets",
  "is_active": true,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T13:15:00Z",
  "created_by": 2,
  "updated_by": 2
}
```

---

# PATCH /api/catalog/categories/{id}/

## Description
Partially updates a category. Only updates submitted fields.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the category. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "description": "Modified description"
}
```

## Response Body
```json
{
  "id": 1,
  "name": "Consumer Electronics",
  "description": "Modified description",
  "is_active": true,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T13:16:00Z",
  "created_by": 2,
  "updated_by": 2
}
```

---

# DELETE /api/catalog/categories/{id}/

## Description
Deactivates the category (soft delete, sets `is_active=False`).

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the category. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
No body (soft deletes category record and returns `200 OK` or `204 No Content` depending on endpoint resolution, backend deactivates category record).

---

# GET /api/catalog/units/

## Description
Returns a paginated list of active units (e.g. pieces, kg) created by the authenticated user.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `page` | Integer | No | Page index. | `?page=2` |
| `page_size` | Integer | No | Number of results per page. | `?page_size=15` |

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 1,
      "name": "Pieces",
      "symbol": "pcs",
      "is_active": true,
      "created_at": "2026-08-23T12:00:00Z",
      "updated_at": "2026-08-23T12:00:00Z",
      "created_by": 2,
      "updated_by": null
    }
  ]
}
```

---

# POST /api/catalog/units/

## Description
Creates a new unit representation.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "name": "Kilograms",
  "symbol": "kg"
}
```

## Response Body
```json
{
  "id": 2,
  "name": "Kilograms",
  "symbol": "kg",
  "is_active": true,
  "created_at": "2026-08-23T13:20:00Z",
  "updated_at": "2026-08-23T13:20:00Z",
  "created_by": 2,
  "updated_by": null
}
```

---

# GET /api/catalog/units/{id}/

## Description
Retrieves detail of a specific unit created by the user.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the unit. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "id": 1,
  "name": "Pieces",
  "symbol": "pcs",
  "is_active": true,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T12:00:00Z",
  "created_by": 2,
  "updated_by": null
}
```

---

# PUT /api/catalog/units/{id}/

## Description
Fully updates unit details.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the unit. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "name": "Box",
  "symbol": "bx"
}
```

## Response Body
```json
{
  "id": 1,
  "name": "Box",
  "symbol": "bx",
  "is_active": true,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T13:22:00Z",
  "created_by": 2,
  "updated_by": 2
}
```

---

# PATCH /api/catalog/units/{id}/

## Description
Partially updates unit parameters.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the unit. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "symbol": "box"
}
```

## Response Body
```json
{
  "id": 1,
  "name": "Box",
  "symbol": "box",
  "is_active": true,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T13:23:00Z",
  "created_by": 2,
  "updated_by": 2
}
```

---

# DELETE /api/catalog/units/{id}/

## Description
Soft deletes a unit (`is_active=False`).

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the unit. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
No body (soft deletes unit record and returns success).

---

# GET /api/catalog/products/

## Description
Lists active products created by the user. Supports search by fields: `name`, `sku`, and `barcode`. Supports sorting/ordering by fields: `name`, `selling_price`, `current_stock`, and `created_at`.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `search` | String | No | Search products by name, sku, or barcode. | `?search=MSE` |
| `ordering` | String | No | Sort results by field. Default is `-created_at`. | `?ordering=selling_price` |
| `page` | Integer | No | Page index. | `?page=2` |
| `page_size` | Integer | No | Results per page limit. | `?page_size=20` |

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 1,
      "category_name": "Electronics",
      "unit_symbol": "pcs",
      "is_low_stock": true,
      "name": "Wireless Mouse",
      "sku": "MSE-001",
      "purchase_price": "15.00",
      "selling_price": "25.00",
      "current_stock": 0,
      "reorder_level": 10,
      "barcode": "1234567890",
      "description": "Ergonomic mouse",
      "is_active": true,
      "created_at": "2026-08-23T12:00:00Z",
      "updated_at": "2026-08-23T12:00:00Z",
      "category": 1,
      "unit": 1,
      "created_by": 2,
      "updated_by": null
    }
  ]
}
```

---

# POST /api/catalog/products/

## Description
Creates a new product record. Field `current_stock` is read-only. Standard initial stock is zero; updates should be performed via inventory stock adjustment or purchase transactions.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "name": "Mechanical Keyboard",
  "sku": "KBD-MECH-01",
  "category": 1,
  "unit": 1,
  "purchase_price": "45.00",
  "selling_price": "75.00",
  "reorder_level": 5,
  "barcode": "8765432109",
  "description": "Blue switch gaming keyboard"
}
```

## Response Body
```json
{
  "id": 2,
  "category_name": "Electronics",
  "unit_symbol": "pcs",
  "is_low_stock": true,
  "name": "Mechanical Keyboard",
  "sku": "KBD-MECH-01",
  "purchase_price": "45.00",
  "selling_price": "75.00",
  "current_stock": 0,
  "reorder_level": 5,
  "barcode": "8765432109",
  "description": "Blue switch gaming keyboard",
  "is_active": true,
  "created_at": "2026-08-23T13:30:00Z",
  "updated_at": "2026-08-23T13:30:00Z",
  "category": 1,
  "unit": 1,
  "created_by": 2,
  "updated_by": null
}
```

---

# GET /api/catalog/products/{id}/

## Description
Retrieves details of a specific product created by the user.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the product. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "id": 1,
  "category_name": "Electronics",
  "unit_symbol": "pcs",
  "is_low_stock": true,
  "name": "Wireless Mouse",
  "sku": "MSE-001",
  "purchase_price": "15.00",
  "selling_price": "25.00",
  "current_stock": 0,
  "reorder_level": 10,
  "barcode": "1234567890",
  "description": "Ergonomic mouse",
  "is_active": true,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T12:00:00Z",
  "category": 1,
  "unit": 1,
  "created_by": 2,
  "updated_by": null
}
```

---

# PUT /api/catalog/products/{id}/

## Description
Fully updates product details. Note that `current_stock` is read-only and cannot be changed here.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the product. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "name": "Wireless Gaming Mouse",
  "sku": "MSE-001",
  "category": 1,
  "unit": 1,
  "purchase_price": "18.00",
  "selling_price": "29.99",
  "reorder_level": 10,
  "barcode": "1234567890",
  "description": "Upgraded gaming mouse"
}
```

## Response Body
```json
{
  "id": 1,
  "category_name": "Electronics",
  "unit_symbol": "pcs",
  "is_low_stock": true,
  "name": "Wireless Gaming Mouse",
  "sku": "MSE-001",
  "purchase_price": "18.00",
  "selling_price": "29.99",
  "current_stock": 0,
  "reorder_level": 10,
  "barcode": "1234567890",
  "description": "Upgraded gaming mouse",
  "is_active": true,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T13:35:00Z",
  "category": 1,
  "unit": 1,
  "created_by": 2,
  "updated_by": 2
}
```

---

# PATCH /api/catalog/products/{id}/

## Description
Partially updates product fields.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the product. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "selling_price": "27.50"
}
```

## Response Body
```json
{
  "id": 1,
  "category_name": "Electronics",
  "unit_symbol": "pcs",
  "is_low_stock": true,
  "name": "Wireless Gaming Mouse",
  "sku": "MSE-001",
  "purchase_price": "18.00",
  "selling_price": "27.50",
  "current_stock": 0,
  "reorder_level": 10,
  "barcode": "1234567890",
  "description": "Upgraded gaming mouse",
  "is_active": true,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T13:36:00Z",
  "category": 1,
  "unit": 1,
  "created_by": 2,
  "updated_by": 2
}
```

---

# DELETE /api/catalog/products/{id}/

## Description
Soft deletes the product (`is_active=False`).

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the product. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
No body.

---

# GET /api/customers/

## Description
Returns a list of active customers. Supports keyword query matching on `name`, `customer_code`, `email`, and `phone`.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `search` | String | No | Search customers by name, code, email, or phone. | `?search=John` |
| `page` | Integer | No | Page number (default is 1). | `?page=1` |
| `page_size` | Integer | No | Page size count limit (default is 10). | `?page_size=10` |

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "count": 1,
  "total_pages": 1,
  "current_page": 1,
  "next_page": null,
  "previous_page": null,
  "results": [
    {
      "id": 1,
      "customer_code": "CUST-001",
      "name": "John Customer",
      "email": "john@example.com",
      "phone": "9876543210",
      "gst_number": "27AAAAA1111A1Z1",
      "address": "123 Business Street",
      "city": "Mumbai",
      "state": "Maharashtra",
      "country": "India",
      "pincode": "400001",
      "is_active": true,
      "created_at": "2026-08-23T12:00:00Z",
      "updated_at": "2026-08-23T12:00:00Z"
    }
  ]
}
```

---

# POST /api/customers/

## Description
Creates a new customer. Validates phone number (digits only, length 10) and GST number (length 15).

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "customer_code": "CUST-002",
  "name": "Jane Customer",
  "email": "jane.c@example.com",
  "phone": "8765432109",
  "gst_number": "27BBBBB2222B2Z2",
  "address": "456 Commerce Road",
  "city": "Delhi",
  "state": "Delhi",
  "country": "India",
  "pincode": "110001"
}
```

## Response Body
```json
{
  "id": 2,
  "customer_code": "CUST-002",
  "name": "Jane Customer",
  "email": "jane.c@example.com",
  "phone": "8765432109",
  "gst_number": "27BBBBB2222B2Z2",
  "address": "456 Commerce Road",
  "city": "Delhi",
  "state": "Delhi",
  "country": "India",
  "pincode": "110001",
  "is_active": true,
  "created_at": "2026-08-23T13:40:00Z",
  "updated_at": "2026-08-23T13:40:00Z"
}
```

---

# GET /api/customers/{id}/

## Description
Retrieves details of a specific active customer.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the customer. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "id": 1,
  "customer_code": "CUST-001",
  "name": "John Customer",
  "email": "john@example.com",
  "phone": "9876543210",
  "gst_number": "27AAAAA1111A1Z1",
  "address": "123 Business Street",
  "city": "Mumbai",
  "state": "Maharashtra",
  "country": "India",
  "pincode": "400001",
  "is_active": true,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T12:00:00Z"
}
```

---

# PUT /api/customers/{id}/

## Description
Fully updates customer parameters.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the customer. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "customer_code": "CUST-001",
  "name": "John Customer Jr.",
  "email": "john.jr@example.com",
  "phone": "9876543210",
  "gst_number": "27AAAAA1111A1Z1",
  "address": "123 Business Street",
  "city": "Mumbai",
  "state": "Maharashtra",
  "country": "India",
  "pincode": "400001"
}
```

## Response Body
```json
{
  "id": 1,
  "customer_code": "CUST-001",
  "name": "John Customer Jr.",
  "email": "john.jr@example.com",
  "phone": "9876543210",
  "gst_number": "27AAAAA1111A1Z1",
  "address": "123 Business Street",
  "city": "Mumbai",
  "state": "Maharashtra",
  "country": "India",
  "pincode": "400001",
  "is_active": true,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T13:45:00Z"
}
```

---

# DELETE /api/customers/{id}/

## Description
Soft deletes a customer. Returns a conflict status (409) if the customer is linked to active invoice records.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the customer. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "message": "Customer deleted successfully"
}
```

---

# GET /api/suppliers/

## Description
Returns a list of active suppliers. Supports keyword searching on `name`, `supplier_code`, `email`, and `phone`.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `search` | String | No | Search suppliers by name, code, email, or phone. | `?search=Supply` |
| `page` | Integer | No | Page index (default is 1). | `?page=1` |
| `page_size` | Integer | No | Page items count limit (default is 10). | `?page_size=10` |

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "count": 1,
  "total_pages": 1,
  "current_page": 1,
  "next_page": null,
  "previous_page": null,
  "results": [
    {
      "id": 1,
      "supplier_code": "SUPP-001",
      "name": "Global Supplies",
      "email": "global@example.com",
      "phone": "9998887776",
      "gst_number": "27GGGGG9999G9Z9",
      "address": "789 Industry Boulevard",
      "city": "Chennai",
      "state": "Tamil Nadu",
      "country": "India",
      "pincode": "600001",
      "is_active": true,
      "created_at": "2026-08-23T12:00:00Z",
      "updated_at": "2026-08-23T12:00:00Z"
    }
  ]
}
```

---

# POST /api/suppliers/

## Description
Creates a new supplier partner record. Validates phone format and GST lengths.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "supplier_code": "SUPP-002",
  "name": "Express Logistics",
  "email": "express@example.com",
  "phone": "8887776665",
  "gst_number": "27EEEEE8888E8Z8",
  "address": "456 Transit Terminal",
  "city": "Bangalore",
  "state": "Karnataka",
  "country": "India",
  "pincode": "560001"
}
```

## Response Body
```json
{
  "id": 2,
  "supplier_code": "SUPP-002",
  "name": "Express Logistics",
  "email": "express@example.com",
  "phone": "8887776665",
  "gst_number": "27EEEEE8888E8Z8",
  "address": "456 Transit Terminal",
  "city": "Bangalore",
  "state": "Karnataka",
  "country": "India",
  "pincode": "560001",
  "is_active": true,
  "created_at": "2026-08-23T13:50:00Z",
  "updated_at": "2026-08-23T13:50:00Z"
}
```

---

# GET /api/suppliers/{id}/

## Description
Retrieves details of a specific active supplier.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the supplier. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "id": 1,
  "supplier_code": "SUPP-001",
  "name": "Global Supplies",
  "email": "global@example.com",
  "phone": "9998887776",
  "gst_number": "27GGGGG9999G9Z9",
  "address": "789 Industry Boulevard",
  "city": "Chennai",
  "state": "Tamil Nadu",
  "country": "India",
  "pincode": "600001",
  "is_active": true,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T12:00:00Z"
}
```

---

# PUT /api/suppliers/{id}/

## Description
Fully updates supplier parameters.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the supplier. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "supplier_code": "SUPP-001",
  "name": "Global Supplies Corp",
  "email": "info@globalsupplies.com",
  "phone": "9998887776",
  "gst_number": "27GGGGG9999G9Z9",
  "address": "789 Industry Boulevard",
  "city": "Chennai",
  "state": "Tamil Nadu",
  "country": "India",
  "pincode": "600001"
}
```

## Response Body
```json
{
  "id": 1,
  "supplier_code": "SUPP-001",
  "name": "Global Supplies Corp",
  "email": "info@globalsupplies.com",
  "phone": "9998887776",
  "gst_number": "27GGGGG9999G9Z9",
  "address": "789 Industry Boulevard",
  "city": "Chennai",
  "state": "Tamil Nadu",
  "country": "India",
  "pincode": "600001",
  "is_active": true,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T13:55:00Z"
}
```

---

# DELETE /api/suppliers/{id}/

## Description
Soft-deletes a supplier. Returns conflict (409) if the supplier is linked to existing purchase records.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the supplier. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "message": "Supplier deleted successfully"
}
```

---

# POST /api/inventory/stock-in/

## Description
Increases a product's current stock count. Registers an audit-level transaction of type `IN`, reference type `adjustment`, and reference ID `0`.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "product_id": 1,
  "quantity": 10,
  "remarks": "Received sample items"
}
```

## Response Body
```json
{
  "success": true,
  "message": "Stock added",
  "closing_stock": 10
}
```

---

# POST /api/inventory/stock-out/

## Description
Decreases a product's current stock count. Registers an audit-level transaction of type `OUT`, reference type `adjustment`, and reference ID `0`. Validates that quantity does not exceed current stock levels.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "product_id": 1,
  "quantity": 3,
  "remarks": "Discarded damaged samples"
}
```

## Response Body
```json
{
  "success": true,
  "message": "Stock removed",
  "closing_stock": 7
}
```

---

# GET /api/inventory/current-stock/

## Description
Returns a list of all active products alongside their current inventory levels. This list is not paginated.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "success": true,
  "data": [
    {
      "id": 1,
      "name": "Wireless Gaming Mouse",
      "sku": "MSE-001",
      "current_stock": 7,
      "reorder_level": 10,
      "is_low_stock": true
    }
  ]
}
```

---

# POST /api/inventory/stock-adjustment/

## Description
Performs a manual override adjustment (e.g. after a physical stock count). Calculates the variance between the target and current values and triggers a stock transaction inside an atomic block.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "product_id": 1,
  "new_stock": 15,
  "remarks": "Physical audit verification"
}
```

## Response Body
```json
{
  "success": true,
  "message": "Stock adjusted",
  "closing_stock": 15
}
```

---

# GET /api/inventory/history/

## Description
Returns a chronological log of all stock movements. Supports query filtering by `product_id` and transaction type (`IN` / `OUT`).

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `product_id` | Integer | No | Filter transactions by a specific product. | `?product_id=1` |
| `type` | String | No | Filter by transaction type (`IN` or `OUT`). | `?type=IN` |
| `page` | Integer | No | Page index. | `?page=2` |

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "count": 2,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 2,
      "product": 1,
      "product_name": "Wireless Gaming Mouse",
      "product_sku": "MSE-001",
      "transaction_type": "IN",
      "quantity": 8,
      "reference_type": "adjustment",
      "reference_id": 0,
      "opening_stock": 7,
      "closing_stock": 15,
      "remarks": "Physical audit verification",
      "transaction_date": "2026-08-23T13:58:00Z"
    },
    {
      "id": 1,
      "product": 1,
      "product_name": "Wireless Gaming Mouse",
      "product_sku": "MSE-001",
      "transaction_type": "IN",
      "quantity": 10,
      "reference_type": "adjustment",
      "reference_id": 0,
      "opening_stock": 0,
      "closing_stock": 10,
      "remarks": "Received sample items",
      "transaction_date": "2026-08-23T13:56:00Z"
    }
  ]
}
```

---

# GET /api/inventory/low-stock/

## Description
Lists products with stock levels at or below their configured reorder level threshold. Useful for dashboards.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `page` | Integer | No | Page index. | `?page=1` |

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "count": 0,
  "next": null,
  "previous": null,
  "results": []
}
```

---

# GET /api/purchases/

## Description
Returns a list of supplier purchases. Supports keyword querying on `purchase_number`.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `search` | String | No | Search purchases by purchase number. | `?search=PUR-2026` |
| `page` | Integer | No | Page number (default is 1). | `?page=1` |
| `page_size` | Integer | No | Results per page limit (default is 10). | `?page_size=10` |

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "count": 1,
  "total_pages": 1,
  "current_page": 1,
  "next_page": null,
  "previous_page": null,
  "results": [
    {
      "id": 1,
      "purchase_number": "PUR-2026-001",
      "purchase_date": "2026-08-23",
      "total_amount": "450.00",
      "remarks": "Initial replenishment order",
      "supplier": 1,
      "created_by": 2,
      "updated_by": null,
      "created_at": "2026-08-23T12:00:00Z",
      "updated_at": "2026-08-23T12:00:00Z",
      "is_active": true
    }
  ]
}
```

---

# POST /api/purchases/

## Description
Creates a new purchase record header. `total_amount` is read-only and is updated when line items are added/modified.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "purchase_number": "PUR-2026-002",
  "purchase_date": "2026-08-23",
  "supplier": 1,
  "remarks": "Additional stock request"
}
```

## Response Body
```json
{
  "id": 2,
  "purchase_number": "PUR-2026-002",
  "purchase_date": "2026-08-23",
  "total_amount": "0.00",
  "remarks": "Additional stock request",
  "supplier": 1,
  "created_by": 2,
  "updated_by": null,
  "created_at": "2026-08-23T14:00:00Z",
  "updated_at": "2026-08-23T14:00:00Z",
  "is_active": true
}
```

---

# GET /api/purchases/{id}/

## Description
Retrieves details of a specific purchase.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the purchase. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "id": 1,
  "purchase_number": "PUR-2026-001",
  "purchase_date": "2026-08-23",
  "total_amount": "450.00",
  "remarks": "Initial replenishment order",
  "supplier": 1,
  "created_by": 2,
  "updated_by": null,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T12:00:00Z",
  "is_active": true
}
```

---

# PUT /api/purchases/{id}/

## Description
Fully updates purchase parameters (e.g. date, number, remarks).

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the purchase. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "purchase_number": "PUR-2026-001-REV",
  "purchase_date": "2026-08-23",
  "supplier": 1,
  "remarks": "Revised replenishment order details"
}
```

## Response Body
```json
{
  "id": 1,
  "purchase_number": "PUR-2026-001-REV",
  "purchase_date": "2026-08-23",
  "total_amount": "450.00",
  "remarks": "Revised replenishment order details",
  "supplier": 1,
  "created_by": 2,
  "updated_by": 2,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T14:05:00Z",
  "is_active": true
}
```

---

# DELETE /api/purchases/{id}/

## Description
Deactivates a purchase invoice and reverses associated stock updates by locking product rows and subtracting quantities.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the purchase. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
No body (`204 No Content` on success).

---

# GET /api/purchases/{id}/pdf/

## Description
Generates a PDF file of the purchase invoice using ReportLab.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the purchase. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
Binary stream containing the PDF file.
- Header: `Content-Disposition: attachment; filename="Purchase_PUR-2026-001.pdf"`

---

# GET /api/purchase-items/

## Description
Lists active purchase line items globally or filtered by a specific purchase order.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `purchase_id` | Integer | No | Filter items matching a specific purchase ID. | `?purchase_id=1` |
| `page` | Integer | No | Page index. | `?page=1` |
| `page_size` | Integer | No | Results limit. | `?page_size=10` |

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "count": 1,
  "total_pages": 1,
  "current_page": 1,
  "next_page": null,
  "previous_page": null,
  "results": [
    {
      "id": 1,
      "purchase": 1,
      "product": 1,
      "quantity": 10,
      "unit_price": "45.00",
      "subtotal": "450.00",
      "created_by": 2,
      "updated_by": null,
      "created_at": "2026-08-23T12:00:00Z",
      "updated_at": "2026-08-23T12:00:00Z",
      "is_active": true
    }
  ]
}
```

---

# POST /api/purchase-items/

## Description
Appends a line item to a purchase order. Deducts stock (type `IN`) and updates the purchase total.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "purchase": 2,
  "product": 1,
  "quantity": 5,
  "unit_price": "45.00"
}
```

## Response Body
```json
{
  "id": 2,
  "purchase": 2,
  "product": 1,
  "quantity": 5,
  "unit_price": "45.00",
  "subtotal": "225.00",
  "created_by": 2,
  "updated_by": null,
  "created_at": "2026-08-23T14:10:00Z",
  "updated_at": "2026-08-23T14:10:00Z",
  "is_active": true
}
```

---

# GET /api/purchase-items/{id}/

## Description
Retrieves details of a specific purchase item.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the purchase line item. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "id": 1,
  "purchase": 1,
  "product": 1,
  "quantity": 10,
  "unit_price": "45.00",
  "subtotal": "450.00",
  "created_by": 2,
  "updated_by": null,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T12:00:00Z",
  "is_active": true
}
```

---

# PUT /api/purchase-items/{id}/

## Description
Updates purchase line item quantity/price. Note that the `purchase` field is read-only here. Adjusts stock levels depending on quantity changes.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the purchase line item. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "product": 1,
  "quantity": 12,
  "unit_price": "43.00"
}
```

## Response Body
```json
{
  "id": 1,
  "purchase": 1,
  "product": 1,
  "quantity": 12,
  "unit_price": "43.00",
  "subtotal": "516.00",
  "created_by": 2,
  "updated_by": 2,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T14:15:00Z",
  "is_active": true
}
```

---

# DELETE /api/purchase-items/{id}/

## Description
Removes a line item. Reverses stock updates.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the purchase item. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
No body (`204 No Content` on success).

---

# GET /api/invoices/

## Description
Returns a list of sales invoices. Supports keyword querying on `invoice_number`.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `search` | String | No | Search invoices by invoice number. | `?search=INV` |
| `page` | Integer | No | Page number index (default is 1). | `?page=1` |
| `page_size` | Integer | No | Page results limit (default is 10). | `?page_size=10` |

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "count": 1,
  "total_pages": 1,
  "current_page": 1,
  "next_page": null,
  "previous_page": null,
  "results": [
    {
      "id": 1,
      "invoice_number": "INV-2026-001",
      "invoice_date": "2026-08-23",
      "total_amount": "250.00",
      "remarks": "Express shipping invoice",
      "customer": 1,
      "created_by": 2,
      "updated_by": null,
      "created_at": "2026-08-23T12:00:00Z",
      "updated_at": "2026-08-23T12:00:00Z",
      "is_active": true
    }
  ]
}
```

---

# POST /api/invoices/

## Description
Creates a new sales invoice. The `total_amount` parameter is read-only and is updated when line items are added/modified.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "invoice_number": "INV-2026-002",
  "invoice_date": "2026-08-23",
  "customer": 1,
  "remarks": "Store walk-in order"
}
```

## Response Body
```json
{
  "id": 2,
  "invoice_number": "INV-2026-002",
  "invoice_date": "2026-08-23",
  "total_amount": "0.00",
  "remarks": "Store walk-in order",
  "customer": 1,
  "created_by": 2,
  "updated_by": null,
  "created_at": "2026-08-23T14:20:00Z",
  "updated_at": "2026-08-23T14:20:00Z",
  "is_active": true
}
```

---

# GET /api/invoices/{id}/

## Description
Retrieves details of a specific invoice.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the invoice. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "id": 1,
  "invoice_number": "INV-2026-001",
  "invoice_date": "2026-08-23",
  "total_amount": "250.00",
  "remarks": "Express shipping invoice",
  "customer": 1,
  "created_by": 2,
  "updated_by": null,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T12:00:00Z",
  "is_active": true
}
```

---

# PUT /api/invoices/{id}/

## Description
Fully updates sales invoice header details.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the invoice. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "invoice_number": "INV-2026-001-REV",
  "invoice_date": "2026-08-23",
  "customer": 1,
  "remarks": "Revised delivery terms"
}
```

## Response Body
```json
{
  "id": 1,
  "invoice_number": "INV-2026-001-REV",
  "invoice_date": "2026-08-23",
  "total_amount": "250.00",
  "remarks": "Revised delivery terms",
  "customer": 1,
  "created_by": 2,
  "updated_by": 2,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T14:25:00Z",
  "is_active": true
}
```

---

# DELETE /api/invoices/{id}/

## Description
Soft deletes a sales invoice and restores stock consumed by the invoice line items.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the invoice. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
No body (`204 No Content` on success).

---

# GET /api/invoices/{id}/pdf/

## Description
Generates a PDF file of the sales invoice using ReportLab.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the invoice. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
Binary stream containing the PDF file.
- Header: `Content-Disposition: attachment; filename="Invoice_INV-2026-001.pdf"`

---

# GET /api/invoice-items/

## Description
Lists active sales invoice line items globally or filtered by a specific invoice ID.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `invoice_id` | Integer | No | Filter items matching a specific invoice ID. | `?invoice_id=1` |
| `page` | Integer | No | Page index. | `?page=1` |
| `page_size` | Integer | No | Results limit. | `?page_size=10` |

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "count": 1,
  "total_pages": 1,
  "current_page": 1,
  "next_page": null,
  "previous_page": null,
  "results": [
    {
      "id": 1,
      "invoice": 1,
      "product": 1,
      "quantity": 10,
      "unit_price": "25.00",
      "subtotal": "250.00",
      "created_by": 2,
      "updated_by": null,
      "created_at": "2026-08-23T12:00:00Z",
      "updated_at": "2026-08-23T12:00:00Z",
      "is_active": true
    }
  ]
}
```

---

# POST /api/invoice-items/

## Description
Appends a line item to an invoice. Deducts stock (type `OUT`) and updates the invoice total. Validates product active status and stock availability.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "invoice": 2,
  "product": 1,
  "quantity": 2,
  "unit_price": "25.00"
}
```

## Response Body
```json
{
  "id": 2,
  "invoice": 2,
  "product": 1,
  "quantity": 2,
  "unit_price": "25.00",
  "subtotal": "50.00",
  "created_by": 2,
  "updated_by": null,
  "created_at": "2026-08-23T14:30:00Z",
  "updated_at": "2026-08-23T14:30:00Z",
  "is_active": true
}
```

---

# GET /api/invoice-items/{id}/

## Description
Retrieves details of a specific invoice item.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the invoice line item. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "id": 1,
  "invoice": 1,
  "product": 1,
  "quantity": 10,
  "unit_price": "25.00",
  "subtotal": "250.00",
  "created_by": 2,
  "updated_by": null,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T12:00:00Z",
  "is_active": true
}
```

---

# PUT /api/invoice-items/{id}/

## Description
Updates invoice line item quantity/price. Note that the `invoice` field is read-only here. Adjusts stock levels depending on quantity changes.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the invoice line item. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Content-Type: application/json`
- `Authorization: Bearer <access_token>`

## Request Body
```json
{
  "product": 1,
  "quantity": 8,
  "unit_price": "25.00"
}
```

## Response Body
```json
{
  "id": 1,
  "invoice": 1,
  "product": 1,
  "quantity": 8,
  "unit_price": "25.00",
  "subtotal": "200.00",
  "created_by": 2,
  "updated_by": 2,
  "created_at": "2026-08-23T12:00:00Z",
  "updated_at": "2026-08-23T14:35:00Z",
  "is_active": true
}
```

---

# DELETE /api/invoice-items/{id}/

## Description
Removes a line item. Restores stock level.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated` (global settings)

## URL Parameters
| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `id` | Integer | Yes | Unique ID of the invoice item. | `1` |

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
No body (`204 No Content` on success).

---

# GET /api/reports/today-sales/

## Description
Returns sales figures and a list of active invoices created today by the authenticated user.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated`

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "total_sales": 200.00,
  "total_invoices": 1,
  "invoices": [
    {
      "id": 1,
      "invoice_number": "INV-2026-001-REV",
      "invoice_date": "2026-08-23",
      "customer_name": "John Customer Jr.",
      "total_amount": "200.00"
    }
  ]
}
```

---

# GET /api/reports/monthly-sales/

## Description
Returns sales figures and active invoices created this month by the authenticated user.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated`

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "month": "August",
  "year": 2026,
  "total_sales": 200.00,
  "total_invoices": 1,
  "invoices": [
    {
      "id": 1,
      "invoice_number": "INV-2026-001-REV",
      "invoice_date": "2026-08-23",
      "customer_name": "John Customer Jr.",
      "total_amount": "200.00"
    }
  ]
}
```

---

# GET /api/reports/top-selling-products/

## Description
Returns products ordered descending by total quantity sold. Scoped to invoices created by the authenticated user.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated`

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "total_products": 1,
  "products": [
    {
      "product__id": 1,
      "product__name": "Wireless Gaming Mouse",
      "total_quantity": 8
    }
  ]
}
```

---

# GET /api/reports/stock-report/

## Description
Lists products with current stock status created by the authenticated user.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated`

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "total_products": 1,
  "products": [
    {
      "id": 1,
      "name": "Wireless Gaming Mouse",
      "current_stock": 15,
      "reorder_level": 10,
      "is_low_stock": false
    }
  ]
}
```

---

# GET /api/reports/dashboard-summary/

## Description
Returns totals dashboard parameters: overall sales, invoice counts, product counts, and low-stock indicator levels. Scoped to the authenticated user.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated`

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "total_sales": 200.00,
  "total_invoices": 1,
  "total_products": 2,
  "low_stock_products": 1
}
```

---

# GET /api/reports/recent-invoices/

## Description
Lists the most recent 10 active invoices created by the authenticated user.

## Authentication
- **Authentication**: Required (`JWTAuthentication`)
- **Permission Class**: `IsAuthenticated`

## URL Parameters
No URL parameters.

## Query Parameters
No query parameters.

## Request Headers
- `Authorization: Bearer <access_token>`

## Request Body
No request body.

## Response Body
```json
{
  "total_invoices": 1,
  "invoices": [
    {
      "id": 1,
      "invoice_number": "INV-2026-001-REV",
      "invoice_date": "2026-08-23",
      "customer_name": "John Customer Jr.",
      "total_amount": "200.00"
    }
  ]
}
```
