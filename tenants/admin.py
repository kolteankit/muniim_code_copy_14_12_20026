from django.contrib import admin
from .models import Business, BusinessMember, Location


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "industry_type", "owner", "city", "state", "is_active", "created_at")
    list_filter = ("industry_type", "is_active", "state")
    search_fields = ("name", "email", "phone", "gstin", "owner__email", "owner__name")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(BusinessMember)
class BusinessMemberAdmin(admin.ModelAdmin):
    list_display = ("id", "business", "user", "role", "is_active", "joined_at")
    list_filter = ("role", "is_active", "business")
    search_fields = ("business__name", "user__email", "user__name")
    readonly_fields = ("id", "joined_at")


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "type", "business", "city", "state", "is_default", "is_active", "created_at")
    list_filter = ("type", "is_default", "is_active", "business")
    search_fields = ("name", "business__name", "city", "state", "pincode")
    readonly_fields = ("id", "created_at", "updated_at")
