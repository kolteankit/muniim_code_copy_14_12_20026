from django.urls import path
from .views import (
    PublicPlansListView,
    ValidateCouponAPIView,
    CreateRazorpayOrderAPIView,
    VerifyRazorpayPaymentAPIView,
    MySubscriptionAPIView,
)

urlpatterns = [
    path("plans/", PublicPlansListView.as_view(), name="billing-plans-list"),
    path("validate-coupon/", ValidateCouponAPIView.as_view(), name="billing-validate-coupon"),
    path("create-order/", CreateRazorpayOrderAPIView.as_view(), name="billing-create-order"),
    path("verify-payment/", VerifyRazorpayPaymentAPIView.as_view(), name="billing-verify-payment"),
    path("my-subscription/", MySubscriptionAPIView.as_view(), name="billing-my-subscription"),
]

