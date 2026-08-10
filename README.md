# muniim-backened
Muniim backened is a modern, user-friendly web application for accounting, billing, and business management, built to simplify daily financial operations for businesses.

# Mini ERP Backend

## Setup
1. python -m venv venv && venv\Scripts\activate  (Windows)
2. pip install -r requirements.txt
3. Copy .env.example → .env, fill DB credentials
4. python manage.py migrate
5. python manage.py createsuperuser
6. python manage.py runserver

## API Docs
Swagger: http://127.0.0.1:8000/api/docs/

## Tests
python manage.py test

## Modules
- accounts, catalog, inventory — Vanshika
- partners, purchases, sales, reports — Ankit