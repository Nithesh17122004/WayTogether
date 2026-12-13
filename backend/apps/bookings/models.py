from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q


class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending driver response"
        CONFIRMED = "confirmed", "Confirmed"
        DECLINED = "declined", "Declined"
        CANCELLED = "cancelled", "Cancelled"

    journey = models.ForeignKey(
        "journeys.Journey",
        on_delete=models.PROTECT,
        related_name="bookings",
    )
    passenger = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="journey_bookings",
    )
    seats_requested = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(8)]
    )
    request_message = models.CharField(max_length=500, blank=True)
    driver_response = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    estimated_contribution_per_passenger = models.DecimalField(
        max_digits=9, decimal_places=2, default=Decimal("0.00")
    )
    estimated_contribution_total = models.DecimalField(
        max_digits=9, decimal_places=2, default=Decimal("0.00")
    )
    requested_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    passenger_completed_at = models.DateTimeField(null=True, blank=True)
    driver_completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="cancelled_journey_bookings",
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ("-requested_at",)
        constraints = [
            models.UniqueConstraint(
                fields=("journey", "passenger"),
                condition=Q(status__in=("pending", "confirmed")),
                name="one_active_booking_per_passenger_journey",
            ),
        ]
        indexes = [
            models.Index(fields=("journey", "status"), name="booking_journey_status_idx"),
            models.Index(fields=("passenger", "status"), name="booking_passenger_status_idx"),
            models.Index(fields=("status", "requested_at"), name="booking_status_requested_idx"),
        ]

    def __str__(self):
        return f"Booking #{self.pk} · journey #{self.journey_id} · {self.passenger.email}"

    @property
    def is_active(self):
        return self.status in (self.Status.PENDING, self.Status.CONFIRMED)



class BookingRouteSegment(models.Model):
    """Passenger-specific route interval and immutable fare snapshot."""
    class PointSource(models.TextChoices):
        JOURNEY_STOP = "journey_stop", "Published journey stop"
        NEARBY_REQUEST = "nearby_request", "Passenger nearby-point request"

    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="route_segment")
    pickup_stop_index = models.PositiveSmallIntegerField()
    dropoff_stop_index = models.PositiveSmallIntegerField()
    pickup_name = models.CharField(max_length=200)
    dropoff_name = models.CharField(max_length=200)
    pickup_latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    pickup_longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    dropoff_latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    dropoff_longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    pickup_source = models.CharField(max_length=20, choices=PointSource.choices, default=PointSource.JOURNEY_STOP)
    dropoff_source = models.CharField(max_length=20, choices=PointSource.choices, default=PointSource.JOURNEY_STOP)
    segment_distance_km = models.DecimalField(max_digits=8, decimal_places=2)
    driver_amount_per_passenger = models.DecimalField(max_digits=9, decimal_places=2)
    platform_fee_per_passenger = models.DecimalField(max_digits=9, decimal_places=2)
    passenger_total_per_passenger = models.DecimalField(max_digits=9, decimal_places=2)
    nearby_points_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class BookingRating(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="ratings")
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="given_booking_ratings")
    reviewee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="received_booking_ratings")
    stars = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.CharField(max_length=1000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("booking", "reviewer"), name="one_rating_per_booking_reviewer"),
        ]
        ordering = ("-created_at",)


class BookingDispute(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        UNDER_REVIEW = "under_review", "Under review"
        RESOLVED = "resolved", "Resolved"
        REJECTED = "rejected", "Rejected"

    booking = models.ForeignKey(Booking, on_delete=models.PROTECT, related_name="disputes")
    opened_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="opened_booking_disputes")
    category = models.CharField(max_length=40)
    description = models.TextField(max_length=4000)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    resolution_note = models.CharField(max_length=2000, blank=True)
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="resolved_booking_disputes", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)


class BookingCancellationSettlement(models.Model):
    """Refund calculation ledger; it never claims to transfer money by itself."""
    booking = models.OneToOneField(Booking, on_delete=models.PROTECT, related_name="cancellation_settlement")
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="booking_cancellation_settlements")
    amount_paid = models.DecimalField(max_digits=11, decimal_places=2)
    refund_percent = models.DecimalField(max_digits=5, decimal_places=2)
    refund_amount = models.DecimalField(max_digits=11, decimal_places=2)
    retained_amount = models.DecimalField(max_digits=11, decimal_places=2)
    driver_retained_amount = models.DecimalField(max_digits=11, decimal_places=2, null=True, blank=True)
    platform_retained_amount = models.DecimalField(max_digits=11, decimal_places=2, null=True, blank=True)
    retained_allocation_status = models.CharField(max_length=24, default="pending_policy")
    provider_refund_id = models.CharField(max_length=100, blank=True)
    refund_status = models.CharField(max_length=40, default="calculated")
    reason = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
