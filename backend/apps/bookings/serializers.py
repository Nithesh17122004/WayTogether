from django.conf import settings
from rest_framework import serializers

from .models import Booking


class BookingRequestSerializer(serializers.Serializer):
    journey = serializers.IntegerField(min_value=1)
    seats_requested = serializers.IntegerField(min_value=1, max_value=8)
    request_message = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class BookingSerializer(serializers.ModelSerializer):
    journey_id = serializers.IntegerField(source="journey.id", read_only=True)
    journey_origin = serializers.CharField(source="journey.origin_name", read_only=True)
    journey_destination = serializers.CharField(source="journey.destination_name", read_only=True)
    travel_date = serializers.DateField(source="journey.travel_date", read_only=True)
    departure_time = serializers.TimeField(source="journey.departure_time", read_only=True)
    journey_status = serializers.CharField(source="journey.status", read_only=True)
    driver_name = serializers.CharField(source="journey.driver.display_name", read_only=True)
    passenger_name = serializers.CharField(source="passenger.display_name", read_only=True)
    vehicle_name = serializers.SerializerMethodField()
    vehicle_make = serializers.SerializerMethodField()
    vehicle_model = serializers.SerializerMethodField()
    vehicle_type = serializers.SerializerMethodField()
    vehicle_category = serializers.SerializerMethodField()
    vehicle_registration_number = serializers.SerializerMethodField()
    driver_photo_url = serializers.SerializerMethodField()
    passenger_photo_url = serializers.SerializerMethodField()
    driver_amount_per_passenger = serializers.SerializerMethodField()
    platform_fee_per_passenger = serializers.SerializerMethodField()
    passenger_total_per_passenger = serializers.SerializerMethodField()
    driver_amount_total = serializers.SerializerMethodField()
    platform_fee_total = serializers.SerializerMethodField()
    contact_details_released = serializers.SerializerMethodField()
    driver_phone = serializers.SerializerMethodField()
    passenger_phone = serializers.SerializerMethodField()
    passenger_completed = serializers.SerializerMethodField()
    driver_completed = serializers.SerializerMethodField()
    booking_payment_status = serializers.SerializerMethodField()
    test_payment_status = serializers.SerializerMethodField()
    test_workflow_enabled = serializers.SerializerMethodField()
    route_segment = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = (
            "id", "journey_id", "journey_origin", "journey_destination",
            "travel_date", "departure_time", "journey_status", "driver_name", "passenger_name",
            "vehicle_name", "vehicle_make", "vehicle_model", "vehicle_type",
            "vehicle_category", "vehicle_registration_number", "driver_photo_url",
            "passenger_photo_url", "seats_requested", "request_message", "driver_response",
            "driver_amount_per_passenger", "platform_fee_per_passenger",
            "passenger_total_per_passenger", "driver_amount_total", "platform_fee_total",
            "contact_details_released", "driver_phone", "passenger_phone",
            "status", "estimated_contribution_per_passenger",
            "estimated_contribution_total", "requested_at", "updated_at",
            "responded_at", "cancelled_at", "passenger_completed", "driver_completed", "booking_payment_status", "test_payment_status", "test_workflow_enabled", "route_segment",
        )
        read_only_fields = fields

    def get_route_segment(self, obj):
        try:
            segment = obj.route_segment
        except Exception:
            return None
        return {
            "pickup_name": segment.pickup_name,
            "dropoff_name": segment.dropoff_name,
            "pickup_stop_index": segment.pickup_stop_index,
            "dropoff_stop_index": segment.dropoff_stop_index,
            "distance_km": str(segment.segment_distance_km),
            "driver_amount_per_passenger": str(segment.driver_amount_per_passenger),
            "platform_fee_per_passenger": str(segment.platform_fee_per_passenger),
            "passenger_total_per_passenger": str(segment.passenger_total_per_passenger),
            "nearby_points_approved": segment.nearby_points_approved,
        }
    def _segment_or_journey(self, obj, field):
        try:
            segment = obj.route_segment
        except Exception:
            return getattr(obj.journey, field)
        return getattr(segment, field)

    def get_driver_amount_per_passenger(self, obj):
        return format(self._segment_or_journey(obj, "driver_amount_per_passenger"), ".2f")

    def get_platform_fee_per_passenger(self, obj):
        return format(self._segment_or_journey(obj, "platform_fee_per_passenger"), ".2f")

    def get_passenger_total_per_passenger(self, obj):
        return format(self._segment_or_journey(obj, "passenger_total_per_passenger"), ".2f")
    def get_driver_amount_total(self, obj):
        return format(self._segment_or_journey(obj, "driver_amount_per_passenger") * obj.seats_requested, ".2f")

    def get_platform_fee_total(self, obj):
        return format(self._segment_or_journey(obj, "platform_fee_per_passenger") * obj.seats_requested, ".2f")

    def _contact_details_are_released(self, obj):
        if obj.status != Booking.Status.CONFIRMED:
            return False
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        if request.user.id not in (obj.passenger_id, obj.journey.driver_id):
            return False
        # Driver booking lists annotate this value with EXISTS; use it when
        # available, while retaining a safe fallback for other serializer uses.
        annotated_paid = getattr(obj, "has_captured_contact_payment", None)
        if annotated_paid is not None:
            if annotated_paid:
                return True
        from apps.finance.models import BookingRazorpayPayment, BookingTestPayment
        razorpay_paid = annotated_paid is True or BookingRazorpayPayment.objects.filter(
            booking_id=obj.pk, status=BookingRazorpayPayment.Status.CAPTURED
        ).exists()
        sandbox_paid = obj.payments.filter(status=BookingTestPayment.Status.SUCCEEDED).exists()
        return razorpay_paid or sandbox_paid

    def get_contact_details_released(self, obj):
        return self._contact_details_are_released(obj)

    def get_driver_phone(self, obj):
        return obj.journey.driver.phone if self._contact_details_are_released(obj) else None

    def get_passenger_phone(self, obj):
        return obj.passenger.phone if self._contact_details_are_released(obj) else None

    def get_passenger_completed(self, obj):
        return bool(obj.passenger_completed_at)

    def get_driver_completed(self, obj):
        return bool(obj.driver_completed_at)

    def get_booking_payment_status(self, obj):
        from apps.finance.models import BookingRazorpayPayment
        # Once any verified capture exists, a later failed retry must not hide
        # the paid state or suppress driver completion controls.
        captured = obj.razorpay_checkout_payments.filter(
            status=BookingRazorpayPayment.Status.CAPTURED
        ).order_by("-completed_at").first()
        if captured:
            return captured.status
        payment = obj.razorpay_checkout_payments.order_by("-created_at").first()
        return payment.status if payment else None

    def get_test_workflow_enabled(self, obj):
        return bool(getattr(settings, "BOOKING_TEST_MODE_ENABLED", False))

    def get_test_payment_status(self, obj):
        if not getattr(settings, "BOOKING_TEST_MODE_ENABLED", False):
            return None
        try:
            from apps.finance.models import BookingTestPayment
            payment = obj.payments.filter(status__in=[BookingTestPayment.Status.CREATED, BookingTestPayment.Status.SUCCEEDED, BookingTestPayment.Status.FAILED]).first()
            return payment.status if payment else None
        except Exception:
            return None

    def _released_vehicle(self, obj):
        return obj.journey.vehicle if self._contact_details_are_released(obj) else None

    def get_vehicle_name(self, obj):
        vehicle = self._released_vehicle(obj)
        return f"{vehicle.make} {vehicle.model}".strip() if vehicle else None

    def get_vehicle_make(self, obj):
        vehicle = self._released_vehicle(obj)
        return vehicle.make if vehicle else None

    def get_vehicle_model(self, obj):
        vehicle = self._released_vehicle(obj)
        return vehicle.model if vehicle else None

    def get_vehicle_type(self, obj):
        vehicle = self._released_vehicle(obj)
        return vehicle.get_vehicle_type_display() if vehicle else None

    def get_vehicle_category(self, obj):
        vehicle = self._released_vehicle(obj)
        return vehicle.get_vehicle_category_display() if vehicle else None

    def get_vehicle_registration_number(self, obj):
        vehicle = self._released_vehicle(obj)
        return vehicle.registration_number if vehicle else None

    def get_driver_photo_url(self, obj):
        if not self._contact_details_are_released(obj):
            return None
        from django.urls import reverse
        request = self.context.get("request")
        url = reverse("driver-public-photo", kwargs={"driver_id": obj.journey.driver_id})
        return request.build_absolute_uri(url) if request else url

    def get_passenger_photo_url(self, obj):
        if not self._contact_details_are_released(obj):
            return None
        from django.urls import reverse
        request = self.context.get("request")
        url = reverse("passenger-public-photo", kwargs={"user_id": obj.passenger_id})
        return request.build_absolute_uri(url) if request else url
