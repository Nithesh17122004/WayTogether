from django.urls import path

from .partial_route_views import PassengerBookingRouteSegmentView, DriverApproveNearbyRoutePointsView
from .trust_views import BookingRatingCreateView, BookingDisputeCreateView
from .views import (
    BookingApproveView,
    BookingCancelView,
    BookingDeclineView,
    BookingDetailView,
    DriverBookingRequestListView,
    PassengerBookingCreateView,
    PassengerBookingListView,
)

urlpatterns = [
    path("", PassengerBookingCreateView.as_view(), name="booking-create"),
    path("mine/", PassengerBookingListView.as_view(), name="my-bookings"),
    path("driver/requests/", DriverBookingRequestListView.as_view(), name="driver-booking-requests"),
    path("<int:pk>/rating/", BookingRatingCreateView.as_view(), name="booking-rating"),
    path("<int:pk>/disputes/", BookingDisputeCreateView.as_view(), name="booking-dispute"),
    path("<int:pk>/route-segment/", PassengerBookingRouteSegmentView.as_view(), name="booking-route-segment"),
    path("<int:pk>/approve-nearby-points/", DriverApproveNearbyRoutePointsView.as_view(), name="booking-approve-nearby-points"),
    path("<int:pk>/", BookingDetailView.as_view(), name="booking-detail"),
    path("<int:pk>/approve/", BookingApproveView.as_view(), name="booking-approve"),
    path("<int:pk>/decline/", BookingDeclineView.as_view(), name="booking-decline"),
    path("<int:pk>/cancel/", BookingCancelView.as_view(), name="booking-cancel"),
]
