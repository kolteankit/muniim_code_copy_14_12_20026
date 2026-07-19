from django.contrib import admin

# Register your models here.

from .models import User, LoginAttempt

@admin.register(LoginAttempt)
class LoginAttemptAdmin(admin.ModelAdmin):
    list_display = ['id', 'email', 'is_success', 'ip_address', 'attempted_at']
    list_filter = ['is_success']