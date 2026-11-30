"""Sandbox-only upfront fare and completion settlement.

No payment provider or money-transfer API is called from this module.
"""
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from apps.bookings.models import Booking
from apps.journeys.models import Journey
from .models import BookingTestPayment, DriverPayoutTestRecord


class BookingTestModeDisabled(APIException):
    status_code = 403
    default_detail = "The upfront booking test workflow is disabled."


def booking_test_mode_enabled():
    return bool(getattr(settings, "BOOKING_TEST_MODE_ENABLED", False))


def ensure_booking_test_mode():
    if not booking_test_mode_enabled():
        raise BookingTestModeDisabled()


def calculate_booking_split(driver_amount_per_passenger, seats):
    driver_amount = Decimal(driver_amount_per_passenger) * int(seats)
    driver_amount = driver_amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    platform_fee = (driver_amount * Decimal("0.30")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return {
        "driver_amount": driver_amount,
        "platform_fee": platform_fee,
        "passenger_total": (driver_amount + platform_fee).quantize(Decimal("0.01")),
    }


@transaction.atomic
def create_booking_test_payment(*, booking, passenger):
    ensure_booking_test_mode()
    booking = (
        Booking.objects.select_for_update()
        .select_related("journey", "passenger")
        .get(pk=booking.pk)
    )
    if booking.passenger_id != passenger.id:
        raise PermissionDenied("You can only pay for your own booking.")
    if booking.status not in (Booking.Status.PENDING, Booking.Status.CONFIRMED):
        raise ValidationError({"booking": "This booking is not active."})
    if booking.payments.filter(status=BookingTestPayment.Status.SUCCEEDED).exists():
        raise ValidationError({"booking": "This booking has already been paid."})
    payment = booking.payments.filter(status=BookingTestPayment.Status.CREATED).first()
    if payment:
        return payment
    split = calculate_booking_split(
        booking.journey.driver_amount_per_passenger, booking.seats_requested
    )
    return BookingTestPayment.objects.create(
        booking=booking,
        driver_amount=split["driver_amount"],
        platform_fee=split["platform_fee"],
        amount=split["passenger_total"],
    )


@transaction.atomic
def complete_booking_test_payment(*, payment_id, passenger, outcome, failure_note=""):
    ensure_booking_test_mode()
    payment = (
        BookingTestPayment.objects.select_for_update()
        .select_related("booking", "booking__journey")
        .get(pk=payment_id, booking__passenger=passenger)
    )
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
    ensure_booking_test_mode()
    booking = (
        Booking.objects.select_for_update()
        .select_related("journey", "journey__driver", "passenger")
        .get(pk=booking_id)
    )
    if user.id not in (booking.passenger_id, booking.journey.driver_id):
        raise PermissionDenied("Only the driver or booked passenger can confirm completion.")
    if booking.status != Booking.Status.CONFIRMED:
        raise ValidationError({"booking": "Only confirmed bookings can be completed."})
    payment = booking.payments.filter(status=BookingTestPayment.Status.SUCCEEDED).first()
    if payment is None:
        raise ValidationError({"payment": "A successful test payment is required first."})
    if timezone.now() < timezone.make_aware(
        timezone.datetime.combine(booking.journey.travel_date, booking.journey.departure_time),
        timezone.get_current_timezone(),
    ):
        raise ValidationError({"journey": "Completion can only be confirmed after scheduled departure."})

    field = "passenger_completed_at" if user.id == booking.passenger_id else "driver_completed_at"
    if getattr(booking, field):
        return booking, booking.test_payout, False
    setattr(booking, field, timezone.now())
    booking.save(update_fields=(field, "updated_at"))

    payout_created = False
    if booking.passenger_completed_at and booking.driver_completed_at:
        split = calculate_booking_split(
            booking.journey.driver_amount_per_passenger, booking.seats_requested
        )
        try:
            payout, payout_created = DriverPayoutTestRecord.objects.get_or_create(
                booking=booking,
                defaults={
                    "driver": booking.journey.driver,
                    "upi_id_snapshot": getattr(
                        getattr(booking.journey.driver, "driver_profile", None),
                        "upi_id", "",
                    ),
                    "amount": split["driver_amount"],
                    "platform_fee": split["platform_fee"],
                    "status": DriverPayoutTestRecord.Status.READY,
                },
            )
        except IntegrityError:
            payout = DriverPayoutTestRecord.objects.get(booking=booking)
        booking.journey.refresh_from_db()
    return booking, getattr(booking, "test_payout", None), payout_created
