from django.db import transaction
from rest_framework import generics, viewsets, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, extend_schema_view

from core.permissions import IsBusinessMember
from .models import Business, BusinessMember, Location, MemberRole, LocationType
from .serializers import BusinessSerializer, BusinessMemberSerializer, LocationSerializer
from .permissions import IsBusinessOwner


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
    create=extend_schema(tags=["Tenants / Businesses"]),
    retrieve=extend_schema(tags=["Tenants / Businesses"]),
    update=extend_schema(tags=["Tenants / Businesses"]),
    partial_update=extend_schema(tags=["Tenants / Businesses"]),
    destroy=extend_schema(tags=["Tenants / Businesses"]),
)
class BusinessViewSet(viewsets.ModelViewSet):
    """
    Full CRUD ViewSet for Businesses.
    - list: businesses where user is an active member
    - create: creates business with user as owner, owner membership, and default location
    - retrieve: restricted to members of the business
    - update/partial_update/destroy: restricted to owner of the business
    """
    serializer_class = BusinessSerializer

    def get_permissions(self):
        if self.action in ["update", "partial_update", "destroy"]:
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

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])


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
        serializer.save(
            business_id=self.request.business_id,
            is_active=True,
        )

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])
