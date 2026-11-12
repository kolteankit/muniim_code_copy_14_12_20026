"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),

    # Authentication
    path("api/auth/", include("accounts.urls")),

    # Tenants / Multi-Business
    path("api/tenants/", include("tenants.urls")),

    # Catalog
    path("api/catalog/", include("catalog.urls")),

    # Inventory
    path("api/inventory/", include("inventory.urls")),

    # Partners
    path("api/", include("partners.urls")),

    # Purchases
    path("api/", include("purchases.urls")),

    # Sales
    path("api/", include("sales.urls")),

    # Reports
    path("api/reports/", include("reports.urls")),

    # Pharmacy
    path("api/pharmacy/", include("pharmacy.urls")),

    # Billing & Subscriptions
    path("api/billing/", include("subscriptions.urls")),

    # Platform Control Center (Super Admin)
    path("api/platform-admin/", include("platform_admin.urls")),

    # Swagger
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]

from django.conf import settings
from django.conf.urls.static import static

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)