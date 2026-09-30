from rest_framework import serializers
from .models import User


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)

    class Meta:
        model = User
        fields = ['id', 'name', 'email', 'password']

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
        normalized = value.strip().lower()
        user = self.instance
        if User.objects.filter(email=normalized).exclude(pk=user.pk).exists():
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