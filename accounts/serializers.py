from rest_framework import serializers
from .models import User, UserManager


def normalize_email_value(value):
    return UserManager.normalize_email(value)


class RegisterSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(write_only=True, min_length=6)

    class Meta:
        model = User
        fields = ['id', 'name', 'email', 'password']

    def validate_email(self, value):
        normalized = normalize_email_value(value)
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return normalized

    def create(self, validated_data):
        user = User.objects.create_user(
            email=validated_data['email'],
            name=validated_data['name'],
            password=validated_data['password'],
            role='staff'
        )
        return user


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'name', 'email', 'phone', 'role', 'is_active', 'created_at']
        read_only_fields = ['id', 'email', 'phone', 'role', 'is_active', 'created_at']


class UserProfileUpdateSerializer(serializers.ModelSerializer):
    name = serializers.CharField(required=False, max_length=100)
    phone = serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=15)
    email = serializers.EmailField(required=False)

    class Meta:
        model = User
        fields = ['name', 'phone', 'email']

    def validate_email(self, value):
        normalized = normalize_email_value(value)
        user = self.instance
        if User.objects.filter(email__iexact=normalized).exclude(pk=user.pk).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return normalized

    def validate_name(self, value):
        name = value.strip()
        if not name:
            raise serializers.ValidationError("Name cannot be empty.")
        return name


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, required=True, help_text="Current account password")
    new_password = serializers.CharField(write_only=True, required=True, min_length=6, help_text="New password (minimum 6 characters)")
    confirm_password = serializers.CharField(write_only=True, required=True, help_text="Confirm new password")

    def validate(self, attrs):
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError({"confirm_password": "New passwords do not match."})
        return attrs


class ProfileBusinessContextSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    industry_type = serializers.CharField()
    member_role = serializers.CharField()
    phone = serializers.CharField(allow_null=True, required=False)
    email = serializers.EmailField(allow_null=True, required=False)
    gstin = serializers.CharField(allow_null=True, required=False)
    city = serializers.CharField(allow_null=True, required=False)
    state = serializers.CharField(allow_null=True, required=False)
    logo_url = serializers.CharField(allow_null=True, required=False)
    qr_code_url = serializers.CharField(allow_null=True, required=False)


class ProfileDataSerializer(serializers.Serializer):
    user = UserSerializer()
    business = ProfileBusinessContextSerializer(allow_null=True)


class ProfileResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField(default=True)
    message = serializers.CharField(default="Profile retrieved successfully")
    data = ProfileDataSerializer()


class ChangePasswordResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField(default=True)
    message = serializers.CharField(default="Password changed successfully")



class LoginRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(help_text="User email address")
    password = serializers.CharField(write_only=True, help_text="User password")


class LoginUserDataSerializer(serializers.Serializer):
    user = UserSerializer()


class LoginResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField(default=True)
    message = serializers.CharField(default="Login successful")
    data = LoginUserDataSerializer()


class RefreshResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField(default=True)
    message = serializers.CharField(default="Token refreshed successfully")


class LogoutResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField(default=True)
    message = serializers.CharField(default="Logout successful.")


class EmptySerializer(serializers.Serializer):
    pass


class ForgotPasswordSendOTPSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True, help_text="Registered account email address")

    def validate_email(self, value):
        return normalize_email_value(value)


class ForgotPasswordSendOTPResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField(default=True)
    message = serializers.CharField(default="If an active account exists with this email, a 6-digit verification code has been sent.")


class ForgotPasswordVerifyOTPSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True, help_text="Registered account email address")
    otp = serializers.CharField(required=True, min_length=6, max_length=6, help_text="6-digit numeric verification code")

    def validate_email(self, value):
        return normalize_email_value(value)

    def validate_otp(self, value):
        cleaned = value.strip()
        if not cleaned.isdigit() or len(cleaned) != 6:
            raise serializers.ValidationError("Verification code must be exactly 6 numeric digits.")
        return cleaned


class ForgotPasswordVerifyOTPResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField(default=True)
    message = serializers.CharField(default="Verification code verified successfully.")
    reset_token = serializers.CharField(help_text="Single-use token valid for 10 minutes to reset your password")


class ForgotPasswordResetSerializer(serializers.Serializer):
    reset_token = serializers.CharField(required=True, max_length=64, help_text="Valid reset token obtained from OTP verification")
    new_password = serializers.CharField(write_only=True, required=True, min_length=6, help_text="New password")
    confirm_password = serializers.CharField(write_only=True, required=True, help_text="Confirm new password")

    def validate(self, attrs):
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "New passwords do not match."})
        return attrs


class ForgotPasswordResetResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField(default=True)
    message = serializers.CharField(default="Password has been reset successfully. Please log in with your new password.")
