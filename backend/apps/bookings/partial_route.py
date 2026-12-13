"""Pure helpers for allocating seats and fares over ordered journey segments.

Stop indexes are stable route positions: 0 is the origin, intermediate stops
are 1..N, and N+1 is the destination. Bookings occupy [pickup, dropoff).
"""
from decimal import Decimal, ROUND_HALF_UP


def validate_segment(pickup_index, dropoff_index, stop_count):
    """Validate a forward segment over origin + intermediate stops + destination."""
    final_index = stop_count + 1
    if not isinstance(pickup_index, int) or not isinstance(dropoff_index, int):
        raise ValueError("Pickup and drop-off indexes must be integers.")
    if pickup_index < 0 or dropoff_index > final_index or pickup_index >= dropoff_index:
        raise ValueError("Choose a pickup and a later drop-off on this journey.")
    return pickup_index, dropoff_index


def segments_overlap(first_pickup, first_dropoff, second_pickup, second_dropoff):
    """Return True when two half-open route segments share any route section."""
    return max(first_pickup, second_pickup) < min(first_dropoff, second_dropoff)


def confirmed_seats_on_segment(bookings, pickup_index, dropoff_index):
    """Count confirmed seats whose booking segment overlaps the requested segment."""
    return sum(
        booking.seats_requested
        for booking in bookings
        if booking.status == "confirmed"
        and segments_overlap(
            booking.pickup_stop_index,
            booking.dropoff_stop_index,
            pickup_index,
            dropoff_index,
        )
    )


def prorated_driver_fare(whole_route_fare, segment_distance_km, whole_route_distance_km):
    """Prorate the driver's entered whole-route fare by travelled distance.

    ₹4/km is deliberately not applied here: it is only an optional publishing
    suggestion. The driver's entered fare remains the source amount.
    """
    fare = Decimal(str(whole_route_fare))
    segment_distance = Decimal(str(segment_distance_km))
    whole_distance = Decimal(str(whole_route_distance_km))
    if fare < 0 or segment_distance <= 0 or whole_distance <= 0:
        raise ValueError("Fare and distances must be valid positive values.")
    if segment_distance > whole_distance:
        raise ValueError("Segment distance cannot exceed the whole route.")
    return (fare * segment_distance / whole_distance).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def cancellation_refund_percent(hours_before_departure, cancelled_by_driver=False):
    """Return policy refund percentage; retained balance allocation is separate."""
    if cancelled_by_driver:
        return Decimal("100.00")
    hours = Decimal(str(hours_before_departure))
    if hours > Decimal("24"):
        return Decimal("100.00")
    if hours >= Decimal("6"):
        return Decimal("90.00")
    return Decimal("50.00")


def calculate_refund(total_paid, hours_before_departure, cancelled_by_driver=False):
    amount = Decimal(str(total_paid))
    if amount < 0:
        raise ValueError("Payment amount cannot be negative.")
    percentage = cancellation_refund_percent(
        hours_before_departure, cancelled_by_driver=cancelled_by_driver
    )
    refund = (amount * percentage / Decimal("100")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return {
        "refund_percent": percentage,
        "refund_amount": refund,
        "retained_amount": amount - refund,
        # No driver/platform split is assumed. The retained amount must remain
        # an unallocated liability until the business policy is explicitly set.
        "retained_allocation": "pending_policy",
    }
