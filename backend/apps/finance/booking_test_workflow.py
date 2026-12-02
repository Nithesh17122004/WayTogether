"""Sandbox-only upfront fare and completion settlement."""
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime

from django.conf import settings
from django.db import transaction, IntegrityError
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from apps.bookings.models import Booking
from .models import BookingTestPayment, DriverPayoutTestRecord


class BookingTestModeDisabled(APIException):
    status_code = 403
    default_detail = "The upfront booking test workflow is disabled."


def ensure_booking_test_mode():
    if not bool(getattr(settings, "BOOKING_TEST_MODE_ENABLED", False)):
        raise BookingTestModeDisabled()


def calculate_booking_split(driver_amount_per_passenger, seats):
    driver_amount = (Decimal(driver_amount_per_passenger) * int(seats)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    platform_fee = (driver_amount * Decimal("0.30")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {"driver_amount": driver_amount, "platform_fee": platform_fee, "passenger_total": driver_amount + platform_fee}


@transaction.atomic
def create_booking_test_payment(*, booking, passenger):
    ensure_booking_test_mode()
    booking = Booking.objects.select_for_update().select_related("journey", "passenger").get(pk=booking.pk)
    if booking.passenger_id != passenger.id:
        raise PermissionDenied("You can only pay for your own booking.")
    if booking.status not in (Booking.Status.PENDING, Booking.Status.CONFIRMED):
        raise ValidationError({"booking": "This booking is not active."})
    if booking.payments.filter(status=BookingTestPayment.Status.SUCCEEDED).exists():
        raise ValidationError({"booking": "This booking has already been paid."})
    existing = booking.payments.filter(status=BookingTestPayment.Status.CREATED).first()
    if existing:
        return existing
    split = calculate_booking_split(booking.journey.driver_amount_per_passenger, booking.seats_requested)
    return BookingTestPayment.objects.create(booking=booking, driver_amount=split["driver_amount"], platform_fee=split["platform_fee"], amount=split["passenger_total"])


@transaction.atomic
def complete_booking_test_payment(*, payment_id, passenger, outcome, failure_note=""):
    ensure_booking_test_mode()
    payment = BookingTestPayment.objects.select_for_update().select_related("booking").get(pk=payment_id, booking__passenger=passenger)
    if payment.status != BookingTestPayment.Status.CREATED:
        raise ValidationError({"payment": "This test payment is no longer open."})
    if outcome not in (BookingTestPayment.Status.SUCCEEDED, BookingTestPayment.Status.FAILED):
        raise ValidationError({"outcome": "Choose succeeded or failed."})
    if payment.booking.status not in (Booking.Status.PENDING, Booking.Status.CONFIRMED):
        raise ValidationError({"booking": "This booking is no longer active."})
    payment.status = outcome
    payment.failure_note = failure_note[:300] if outcome == BookingTestPayment.Status.FAILED else ""
    payment.completed_at = timezone.now()
    payment.save(update_fields=("status", "failure_note", "completed_at"))
    return payment


@transaction.atomic
def confirm_booking_completion(*, booking_id, user):
    booking = Booking.objects.select_for_update().select_related("journey", "journey__driver", "passenger").get(pk=booking_id)
    if user.id not in (booking.passenger_id, booking.journey.driver_id):
        raise PermissionDenied("Only the driver or booked passenger can confirm completion.")
    if booking.status != Booking.Status.CONFIRMED:
        raise ValidationError({"booking": "Only confirmed bookings can be completed."})
    from .models import BookingRazorpayPayment
    has_captured_payment = BookingRazorpayPayment.objects.filter(booking=booking, status=BookingRazorpayPayment.Status.CAPTURED).exists()
    has_legacy_test_payment = booking.payments.filter(status=BookingTestPayment.Status.SUCCEEDED).exists()
    if not (has_captured_payment or has_legacy_test_payment):
        raise ValidationError({"payment": "A verified captured payment is required before ride completion."})
    departure = timezone.make_aware(datetime.combine(booking.journey.travel_date, booking.journey.departure_time), timezone.get_current_timezone())
    if timezone.now() < departure:
        raise ValidationError({"journey": "Completion can only be confirmed after scheduled departure."})
    field = "passenger_completed_at" if user.id == booking.passenger_id else "driver_completed_at"
    other_field = "driver_completed_at" if field == "passenger_completed_at" else "passenger_completed_at"
    payout = getattr(booking, "test_payout", None)
    profile = getattr(booking.journey.driver, "driver_profile", None)
    upi_id = (getattr(profile, "upi_id", "") or "").strip()
    # Validate the payout destination before recording the second completion.
    # This prevents a completed booking becoming stuck without a payout record.
    if getattr(booking, other_field) and payout is None and not upi_id:
        raise ValidationError({"upi_id": "Add a UPI ID to the driver profile before confirming the final ride completion."})
    if not getattr(booking, field):
        setattr(booking, field, timezone.now())
        booking.save(update_fields=(field, "updated_at"))
    created = False
    payout = getattr(booking, "test_payout", None)
    if booking.passenger_completed_at and booking.driver_completed_at and payout is None:
        split = calculate_booking_split(booking.journey.driver_amount_per_passenger, booking.seats_requested)
        if not upi_id:
            raise ValidationError({"upi_id": "Add a UPI ID to the driver profile before the test payout can be recorded."})
        try:
            payout, created = DriverPayoutTestRecord.objects.get_or_create(
                booking=booking,
                defaults={
                    "driver": booking.journey.driver,
                    "upi_id_snapshot": upi_id,
                    "amount": split["driver_amount"],
                    "platform_fee": split["platform_fee"],
                    "status": DriverPayoutTestRecord.Status.READY,
                },
            )
        except IntegrityError:
            payout = DriverPayoutTestRecord.objects.get(booking=booking)

    # Keep the trip itself published for normal post-trip management, but
    # permit reviews once every confirmed booking has both confirmations by
    # transitioning to completed only after that full-journey condition holds.
    from apps.journeys.models import Journey
    journey = booking.journey
    if journey.status == Journey.Status.PUBLISHED:
        confirmed_bookings = Booking.objects.filter(
            journey=journey, status=Booking.Status.CONFIRMED
        )
        confirmed_total = confirmed_bookings.count()
        fully_confirmed = confirmed_bookings.filter(
            passenger_completed_at__isnull=False,
            driver_completed_at__isnull=False,
        ).count()
        if confirmed_total and fully_confirmed == confirmed_total:
            journey.status = Journey.Status.COMPLETED
            journey.save(update_fields=("status", "updated_at"))

    booking.refresh_from_db()
    return booking, payout, created
