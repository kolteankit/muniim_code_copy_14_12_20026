from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    BusinessLogoAPIView,
    BusinessMemberViewSet,
    BusinessProfileAPIView,
    BusinessViewSet,
    LocationViewSet,
    MyBusinessesView,
)

router = DefaultRouter()
router.register("businesses", BusinessViewSet, basename="business")
router.register("members", BusinessMemberViewSet, basename="business-member")
router.register("locations", LocationViewSet, basename="location")

urlpatterns = [
    path("my-businesses/", MyBusinessesView.as_view(), name="my-businesses"),
    path("business-profile/", BusinessProfileAPIView.as_view(), name="business-profile"),
    path("business-profile/logo/", BusinessLogoAPIView.as_view(), name="business-logo"),
    path("", include(router.urls)),
]

