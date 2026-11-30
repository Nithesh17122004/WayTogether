from django.urls import path

from .booking_razorpay_views import BookingRazorpayOrderView, BookingRazorpayVerifyView, BookingRazorpayFailureView

from .razorpay_views import (
    RazorpayOrderCreateView,
    RazorpayPaymentFailureView,
    RazorpayPaymentVerifyView,
)
from .booking_test_views import (
    BookingTestPaymentCreateView,
    BookingTestPaymentResultView,
    BookingTestPayoutListView,
)
from .views import (
    JourneyExpenseSettlementView,
    MyContributionListView,
    SandboxPaymentCreateView,
    SandboxPaymentResultView,
    SandboxRefundView,
)

urlpatterns = [
    path("bookings/<int:booking_id>/razorpay-order/", BookingRazorpayOrderView.as_view(), name="booking-razorpay-order"),
    path("bookings/<int:booking_id>/razorpay-verify/", BookingRazorpayVerifyView.as_view(), name="booking-razorpay-verify"),
    path("bookings/<int:booking_id>/razorpay-failed/", BookingRazorpayFailureView.as_view(), name="booking-razorpay-failed"),
    path("bookings/<int:booking_id>/test-payment/", BookingTestPaymentCreateView.as_view(), name="booking-test-payment-create"),
    path("bookings/<int:booking_id>/completion/", BookingTestPaymentResultView.as_view(), name="booking-test-completion"),
    path("payouts/test-ledger/", BookingTestPayoutListView.as_view(), name="booking-test-payout-ledger"),
    path("journeys/<int:journey_id>/settlement/", JourneyExpenseSettlementView.as_view(), name="journey-expense-settlement"),
    path("contributions/mine/", MyContributionListView.as_view(), name="my-contributions"),
    # Legacy sandbox routes remain available only when FINANCE_SANDBOX_ENABLED is explicitly enabled.
    # Production keeps this feature flag false; the customer UI uses Razorpay Test Mode.
    path("contributions/<int:contribution_id>/sandbox-payment/", SandboxPaymentCreateView.as_view(), name="sandbox-payment-create"),
    path("payments/<int:payment_id>/sandbox-result/", SandboxPaymentResultView.as_view(), name="sandbox-payment-result"),
    path("payments/<int:payment_id>/sandbox-refund/", SandboxRefundView.as_view(), name="sandbox-payment-refund"),
    path("contributions/<int:contribution_id>/razorpay-order/", RazorpayOrderCreateView.as_view(), name="razorpay-order-create"),
    path("payments/<int:payment_id>/razorpay-verify/", RazorpayPaymentVerifyView.as_view(), name="razorpay-payment-verify"),
    path("payments/<int:payment_id>/razorpay-failed/", RazorpayPaymentFailureView.as_view(), name="razorpay-payment-failed"),
]
