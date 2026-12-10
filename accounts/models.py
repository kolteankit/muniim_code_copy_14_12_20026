import uuid
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin


class UserManager(BaseUserManager):
    @classmethod
    def normalize_email(cls, email):
        return (email or "").strip().lower()

    def create_user(self, email, name, password=None, role='staff', **extra_fields):
        normalized_email = self.normalize_email(email)
        if not normalized_email:
            raise ValueError('Email is required')
        user = self.model(email=normalized_email, name=name, role=role, **extra_fields)
        user.set_password(password)   # handles hashing (PBKDF2) automatically
        user.save(using=self._db)
        return user

    def create_superuser(self, email, name, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        user = self.create_user(email, name, password, role='admin', **extra_fields)
        return user


class User(AbstractBaseUser, PermissionsMixin):
    ROLE_CHOICES = (('admin', 'Admin'), ('staff', 'Staff'))

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='staff')
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    phone = models.CharField(max_length=15, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['name']

    def save(self, *args, **kwargs):
        update_fields = kwargs.get('update_fields')
        if self.email and (update_fields is None or 'email' in update_fields):
            self.email = UserManager.normalize_email(self.email)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email


class LoginAttempt(models.Model):
    email = models.EmailField()
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='login_attempts')
    is_success = models.BooleanField()
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    attempted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        status = "SUCCESS" if self.is_success else "FAILED"
        return f"{self.email} - {status} @ {self.attempted_at}"


class PasswordResetOTP(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='password_reset_otps')
    otp_hash = models.CharField(max_length=128)
    reset_token = models.CharField(max_length=64, blank=True, null=True, db_index=True)
    is_verified = models.BooleanField(default=False)
    is_used = models.BooleanField(default=False)
    attempts = models.PositiveSmallIntegerField(default=0)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['reset_token']),
        ]

    def set_otp(self, raw_otp: str):
        from django.contrib.auth.hashers import make_password
        self.otp_hash = make_password(raw_otp)

    def check_otp(self, raw_otp: str) -> bool:
        from django.contrib.auth.hashers import check_password
        return check_password(raw_otp, self.otp_hash)

    def is_expired(self) -> bool:
        from django.utils import timezone
        return timezone.now() > self.expires_at

    def __str__(self):
        return f"OTP for {self.user.email} (verified={self.is_verified}, used={self.is_used})"
