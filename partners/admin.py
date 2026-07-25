from django.contrib import admin

# Register your models here.

from .models import Customer, Supplier


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = (
        "customer_code",
        "name",
        "email",
        "phone",
        "city",
        "is_active",
    )

    search_fields = (
        "customer_code",
        "name",
        "email",
        "phone",
    )

    list_filter = (
        "city",
        "state",
        "is_active",
    )


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = (
        "supplier_code",
        "name",
        "email",
        "phone",
        "city",
        "is_active",
    )

    search_fields = (
        "supplier_code",
        "name",
        "email",
        "phone",
    )

    list_filter = (
        "city",
        "state",
        "is_active",
    )
