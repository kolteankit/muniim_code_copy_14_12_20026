from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import MedicineProfileViewSet, ProductBatchViewSet, PrescriptionViewSet

router = DefaultRouter()
router.register("medicine-profiles", MedicineProfileViewSet, basename="medicine-profile")
router.register("medicines", MedicineProfileViewSet, basename="medicine")
router.register("batches", ProductBatchViewSet, basename="product-batch")
router.register("prescriptions", PrescriptionViewSet, basename="prescription")

urlpatterns = [
    path("", include(router.urls)),
]
