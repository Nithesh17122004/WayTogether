from datetime import datetime
from decimal import Decimal

from django.utils import timezone

from .models import BookingCancellationSettlement
from .partial_route import calculate_refund


def record_booking_cancellation_settlement(booking, cancelled_by, reason=""):
    """Record the policy calculation; never represents a completed live refund."""
    from apps.finance.models import BookingRazorpayPayment, BookingTestPayment

    razorpay = booking.razorpay_checkout_payments.filter(
        status=BookingRazorpayPayment.Status.CAPTURED
    ).order_by("-completed_at").first()
    sandbox = booking.payments.filter(
        status=BookingTestPayment.Status.SUCCEEDED
    ).order_by("-completed_at").first()

    if razorpay:
        amount_paid = razorpay.amount
        is_test = bool(razorpay.test_mode)
    elif sandbox:
        amount_paid = sandbox.amount
        is_test = True
    else:
        return None

    departure = timezone.make_aware(
        datetime.combine(booking.journey.travel_date, booking.journey.departure_time),
        timezone.get_current_timezone(),
    )
    hours_before = Decimal(str((departure - timezone.now()).total_seconds())) / Decimal("3600")
    result = calculate_refund(
        amount_paid,
        hours_before,
        cancelled_by_driver=(cancelled_by.id == booking.journey.driver_id),
    )
    return BookingCancellationSettlement.objects.create(
        booking=booking,
        cancelled_by=cancelled_by,
        amount_paid=amount_paid,
        refund_percent=result["refund_percent"],
        refund_amount=result["refund_amount"],
        retained_amount=result["retained_amount"],
        retained_allocation_status="pending_policy",
        refund_status="simulated_test_only" if is_test else "manual_provider_refund_required",
        reason=reason[:500],
    )
