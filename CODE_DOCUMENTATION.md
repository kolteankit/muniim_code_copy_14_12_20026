# Code Documentation

## 1. Document Information

| Item | Details |
|------|---------|
| Project Name | Muniim Backend (Mini ERP Backend) |
| Backend Framework | Django 6.0.7 |
| Python Version | Not specified in the current implementation (recommended: Python 3.10+) |
| Django Version | 6.0.7 |
| DRF Version | 3.17.1 |
| Database | PostgreSQL (Production) / SQLite (Development Fallback) |
| Documentation Version | 1.0.0 |
| Last Updated | August 23, 2026 |

---

## 2. Project Overview
Muniim Backend is a lightweight enterprise resource planning (ERP) server. It is built to facilitate basic financial, inventory, catalog, and partner management workflows:
- **Catalog Management**: Creation and lookup of active Categories, Units of measurement, and Products. Scoped at the database query level to the requesting user (`created_by=request.user`) to ensure privacy.
- **Inventory Control**: Logs stock movements (Stock-In, Stock-Out, and adjustments) and triggers low-stock alerts.
- **Transaction Generation**: Sales invoices and purchases orders, automatically adjusting product stock.
- **Business Reporting**: Provides dashboards, top-selling product metrics, and monthly financial sales numbers.
- **PDF Invoicing**: Generates dynamic, downloadable PDF invoices using ReportLab.
- **User Authentication**: Secure authentication via JWT token endpoints, complete with throttling and brute-force account lockout.

### Architectural Blueprint
The project uses a decoupled layered architecture:
```text
Client Request
  ↓
URL Routing (urls.py)
  ↓
Middleware (Security, CORS, Auth)
  ↓
DRF View / ViewSet Layer (views.py)
  ↓
Service Layer (services.py) — coordinates transaction flow, locks rows, executes logic
  ↓
Repository Layer (repositories.py) — encapsulates ORM query building
  ↓
Django ORM / Models (models.py)
  ↓
Database (PostgreSQL / SQLite)
```

---

## 3. Technology Stack

| Technology | Version | Purpose |
|------------|---------|---------|
| **Python** | 3.10+ | Programming language |
| **Django** | 6.0.7 | Main web framework |
| **Django REST Framework** | 3.17.1 | API construction and serialization toolset |
| **SimpleJWT** | 5.5.1 | JSON Web Token (JWT) stateless auth management |
| **psycopg2-binary** | 2.9.12 | PostgreSQL database connector client |
| **django-filter** | 26.1 | Generic query parameter filtering |
| **django-cors-headers** | 4.9.0 | CORS headers control middleware |
| **drf-spectacular** | 0.30.0 | OpenAPI v3 schema generation and Swagger UI render |
| **ReportLab** | 5.0.0 | Dynamic PDF billing invoice builder |
| **WhiteNoise** | 6.12.0 | Static resource rendering in production environments |
| **python-decouple** | 3.8 | Environmental file (`.env`) decryption |

---

## 4. Project Directory Structure

```text
mini_erp/
├── manage.py
├── requirements.txt
├── .env
├── config/
│   ├── __init__.py
│   ├── asgi.py
│   ├── settings.py           # Core settings, database, SimpleJWT config, DRF class overrides
│   ├── urls.py               # Root API router including spectacular OpenAPI URLs
│   └── wsgi.py
├── core/
│   ├── exceptions.py         # Custom exception handler formatting response errors
│   ├── models.py             # AuditModel abstract model with timestamp/user foreign keys
│   ├── pagination.py         # StandardResultsPagination (10-100 page sizing)
│   ├── permissions.py        # Custom permissions placeholder
│   └── views.py              # Core helper views
├── accounts/
│   ├── models.py             # Custom User and LoginAttempt models
│   ├── serializers.py        # RegisterSerializer and UserSerializer
│   ├── urls.py               # Authentication path maps
│   └── views.py              # RegisterView, LoginView (lockout, rate limits), LogoutView, MeView
├── catalog/
│   ├── models.py             # Category, Unit, and Product entities inheriting AuditModel
│   ├── serializers.py        # CategorySerializer (uniqueness checks), UnitSerializer, ProductSerializer
│   ├── urls.py               # DefaultRouter endpoint registry
│   └── views.py              # BaseAuditViewSet, CategoryViewSet, UnitViewSet, ProductViewSet
├── partners/
│   ├── models.py             # BasePartner, Customer, and Supplier models
│   ├── serializers.py        # CustomerSerializer & SupplierSerializer (validates phone and GST numbers)
│   ├── services.py           # CustomerService and SupplierService layers
│   ├── repositories.py       # CustomerRepository and SupplierRepository data-access wrapper
│   ├── urls.py               # Customer and Supplier routes
│   └── views.py              # APIViews with manual Django Paginator parsing
├── inventory/
│   ├── models.py             # StockTransaction logging table
│   ├── serializers.py        # StockMovementSerializer, ProductStockSerializer, StockAdjustmentSerializer
│   ├── services.py           # record_stock_movement (with Row Locking select_for_update)
│   ├── urls.py               # Stock control routes
│   └── views.py              # StockInView, StockOutView, CurrentStockView, StockAdjustmentView, LowStockView
├── purchases/
│   ├── models.py             # Purchase and PurchaseItem tables
│   ├── serializers.py        # PurchaseSerializer and PurchaseItemSerializer
│   ├── services.py           # PurchaseService (PDF rendering) and PurchaseItemService (reverses stock changes)
│   ├── repositories.py       # PurchaseRepository and PurchaseItemRepository
│   ├── urls.py               # Purchase routing endpoints
│   └── views.py              # PurchaseListCreateAPIView, PurchasePDFAPIView, PurchaseItem views
├── sales/
│   ├── models.py             # Invoice and InvoiceItem tables
│   ├── serializers.py        # InvoiceSerializer and InvoiceItemSerializer
│   ├── services.py           # InvoiceService (PDF rendering) and InvoiceItemService (deducts stock, checks constraints)
│   ├── repositories.py       # InvoiceRepository and InvoiceItemRepository
│   ├── urls.py               # Invoice routing endpoints
│   └── views.py              # InvoiceListCreateAPIView, InvoicePDFAPIView, InvoiceItem views
└── reports/
    ├── serializers.py        # TodaySalesInvoiceSerializer, TopSellingProductSerializer, StockReportSerializer
    ├── services.py           # ReportService summaries math logic
    ├── repositories.py       # ReportRepository fetching raw ORM data scoped to user
    ├── urls.py               # Analytics endpoints
    └── views.py              # TodaySales, MonthlySales, TopSelling, StockReport, DashboardSummary views
```

---

## 5. Architectural Flow & Patterns

### 5.1 Decoupled Layered Services Pattern
Core transactions (Invoices, Purchases, Inventory adjustments) separate logic into views, services, and repositories:
- **View Layer**: Validates request parameters and structure, calling service methods and returning JSON.
- **Service Layer**: Coordinates transactional databases and business policies. Handles row locks (`select_for_update`) and rolls back operations if validations fail.
- **Repository Layer**: Encapsulates ORM query sets and data mutations (create, update, delete).

### 5.2 User Isolation (Row-Level Multi-Tenancy)
Catalog and report models enforce data isolation. ViewSets and report repositories filter requests:
- In `CategoryViewSet`, `UnitViewSet`, and `ProductViewSet`, the query scope is restricted via `get_queryset()`:
  ```python
  def get_queryset(self):
      return Product.objects.filter(is_active=True, created_by=self.request.user)
  ```
- Similarly, all reports in `ReportRepository` filter records by the requesting user:
  ```python
  Invoice.objects.filter(is_active=True, created_by=user)
  ```
- Partners, purchases, and sales invoices, however, query globally across all active records.

### 5.3 Audit Tracing ([`core/models.py`](file:///c:/Users/PC/mini_erp/core/models.py))
Most models inherit from `AuditModel`, which provides automatic metadata fields:
- `is_active` (soft delete indicator).
- `created_by` / `updated_by` (foreign keys to user).
- `created_at` / `updated_at` (automatic timestamps).

The base ViewSet ([`catalog/views.py`](file:///c:/Users/PC/mini_erp/catalog/views.py#L16)) automatically updates these fields:
```python
class BaseAuditViewSet(viewsets.ModelViewSet):
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, is_active=True)

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)
        
    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save()
```

---

## 6. Core Modules & Code Analysis

### 6.1 Authentication Module ([`accounts/views.py`](file:///c:/Users/PC/mini_erp/accounts/views.py))
`LoginView` inherits from simplejwt `TokenObtainPairView` to implement security logic:
- **Rate Limiting**: `login` rate limit defaults to 5 requests per minute using DRF's `ScopedRateThrottle`.
- **Brute Force Lockout**:
  - Unsuccessful login attempts raise `AuthenticationFailed`, creating a `LoginAttempt` record with `is_success=False`.
  - The view checks failed login counts within a 15-minute window (`LOCKOUT_MINUTES = 15`). If failed attempts reach 5 (`MAX_FAILED_ATTEMPTS = 5`), the view returns `429 Too Many Requests`.

```python
def is_account_locked(self, email):
    cutoff_time = timezone.now() - timedelta(minutes=self.LOCKOUT_MINUTES)
    failed_attempts = LoginAttempt.objects.filter(
        email=email,
        is_success=False,
        attempted_at__gte=cutoff_time
    ).count()
    return failed_attempts >= self.MAX_FAILED_ATTEMPTS
```

### 6.2 Catalog Module ([`catalog/views.py`](file:///c:/Users/PC/mini_erp/catalog/views.py))
Enforces user isolation and soft deletion:
- `CategorySerializer` ensures unique naming among active categories.
- ViewSets inherit from `BaseAuditViewSet`, which overrides standard delete calls to perform a soft-delete (setting `is_active=False`).
- Products feature an `is_low_stock` property method:
  ```python
  @property
  def is_low_stock(self):
      return self.current_stock <= self.reorder_level
  ```

### 6.3 Partners Module ([`partners/serializers.py`](file:///c:/Users/PC/mini_erp/partners/serializers.py))
Defines custom field validation:
- Phone validation verifies input is a 10-digit number.
- GST number validation enforces exactly 15 characters.

```python
def validate_phone(self, value):
    if not value.isdigit():
        raise serializers.ValidationError("Phone number should contain only digits.")
    if len(value) != 10:
        raise serializers.ValidationError("Phone number must be exactly 10 digits.")
    return value
```

### 6.4 Inventory Module ([`inventory/services.py`](file:///c:/Users/PC/mini_erp/inventory/services.py))
Handles stock movement logic using database locks to prevent race conditions:
- **Transaction Safety**: The `record_stock_movement` function is wrapped in `@transaction.atomic`.
- **Row Locking**: It uses `select_for_update()` to lock the product row during stock changes, preventing concurrent writes from corrupting data.
- **Stock Depletion Check**: Validates that inventory levels do not drop below zero.

```python
@transaction.atomic
def record_stock_movement(product_id, quantity, transaction_type, reference_type, reference_id, user, remarks=''):
    if quantity <= 0:
        raise ValidationError("Quantity must be greater than zero.")

    product = Product.objects.select_for_update().get(id=product_id)
    opening_stock = product.current_stock

    if transaction_type == 'IN':
        closing_stock = opening_stock + quantity
    elif transaction_type == 'OUT':
        if quantity > opening_stock:
            raise ValidationError(f"Insufficient stock for {product.name}.")
        closing_stock = opening_stock - quantity
    ...
    product.current_stock = closing_stock
    product.save(update_fields=['current_stock', 'updated_at'])
```

### 6.5 Purchases & Sales Modules
These modules handle transactional changes and stock reconciliations:
- Adding a purchase line item calls `record_stock_movement(transaction_type="IN")`, adding the items to inventory and updating the invoice totals.
- Adding a sales invoice line item calls `record_stock_movement(transaction_type="OUT")`, deducting the items from inventory and checking stock availability.
- Updating or deleting line items recalculates stock levels. Product rows are locked during updates to prevent deadlocks:
  ```python
  product_ids = sorted([old_product_id, new_product_id])
  locked_products = Product.objects.select_for_update().filter(pk__in=product_ids)
  ```
- If a client updates item quantities or swaps products, stock variances are checked. If inventory levels are insufficient, the service raises a `ValueError` to roll back the transaction.

---

## 7. Database Schema & Data Models

### 7.1 Abstract Core Model
- **`AuditModel`** ([`core/models.py`](file:///c:/Users/PC/mini_erp/core/models.py)):
  - `is_active` (BooleanField, default=True)
  - `created_by` (ForeignKey to accounts.User, on_delete=SET_NULL, null=True, blank=True)
  - `updated_by` (ForeignKey to accounts.User, on_delete=SET_NULL, null=True, blank=True)
  - `created_at` (DateTimeField, auto_now_add=True)
  - `updated_at` (DateTimeField, auto_now=True)

### 7.2 Application Models
- **`User`** ([`accounts/models.py`](file:///c:/Users/PC/mini_erp/accounts/models.py)): Inherits `AbstractBaseUser` and `PermissionsMixin`. Includes `email` (unique, acts as the username field), `name`, `role` (`admin` or `staff`), `phone`, and `is_staff`.
- **`LoginAttempt`** ([`accounts/models.py`](file:///c:/Users/PC/mini_erp/accounts/models.py)): Tracks login attempts, including `email`, `user`, `is_success`, `ip_address`, and `attempted_at`.
- **`Category`** ([`catalog/models.py`](file:///c:/Users/PC/mini_erp/catalog/models.py)): Stores product categories, including `name` and `description`. Includes a unique constraint on names for active categories: `unique_active_category_name` where `is_active=True`.
- **`Unit`** ([`catalog/models.py`](file:///c:/Users/PC/mini_erp/catalog/models.py)): Stores units of measurement, including `name` and `symbol` (e.g., pcs, kg).
- **`Product`** ([`catalog/models.py`](file:///c:/Users/PC/mini_erp/catalog/models.py)): Stores product details, including `name`, `sku` (unique), `category`, `unit`, `purchase_price`, `selling_price`, `current_stock`, `reorder_level`, and `barcode`.
- **`Customer`** & **`Supplier`** ([`partners/models.py`](file:///c:/Users/PC/mini_erp/partners/models.py)): Inherits from `BasePartner`. Includes address details, `email`, `phone`, `gst_number` (unique), and a unique entity code (`customer_code` / `supplier_code`).
- **`StockTransaction`** ([`inventory/models.py`](file:///c:/Users/PC/mini_erp/inventory/models.py)): Logs inventory changes, including `product`, `transaction_type` (`IN`/`OUT`), `quantity`, `reference_type` (`purchase`/`sale`/`adjustment`), `reference_id`, `opening_stock`, and `closing_stock`.
- **`Purchase`** & **`PurchaseItem`** ([`purchases/models.py`](file:///c:/Users/PC/mini_erp/purchases/models.py)): Stores purchase orders and line items, linking products to suppliers. Subtotals and grand totals are calculated dynamically.
- **`Invoice`** & **`InvoiceItem`** ([`sales/models.py`](file:///c:/Users/PC/mini_erp/sales/models.py)): Stores sales invoices and line items, linking products to customers.

---

## 8. Exception Handling Strategy
DRF exceptions are formatted globally by the custom exception handler in [`core/exceptions.py`](file:///c:/Users/PC/mini_erp/core/exceptions.py). This handler intercepts exceptions and returns a standardized JSON structure:

```python
def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if response is not None:
        if response.status_code == 400:
            message = "Invalid request data."
        elif response.status_code == 401:
            message = "Authentication credentials are invalid or missing."
        elif response.status_code == 403:
            message = "You do not have permission to perform this action."
        elif response.status_code == 404:
            message = "The requested resource was not found."
        elif response.status_code == 405:
            message = "This HTTP method is not allowed."
        elif response.status_code == 429:
            message = "Too many requests. Please try again later."
        else:
            message = "An error occurred while processing your request."

        response.data = {
            "success": False,
            "message": message,
            "errors": response.data
        }

    return response
```

---

## 9. Security Design
- **JWT Authorization**: Enforces short-lived access tokens (1 hour) and refresh token rotation with blacklisting to prevent token reuse.
- **Brute-Force Protection**: Employs an IP-aware login tracker. If an email records 5 consecutive login failures within 15 minutes, it triggers a 15-minute account lockout.
- **CORS Constraints**: The backend rejects requests from unauthorized origins, restricting API access to trusted clients specified in `CORS_ALLOWED_ORIGINS`.
- **Database Concurrency Protection**: Uses `select_for_update()` to lock product rows during inventory updates, preventing race conditions and keeping stock values accurate.
- **Environment Isolation**: Django configuration options (e.g. `SECRET_KEY`, database credentials, SSL parameters) are decoupled using `python-decouple`.

---

## 10. Testing Suite
The codebase includes tests inside each module (e.g. `accounts/tests.py`, `catalog/tests.py`, `purchases/tests.py`, `sales/tests.py`):
- **Authentication Tests**: Verifies signups, logins, rate limits, and brute force lockouts.
- **Catalog Tests**: Verifies product creation, user-level data isolation, and soft delete actions.
- **Inventory/Transaction Tests**: Verifies transaction flows, row locking, stock updates, and validation handling (such as insufficient stock errors).
- **Run Command**:
  ```powershell
  python manage.py test
  ```

---

## 11. Known Code Gaps & Recommendations

### 11.1 Missing Audit Trail Logs on Update and Delete Actions
- **Issue**: Adding a new line item to a sales invoice or purchase order correctly logs a `StockTransaction` via `record_stock_movement`. However, updating or deleting line items modifies the `Product.current_stock` value directly in the database without logging the change. This leaves gaps in the inventory audit history.
- **Recommendation**: Update the update and delete logic in the service layers ([`purchases/services.py`](file:///c:/Users/PC/mini_erp/purchases/services.py) and [`sales/services.py`](file:///c:/Users/PC/mini_erp/sales/services.py)) to record these stock adjustments.

### 11.2 Inconsistent Pagination Schemas
- **Issue**: The catalog module uses DRF's standard `PageNumberPagination`, while partners, sales, and purchases modules manually manage pagination using Django's native `Paginator`. This results in two different paginated response formats, which can complicate frontend integrations.
- **Recommendation**: Create a custom DRF pagination class and apply it across all endpoints.

### 11.3 Missing API Versioning
- **Issue**: API endpoints are registered directly under `/api/` without a version prefix (e.g. `/api/v1/`), making future API updates more difficult to manage.
- **Recommendation**: Group current views under a `/v1/` routing module.

### 11.4 Missing Role-Based Permissions enforcement
- **Issue**: The User model defines `role` choices (`admin` and `staff`), but views only check if a user is authenticated. Staff users currently have the same access permissions as admins.
- **Recommendation**: Create permission classes (e.g., `IsAdminUserOrReadOnly`) and apply them to administrative endpoints.
