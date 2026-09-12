# Mini ERP Backend

`mini_erp` is a modular Django and Django REST Framework backend for multi-business retail and pharmacy operations. It provides JWT authentication, business memberships, catalog and partner management, location-based stock balances, purchase and sales workflows, pharmacy records, PDF documents, and business-scoped reports.

## Run locally

1. Create and activate a virtual environment: `python -m venv venv` and `venv\Scripts\activate`.
2. Install `requirements.txt`.
3. Configure `SECRET_KEY` and either `DATABASE_URL` or `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT`.
4. Run `python manage.py migrate`.
5. Create an administrator with `python manage.py createsuperuser`.
6. Start the server with `python manage.py runserver`.

The configured database backend is PostgreSQL. There is no SQLite fallback in `config/settings.py`.

## API documentation

- Swagger UI: `http://127.0.0.1:8000/api/docs/`
- OpenAPI schema: `http://127.0.0.1:8000/api/schema/`
- Admin: `http://127.0.0.1:8000/admin/`

Authenticated business-scoped endpoints require `Authorization: Bearer <access_token>` and `X-Business-Id: <business_uuid>`. Pharmacy endpoints additionally require a business whose `industry_type` is `PHARMACY`.

## Tests

Run `python manage.py test` from the project environment. Tests cover accounts, tenants, catalog, partners, inventory, purchases, sales, reports, pharmacy, and core isolation behavior.

## Documentation

- [CODE_DOCUMENTATION.md](CODE_DOCUMENTATION.md)
- [DATABASE_DOCUMENTATION.md](DATABASE_DOCUMENTATION.md)
- [BACKEND_FLOW_DOCUMENTATION.md](BACKEND_FLOW_DOCUMENTATION.md)
- [API_REFERENCE_DOCUMENT.md](API_REFERENCE_DOCUMENT.md)
- [API_TESTING_GUIDE.md](API_TESTING_GUIDE.md)