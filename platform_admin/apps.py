from django.apps import AppConfig


class PlatformAdminConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'platform_admin'
    verbose_name = 'Muniim Platform Control Center'

    def ready(self):
        try:
            import platform_admin.authentication  # noqa: F401
        except Exception:
            pass
