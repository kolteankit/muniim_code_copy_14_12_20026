from rest_framework import serializers
from .models import Business, BusinessMember, Location


class BusinessSerializer(serializers.ModelSerializer):
    owner_email = serializers.EmailField(source="owner.email", read_only=True)
    owner_name = serializers.CharField(source="owner.name", read_only=True)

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
