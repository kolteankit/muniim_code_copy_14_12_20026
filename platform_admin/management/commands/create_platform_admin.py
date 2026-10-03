"""
Management command to create or reset PlatformAdmin credentials for testing and administration.
Usage:
    python manage.py create_platform_admin
    python manage.py create_platform_admin --email admin@muniim.internal --password MyPass123! --role PLATFORM_OWNER --name "Super Admin"
"""

from django.core.management.base import BaseCommand
from platform_admin.models import PlatformAdmin, PlatformRole
from platform_admin.services.mfa import MFAService


class Command(BaseCommand):
    help = "Creates or resets a PlatformAdmin account for Super Admin testing"

    def add_arguments(self, parser):
        parser.add_argument("--email", type=str, default="owner@muniim.internal", help="Admin email address")
        parser.add_argument("--password", type=str, default="AdminSecurePassword123!", help="Admin password")
        parser.add_argument("--name", type=str, default="Platform Owner", help="Full name")
        parser.add_argument("--role", type=str, default="PLATFORM_OWNER", choices=[c.value for c in PlatformRole], help="Platform role")
        parser.add_argument("--mfa", action="store_true", help="Enable MFA for this account")

    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        password = options["password"]
        full_name = options["name"]
        role_val = options["role"]
        mfa_enabled = options["mfa"]

        admin, created = PlatformAdmin.objects.get_or_create(
            email=email,
            defaults={
                "full_name": full_name,
                "role": role_val,
                "is_active": True,
                "mfa_enabled": mfa_enabled,
            }
        )

        admin.full_name = full_name
        admin.role = role_val
        admin.is_active = True
        admin.mfa_enabled = mfa_enabled
        if mfa_enabled and not admin.mfa_secret:
            admin.mfa_secret = MFAService.generate_secret()
        admin.failed_login_count = 0
        admin.locked_until = None
        admin.set_password(password)
        admin.save()

        action = "Created new" if created else "Updated existing"
        self.stdout.write(self.style.SUCCESS(f"[SUCCESS] {action} Platform Admin:"))
        self.stdout.write(self.style.SUCCESS(f"   Email:    {email}"))
        self.stdout.write(self.style.SUCCESS(f"   Password: {password}"))
        self.stdout.write(self.style.SUCCESS(f"   Role:     {role_val}"))
        self.stdout.write(self.style.SUCCESS(f"   MFA:      {'Enabled' if mfa_enabled else 'Disabled'}"))
        if mfa_enabled and admin.mfa_secret:
            uri = MFAService.get_provisioning_uri(admin.mfa_secret, email)
            self.stdout.write(self.style.SUCCESS(f"   Secret:   {admin.mfa_secret}"))
            self.stdout.write(self.style.SUCCESS(f"   OTP URI:  {uri}"))

