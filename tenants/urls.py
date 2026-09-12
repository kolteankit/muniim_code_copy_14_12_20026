from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import MyBusinessesView, BusinessViewSet, BusinessMemberViewSet, LocationViewSet

router = DefaultRouter()
router.register("businesses", BusinessViewSet, basename="business")
router.register("members", BusinessMemberViewSet, basename="business-member")
router.register("locations", LocationViewSet, basename="location")

urlpatterns = [
    path("my-businesses/", MyBusinessesView.as_view(), name="my-businesses"),
    path("", include(router.urls)),
]
