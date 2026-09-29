from PIL import Image as PILImage
from rest_framework import serializers
from .models import Business, BusinessMember, Location


def validate_logo_image(image_file):
    if image_file.size > 2 * 1024 * 1024:
        raise serializers.ValidationError("Logo file size cannot exceed 2MB.")

    try:
        image = PILImage.open(image_file)
        image_format = image.format
        if image_format not in ["JPEG", "PNG", "WEBP"]:
            raise serializers.ValidationError("Unsupported image format. Allowed formats: PNG, JPEG, WEBP.")
    except serializers.ValidationError:
        raise
    except Exception:
        raise serializers.ValidationError("Invalid or corrupted image file.")

    # Reset file pointer after verify
    if hasattr(image_file, "seek"):
        image_file.seek(0)

    return image_file


class BusinessSerializer(serializers.ModelSerializer):
    owner_email = serializers.EmailField(source="owner.email", read_only=True)
    owner_name = serializers.CharField(source="owner.name", read_only=True)
    logo_url = serializers.SerializerMethodField()

    class Meta:
        model = Business
        fields = "__all__"
        read_only_fields = [
            "id",
            "owner",
            "is_active",
            "created_at",
            "updated_at",
        ]

    def get_logo_url(self, obj):
        if obj.logo_url:
            return obj.logo_url
        if obj.logo and hasattr(obj.logo, "url"):
            return obj.logo.url
        return None

    def validate_logo(self, value):
        if value:
            validate_logo_image(value)
        return value

    def validate_industry_type(self, value):
        if self.instance and self.instance.pk:
            if self.instance.industry_type != value:
                raise serializers.ValidationError("Industry type cannot be updated once a business is created.")
        return value

    def validate(self, attrs):
        if self.instance and self.instance.pk:
            if "industry_type" in attrs and attrs["industry_type"] != self.instance.industry_type:
                raise serializers.ValidationError(
                    {"industry_type": "Industry type cannot be updated once a business is created."}
                )
            # Ensure the existing industry_type is preserved on update even if omitted in full PUT
            attrs["industry_type"] = self.instance.industry_type
        return super().validate(attrs)


class BusinessProfileSerializer(serializers.ModelSerializer):
    owner_email = serializers.EmailField(source="owner.email", read_only=True)
    owner_name = serializers.CharField(source="owner.name", read_only=True)
    logo_url = serializers.SerializerMethodField()

    class Meta:
        model = Business
        fields = [
            "id",
            "name",
            "industry_type",
            "features",
            "phone",
            "email",
            "website",
            "address_line1",
            "address_line2",
            "city",
            "state",
            "pincode",
            "gstin",
            "logo",
            "logo_url",
            "currency",
            "timezone",
            "owner_email",
            "owner_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "industry_type",
            "owner_email",
            "owner_name",
            "logo_url",
            "created_at",
            "updated_at",
        ]

    def validate_industry_type(self, value):
        if self.instance and self.instance.pk:
            if self.instance.industry_type != value:
                raise serializers.ValidationError("Industry type cannot be updated once a business is created.")
        return value

    def get_logo_url(self, obj):
        if obj.logo_url:
            return obj.logo_url
        if obj.logo and hasattr(obj.logo, "url"):
            return obj.logo.url
        return None

    def validate_logo(self, value):
        if value:
            validate_logo_image(value)
        return value


class BusinessLogoUploadSerializer(serializers.Serializer):
    logo = serializers.ImageField(required=True)

    def validate_logo(self, value):
        return validate_logo_image(value)



class BusinessMemberSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True)
    user_name = serializers.CharField(source="user.name", read_only=True)

    class Meta:
        model = BusinessMember
        fields = [
            "id",
            "business",
            "user",
            "user_email",
            "user_name",
            "role",
            "is_active",
            "joined_at",
        ]
        read_only_fields = [
            "id",
            "business",
            "joined_at",
        ]

    def validate(self, attrs):
        request = self.context.get("request")
        user = attrs.get("user")
        business_id = getattr(request, "business_id", None) if request else None
        if not self.instance and business_id and user:
            if BusinessMember.objects.filter(business_id=business_id, user=user).exists():
                raise serializers.ValidationError({"user": "User is already a member of this business."})
        return attrs


class LocationSerializer(serializers.ModelSerializer):
    business_name = serializers.CharField(source="business.name", read_only=True)

    class Meta:
        model = Location
        fields = "__all__"
        read_only_fields = [
            "id",
            "business",
            "is_active",
            "created_at",
            "updated_at",
        ]
