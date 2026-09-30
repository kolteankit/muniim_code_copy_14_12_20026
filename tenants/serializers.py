import logging
import cloudinary.uploader
from PIL import Image as PILImage
from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from .models import Business, BusinessMember, Location

logger = logging.getLogger(__name__)


def validate_logo_image(image_file):
    if not image_file:
        return image_file

    if hasattr(image_file, "size") and image_file.size > 2 * 1024 * 1024:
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


def handle_business_media_uploads(business, logo_file=None, qr_file=None, clear_logo=False, clear_qr=False):
    """
    Upload optional logo and QR files to Cloudinary for a business,
    falling back to local storage if Cloudinary upload fails or is not configured.
    """
    updated_fields = []
    if clear_logo:
        if business.logo:
            try:
                business.logo.delete(save=False)
            except Exception:
                pass
        business.logo = None
        business.logo_url = None
        updated_fields.extend(["logo", "logo_url"])
    elif logo_file:
        try:
            upload_result = cloudinary.uploader.upload(
                logo_file,
                folder=f"businesses/{business.id}",
                public_id="logo",
                overwrite=True,
                resource_type="image",
            )
            secure_url = upload_result.get("secure_url") or upload_result.get("url")
            if secure_url:
                business.logo_url = secure_url
                business.logo = None
                updated_fields.extend(["logo", "logo_url"])
        except Exception as e:
            logger.exception("Failed to upload logo to Cloudinary for business %s: %s", business.id, e)
            business.logo = logo_file
            updated_fields.append("logo")

    if clear_qr:
        if business.qr_code:
            try:
                business.qr_code.delete(save=False)
            except Exception:
                pass
        business.qr_code = None
        business.qr_code_url = None
        updated_fields.extend(["qr_code", "qr_code_url"])
    elif qr_file:
        try:
            upload_result = cloudinary.uploader.upload(
                qr_file,
                folder=f"businesses/{business.id}",
                public_id="qr_code",
                overwrite=True,
                resource_type="image",
            )
            secure_url = upload_result.get("secure_url") or upload_result.get("url")
            if secure_url:
                business.qr_code_url = secure_url
                business.qr_code = None
                updated_fields.extend(["qr_code", "qr_code_url"])
        except Exception as e:
            logger.exception("Failed to upload QR code to Cloudinary for business %s: %s", business.id, e)
            business.qr_code = qr_file
            updated_fields.append("qr_code")

    if updated_fields:
        business.save(update_fields=list(set(updated_fields)))


class BusinessSerializer(serializers.ModelSerializer):
    owner_email = serializers.EmailField(source="owner.email", read_only=True)
    owner_name = serializers.CharField(source="owner.name", read_only=True)
    logo_url = serializers.SerializerMethodField()
    qr_code_url = serializers.SerializerMethodField()
    logo = serializers.ImageField(required=False, allow_null=True)
    qr_code = serializers.ImageField(required=False, allow_null=True)

    class Meta:
        model = Business
        fields = "__all__"
        read_only_fields = [
            "id",
            "owner",
            "is_active",
            "logo_url",
            "qr_code_url",
            "created_at",
            "updated_at",
        ]

    @extend_schema_field(serializers.URLField(allow_null=True))
    def get_logo_url(self, obj):
        if obj.logo_url:
            return obj.logo_url
        if obj.logo and hasattr(obj.logo, "url"):
            request = self.context.get("request")
            if request:
                return request.build_absolute_uri(obj.logo.url)
            return obj.logo.url
        return None

    @extend_schema_field(serializers.URLField(allow_null=True))
    def get_qr_code_url(self, obj):
        if obj.qr_code_url:
            return obj.qr_code_url
        if obj.qr_code and hasattr(obj.qr_code, "url"):
            request = self.context.get("request")
            if request:
                return request.build_absolute_uri(obj.qr_code.url)
            return obj.qr_code.url
        return None

    def validate_logo(self, value):
        if value:
            validate_logo_image(value)
        return value

    def validate_qr_code(self, value):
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
            attrs["industry_type"] = self.instance.industry_type
        return super().validate(attrs)

    def to_internal_value(self, data):
        if hasattr(data, "dict"):
            data = data.dict()
        elif isinstance(data, dict):
            data = data.copy()

        # Normalize string "null", "none", "", "string" for logo and qr_code
        for field in ["logo", "qr_code"]:
            val = data.get(field)
            if isinstance(val, str) and val.strip().lower() in ["null", "none", "", "string"]:
                data[field] = None

        if "features" in data and (
            data["features"] == ""
            or (isinstance(data["features"], str) and data["features"].strip().lower() in ["", "string", "null", "none", "{}"])
        ):
            data["features"] = {}

        return super().to_internal_value(data)

    def create(self, validated_data):
        logo_file = validated_data.pop("logo", None)
        qr_file = validated_data.pop("qr_code", None)
        business = super().create(validated_data)
        handle_business_media_uploads(business, logo_file=logo_file, qr_file=qr_file)
        return business

    def update(self, instance, validated_data):
        has_logo = "logo" in validated_data
        has_qr = "qr_code" in validated_data
        logo_file = validated_data.pop("logo", None) if has_logo else None
        qr_file = validated_data.pop("qr_code", None) if has_qr else None
        business = super().update(instance, validated_data)
        if has_logo or has_qr:
            handle_business_media_uploads(
                business,
                logo_file=logo_file,
                qr_file=qr_file,
                clear_logo=(has_logo and logo_file is None),
                clear_qr=(has_qr and qr_file is None),
            )
        return business


class BusinessProfileSerializer(serializers.ModelSerializer):
    owner_email = serializers.EmailField(source="owner.email", read_only=True)
    owner_name = serializers.CharField(source="owner.name", read_only=True)
    logo_url = serializers.SerializerMethodField()
    qr_code_url = serializers.SerializerMethodField()
    logo = serializers.ImageField(required=False, allow_null=True)
    qr_code = serializers.ImageField(required=False, allow_null=True)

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
            "qr_code",
            "qr_code_url",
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
            "qr_code_url",
            "created_at",
            "updated_at",
        ]

    def validate_industry_type(self, value):
        if self.instance and self.instance.pk:
            if self.instance.industry_type != value:
                raise serializers.ValidationError("Industry type cannot be updated once a business is created.")
        return value

    @extend_schema_field(serializers.URLField(allow_null=True))
    def get_logo_url(self, obj):
        if obj.logo_url:
            return obj.logo_url
        if obj.logo and hasattr(obj.logo, "url"):
            request = self.context.get("request")
            if request:
                return request.build_absolute_uri(obj.logo.url)
            return obj.logo.url
        return None

    @extend_schema_field(serializers.URLField(allow_null=True))
    def get_qr_code_url(self, obj):
        if obj.qr_code_url:
            return obj.qr_code_url
        if obj.qr_code and hasattr(obj.qr_code, "url"):
            request = self.context.get("request")
            if request:
                return request.build_absolute_uri(obj.qr_code.url)
            return obj.qr_code.url
        return None

    def validate_logo(self, value):
        if value:
            validate_logo_image(value)
        return value

    def validate_qr_code(self, value):
        if value:
            validate_logo_image(value)
        return value

    def to_internal_value(self, data):
        if hasattr(data, "dict"):
            data = data.dict()
        elif isinstance(data, dict):
            data = data.copy()

        # Normalize string "null", "none", "", "string" for logo and qr_code
        for field in ["logo", "qr_code"]:
            val = data.get(field)
            if isinstance(val, str) and val.strip().lower() in ["null", "none", "", "string"]:
                data[field] = None

        if "features" in data and (
            data["features"] == ""
            or (isinstance(data["features"], str) and data["features"].strip().lower() in ["", "string", "null", "none", "{}"])
        ):
            data["features"] = {}

        return super().to_internal_value(data)

    def update(self, instance, validated_data):
        has_logo = "logo" in validated_data
        has_qr = "qr_code" in validated_data
        logo_file = validated_data.pop("logo", None) if has_logo else None
        qr_file = validated_data.pop("qr_code", None) if has_qr else None
        business = super().update(instance, validated_data)
        if has_logo or has_qr:
            handle_business_media_uploads(
                business,
                logo_file=logo_file,
                qr_file=qr_file,
                clear_logo=(has_logo and logo_file is None),
                clear_qr=(has_qr and qr_file is None),
            )
        return business


class BusinessLogoUploadSerializer(serializers.Serializer):
    logo = serializers.ImageField(required=True)

    def validate_logo(self, value):
        return validate_logo_image(value)


class BusinessQRUploadSerializer(serializers.Serializer):
    qr_code = serializers.ImageField(required=True)

    def validate_qr_code(self, value):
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
