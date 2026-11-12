import logging
import cloudinary.uploader
from django.db import transaction
from rest_framework import generics, viewsets, status
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, extend_schema_view, OpenApiResponse, OpenApiExample

from core.permissions import IsBusinessMember
from subscriptions.guards import SubscriptionGuard
from .models import Business, BusinessMember, Location, MemberRole, LocationType
from .serializers import (
    BusinessSerializer,
    BusinessProfileSerializer,
    BusinessLogoUploadSerializer,
    BusinessQRUploadSerializer,
    BusinessMemberSerializer,
    LocationSerializer,
)
from .permissions import IsBusinessOwner

logger = logging.getLogger(__name__)


@extend_schema(tags=["Tenants / Businesses"])
class MyBusinessesView(generics.ListAPIView):
    """
    List all active businesses where the current authenticated user has an active membership.
    Does NOT require the X-Business-Id header.
    """
    serializer_class = BusinessSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if not self.request.user or not self.request.user.is_authenticated:
            return Business.objects.none()

        return Business.objects.filter(
            is_active=True,
            members__user=self.request.user,
            members__is_active=True,
        ).distinct()


@extend_schema_view(
    list=extend_schema(tags=["Tenants / Businesses"]),
    create=extend_schema(
        tags=["Tenants / Businesses"],
        request={"application/json": BusinessSerializer},
        examples=[
            OpenApiExample(
                "Create Business JSON",
                value={
                    "name": "Kirana store",
                    "industry_type": "GENERAL_RETAIL",
                    "features": "",
                    "phone": "",
                    "email": "",
                    "website": "",
                    "address_line1": "",
                    "address_line2": "",
                    "city": "",
                    "state": "",
                    "pincode": "",
                    "gstin": "",
                    "logo": "null",
                    "qr_code": "null",
                    "currency": "Rupees",
                    "timezone": "India Standard Time",
                },
                request_only=True,
            )
        ],
    ),
    retrieve=extend_schema(tags=["Tenants / Businesses"]),
    update=extend_schema(
        tags=["Tenants / Businesses"],
        request={"application/json": BusinessSerializer},
    ),
    partial_update=extend_schema(
        tags=["Tenants / Businesses"],
        request={"application/json": BusinessSerializer},
    ),
    destroy=extend_schema(
        tags=["Tenants / Businesses"],
        responses={
            403: OpenApiResponse(description="Businesses cannot be deleted by users."),
        },
    ),
)
class BusinessViewSet(viewsets.ModelViewSet):
    """
    CRUD ViewSet for Businesses (Deletion disabled).
    - list: businesses where user is an active member
    - create: creates business with user as owner, owner membership, and default location
    - retrieve: restricted to members of the business
    - update/partial_update: restricted to owner of the business
    - destroy: disallowed for all users
    """
    serializer_class = BusinessSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_permissions(self):
        if self.action in ["update", "partial_update"]:
            return [IsAuthenticated(), IsBusinessOwner()]
        return [IsAuthenticated()]

    def get_queryset(self):
        if not self.request.user or not self.request.user.is_authenticated:
            return Business.objects.none()

        return Business.objects.filter(
            is_active=True,
            members__user=self.request.user,
            members__is_active=True,
        ).distinct()

    def perform_create(self, serializer):
        SubscriptionGuard.check_business_limit(self.request.user)
        with transaction.atomic():
            business = serializer.save(
                owner=self.request.user,
                is_active=True,
            )
            BusinessMember.objects.create(
                business=business,
                user=self.request.user,
                role=MemberRole.OWNER,
                is_active=True,
            )
            Location.objects.create(
                business=business,
                name="Main Store",
                type=LocationType.STORE,
                is_default=True,
                is_active=True,
            )
            SubscriptionGuard.get_or_create_default_subscription(business)

    def destroy(self, request, *args, **kwargs):
        return Response(
            {
                "success": False,
                "message": "Businesses cannot be deleted by users. Please contact system support.",
            },
            status=status.HTTP_403_FORBIDDEN,
        )


@extend_schema_view(
    list=extend_schema(tags=["Tenants / Members"]),
    create=extend_schema(tags=["Tenants / Members"]),
    retrieve=extend_schema(tags=["Tenants / Members"]),
    update=extend_schema(tags=["Tenants / Members"]),
    partial_update=extend_schema(tags=["Tenants / Members"]),
    destroy=extend_schema(tags=["Tenants / Members"]),
)
class BusinessMemberViewSet(viewsets.ModelViewSet):
    """
    CRUD API for Business Members scoped to request.business_id.
    - List/Retrieve: Members of the business.
    - Create/Update/Delete: Restricted to business OWNER.
    """
    serializer_class = BusinessMemberSerializer

    def get_permissions(self):
        if self.action in ["create", "update", "partial_update", "destroy"]:
            return [IsAuthenticated(), IsBusinessOwner()]
        return [IsAuthenticated(), IsBusinessMember()]

    def get_queryset(self):
        business_id = getattr(self.request, "business_id", None)
        if not business_id or not self.request.user.is_authenticated:
            return BusinessMember.objects.none()

        qs = BusinessMember.objects.filter(business_id=business_id)
        if self.action == "list":
            qs = qs.filter(is_active=True)
        return qs.select_related("user")

    def perform_create(self, serializer):
        SubscriptionGuard.check_staff_limit(self.request.business_id)
        serializer.save(
            business_id=self.request.business_id,
            is_active=True,
        )

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])


@extend_schema_view(
    list=extend_schema(tags=["Tenants / Locations"]),
    create=extend_schema(tags=["Tenants / Locations"]),
    retrieve=extend_schema(tags=["Tenants / Locations"]),
    update=extend_schema(tags=["Tenants / Locations"]),
    partial_update=extend_schema(tags=["Tenants / Locations"]),
    destroy=extend_schema(tags=["Tenants / Locations"]),
)
class LocationViewSet(viewsets.ModelViewSet):
    """
    CRUD API for Locations scoped strictly to request.business_id.
    - List/Retrieve: Only returns locations for request.business_id.
    - Create: Assigns business from request.business_id.
    - Delete: Soft-deletes location by setting is_active = False.
    """
    serializer_class = LocationSerializer
    permission_classes = [IsAuthenticated, IsBusinessMember]

    def get_queryset(self):
        business_id = getattr(self.request, "business_id", None)
        if not business_id or not self.request.user.is_authenticated:
            return Location.objects.none()

        return Location.objects.filter(
            business_id=business_id,
            is_active=True,
        )

    def perform_create(self, serializer):
        SubscriptionGuard.check_branch_limit(self.request.business_id)
        serializer.save(
            business_id=self.request.business_id,
            is_active=True,
        )

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])


@extend_schema(tags=["Tenants / Business Profile"])
class BusinessProfileAPIView(APIView):
    """
    Business Profile API scoped to request.business_id.
    - GET: Retrieve company profile, contact details, address, and logo URL. (Members can view)
    - PATCH: Update company profile information. (Owner only)
    """
    serializer_class = BusinessProfileSerializer
    permission_classes = [IsAuthenticated, IsBusinessMember]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    @extend_schema(
        responses={200: BusinessProfileSerializer},
    )
    def get(self, request):
        business_id = getattr(request, "business_id", None)
        business = Business.objects.filter(id=business_id, is_active=True).first()
        if not business:
            return Response(
                {"success": False, "message": "Business not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = BusinessProfileSerializer(business, context={"request": request})
        return Response(
            {
                "success": True,
                "message": "Business profile retrieved successfully",
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        request={"application/json": BusinessProfileSerializer},
        examples=[
            OpenApiExample(
                "Update Business Profile JSON",
                value={
                    "name": "Kirana store",
                    "features": "",
                    "phone": "",
                    "email": "",
                    "website": "",
                    "address_line1": "",
                    "address_line2": "",
                    "city": "",
                    "state": "",
                    "pincode": "",
                    "gstin": "",
                    "logo": "null",
                    "qr_code": "null",
                    "currency": "Rupees",
                    "timezone": "India Standard Time",
                },
                request_only=True,
            )
        ],
        responses={
            200: BusinessProfileSerializer,
            400: OpenApiResponse(description="Validation error."),
            403: OpenApiResponse(description="Only business owners can modify business profile."),
            404: OpenApiResponse(description="Business not found."),
        },
    )
    def patch(self, request):
        business_id = getattr(request, "business_id", None)
        business = Business.objects.filter(id=business_id, is_active=True).first()
        if not business:
            return Response(
                {"success": False, "message": "Business not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Check Owner permission
        is_owner = (
            business.owner == request.user
            or BusinessMember.objects.filter(
                business_id=business_id,
                user=request.user,
                role=MemberRole.OWNER,
                is_active=True,
            ).exists()
        )
        if not is_owner:
            return Response(
                {"success": False, "message": "Only the business owner can update business profile."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = BusinessProfileSerializer(
            business,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            {
                "success": True,
                "message": "Business profile updated successfully",
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )


@extend_schema(tags=["Tenants / Business Profile"])
class BusinessLogoAPIView(APIView):
    """
    Dedicated logo upload & delete API for the active business (request.business_id).
    - POST: Upload / replace logo (multipart/form-data with 'logo' file).
    - DELETE: Remove existing business logo.
    """
    permission_classes = [IsAuthenticated, IsBusinessMember]
    parser_classes = [MultiPartParser, FormParser]

    def _check_owner_permission(self, request, business):
        return (
            business.owner == request.user
            or BusinessMember.objects.filter(
                business=business,
                user=request.user,
                role=MemberRole.OWNER,
                is_active=True,
            ).exists()
        )

    @extend_schema(
        request={
            "multipart/form-data": {
                "type": "object",
                "properties": {
                    "logo": {
                        "type": "string",
                        "format": "binary",
                        "description": "Select store logo image (PNG, JPG, WEBP)",
                    }
                },
                "required": ["logo"],
            }
        },
        responses={
            200: OpenApiResponse(description="Logo uploaded successfully."),
            400: OpenApiResponse(description="Invalid image file or format."),
            403: OpenApiResponse(description="Only business owners can upload logo."),
            404: OpenApiResponse(description="Business not found."),
        },
    )
    def post(self, request):
        business_id = getattr(request, "business_id", None)
        business = Business.objects.filter(id=business_id, is_active=True).first()
        if not business:
            return Response(
                {"success": False, "message": "Business not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not self._check_owner_permission(request, business):
            return Response(
                {"success": False, "message": "Only the business owner can manage the business logo."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = BusinessLogoUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        logo_file = serializer.validated_data["logo"]

        try:
            # Direct upload to Cloudinary with predictable public ID
            upload_result = cloudinary.uploader.upload(
                logo_file,
                folder=f"businesses/{business.id}",
                public_id="logo",
                overwrite=True,
                resource_type="image",
            )
            secure_url = upload_result.get("secure_url") or upload_result.get("url")
            if not secure_url:
                raise ValueError("Cloudinary upload did not return a secure URL.")
        except Exception as e:
            logger.exception("Failed to upload business logo to Cloudinary for business %s: %s", business.id, e)
            return Response(
                {
                    "success": False,
                    "message": "Failed to upload business logo.",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        # Legacy local logo cleanup if exists
        if business.logo:
            try:
                business.logo.delete(save=False)
            except Exception:
                pass

        # Update database with Cloudinary secure URL and clear ImageField
        business.logo = None
        business.logo_url = secure_url
        business.save(update_fields=["logo", "logo_url", "updated_at"])

        return Response(
            {
                "success": True,
                "message": "Business logo uploaded successfully",
                "data": {
                    "logo_url": secure_url,
                },
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        responses={
            200: OpenApiResponse(description="Logo removed successfully."),
            403: OpenApiResponse(description="Only business owners can remove logo."),
            404: OpenApiResponse(description="Business not found."),
        },
    )
    def delete(self, request):
        business_id = getattr(request, "business_id", None)
        business = Business.objects.filter(id=business_id, is_active=True).first()
        if not business:
            return Response(
                {"success": False, "message": "Business not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not self._check_owner_permission(request, business):
            return Response(
                {"success": False, "message": "Only the business owner can manage the business logo."},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Destroy asset from Cloudinary
        try:
            cloudinary.uploader.destroy(
                f"businesses/{business.id}/logo",
                resource_type="image",
            )
        except Exception as e:
            logger.warning("Cloudinary destroy failed or asset not found for business %s: %s", business.id, e)

        # Legacy local logo cleanup if exists
        if business.logo:
            try:
                business.logo.delete(save=False)
            except Exception:
                pass

        business.logo = None
        business.logo_url = None
        business.save(update_fields=["logo", "logo_url", "updated_at"])

        return Response(
            {
                "success": True,
                "message": "Business logo removed successfully.",
            },
            status=status.HTTP_200_OK,
        )


@extend_schema(tags=["Tenants / Business Profile"])
class BusinessQRAPIView(APIView):
    """
    Dedicated QR code upload & delete API for the active business (request.business_id).
    - POST: Upload / replace QR code (multipart/form-data with 'qr_code' file).
    - DELETE: Remove existing business QR code.
    """
    permission_classes = [IsAuthenticated, IsBusinessMember]
    parser_classes = [MultiPartParser, FormParser]

    def _check_owner_permission(self, request, business):
        return (
            business.owner == request.user
            or BusinessMember.objects.filter(
                business=business,
                user=request.user,
                role=MemberRole.OWNER,
                is_active=True,
            ).exists()
        )

    @extend_schema(
        request={
            "multipart/form-data": {
                "type": "object",
                "properties": {
                    "qr_code": {
                        "type": "string",
                        "format": "binary",
                        "description": "Select store QR code image (PNG, JPG, WEBP)",
                    }
                },
                "required": ["qr_code"],
            }
        },
        responses={
            200: OpenApiResponse(description="QR code uploaded successfully."),
            400: OpenApiResponse(description="Invalid image file or format."),
            403: OpenApiResponse(description="Only business owners can upload QR code."),
            404: OpenApiResponse(description="Business not found."),
        },
    )
    def post(self, request):
        business_id = getattr(request, "business_id", None)
        business = Business.objects.filter(id=business_id, is_active=True).first()
        if not business:
            return Response(
                {"success": False, "message": "Business not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not self._check_owner_permission(request, business):
            return Response(
                {"success": False, "message": "Only the business owner can manage the business QR code."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = BusinessQRUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        qr_file = serializer.validated_data["qr_code"]

        try:
            # Direct upload to Cloudinary with predictable public ID
            upload_result = cloudinary.uploader.upload(
                qr_file,
                folder=f"businesses/{business.id}",
                public_id="qr_code",
                overwrite=True,
                resource_type="image",
            )
            secure_url = upload_result.get("secure_url") or upload_result.get("url")
            if not secure_url:
                raise ValueError("Cloudinary upload did not return a secure URL.")
        except Exception as e:
            logger.exception("Failed to upload business QR code to Cloudinary for business %s: %s", business.id, e)
            return Response(
                {
                    "success": False,
                    "message": "Failed to upload business QR code.",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        # Legacy local QR cleanup if exists
        if business.qr_code:
            try:
                business.qr_code.delete(save=False)
            except Exception:
                pass

        # Update database with Cloudinary secure URL and clear ImageField
        business.qr_code = None
        business.qr_code_url = secure_url
        business.save(update_fields=["qr_code", "qr_code_url", "updated_at"])

        return Response(
            {
                "success": True,
                "message": "Business QR code uploaded successfully",
                "data": {
                    "qr_code_url": secure_url,
                },
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        responses={
            200: OpenApiResponse(description="QR code removed successfully."),
            403: OpenApiResponse(description="Only business owners can remove QR code."),
            404: OpenApiResponse(description="Business not found."),
        },
    )
    def delete(self, request):
        business_id = getattr(request, "business_id", None)
        business = Business.objects.filter(id=business_id, is_active=True).first()
        if not business:
            return Response(
                {"success": False, "message": "Business not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not self._check_owner_permission(request, business):
            return Response(
                {"success": False, "message": "Only the business owner can manage the business QR code."},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Destroy asset from Cloudinary
        try:
            cloudinary.uploader.destroy(
                f"businesses/{business.id}/qr_code",
                resource_type="image",
            )
        except Exception as e:
            logger.warning("Cloudinary destroy failed or asset not found for business %s: %s", business.id, e)

        if business.qr_code:
            try:
                business.qr_code.delete(save=False)
            except Exception:
                pass

        business.qr_code = None
        business.qr_code_url = None
        business.save(update_fields=["qr_code", "qr_code_url", "updated_at"])

        return Response(
            {
                "success": True,
                "message": "Business QR code removed successfully.",
            },
            status=status.HTTP_200_OK,
        )


