import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class ExpenseSettlement(models.Model):
    """Legacy post-trip actual-expense record; separate from booking fare."""
    journey = models.OneToOneField("journeys.Journey", on_delete=models.PROTECT, related_name="expense_settlement")
    driver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="submitted_expense_settlements")
    actual_fuel_expense = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(0)])
    actual_toll_expense = models.DecimalField(max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    actual_parking_expense = models.DecimalField(max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    actual_other_expense = models.DecimalField(max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    actual_expense_note = models.CharField(max_length=1000, blank=True)
    eligible_total = models.DecimalField(max_digits=11, decimal_places=2, default=Decimal("0.00"))
    driver_share = models.DecimalField(max_digits=11, decimal_places=2, default=Decimal("0.00"))
    passenger_seat_count = models.PositiveSmallIntegerField(default=0)
    currency = models.CharField(max_length=3, default="INR")
    is_finalized = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(auto_now_add=True)
    finalized_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-submitted_at",)

    @property
    def total_people(self):
        return self.passenger_seat_count + 1

    def __str__(self):
        return f"Expense settlement for journey #{self.journey_id}"


class PassengerContribution(models.Model):
    """Legacy contribution records kept for backward compatibility."""
    booking = models.OneToOneField("bookings.Booking", on_delete=models.PROTECT, related_name="final_contribution")
    settlement = models.ForeignKey(ExpenseSettlement, on_delete=models.PROTECT, related_name="contributions")
    passenger = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="final_journey_contributions")
    seat_count = models.PositiveSmallIntegerField()
    per_seat_amount = models.DecimalField(max_digits=11, decimal_places=2)
    total_amount = models.DecimalField(max_digits=11, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")
        indexes = [
            models.Index(fields=("passenger", "created_at"), name="finance_passenger_date_idx"),
            models.Index(fields=("settlement", "created_at"), name="finance_settlement_date_idx"),
        ]

    def __str__(self):
        return f"Contribution for booking #{self.booking_id}: {self.total_amount} {self.currency}"


class SandboxPayment(models.Model):
    """Legacy sandbox payment on an expense contribution."""
    class Status(models.TextChoices):
        CREATED = "created", "Sandbox initiated"
        SUCCEEDED = "succeeded", "Sandbox successful"
        FAILED = "failed", "Sandbox failed"
        REFUNDED = "refunded", "Sandbox refunded"

    contribution = models.ForeignKey(PassengerContribution, on_delete=models.PROTECT, related_name="sandbox_payments")
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    provider = models.CharField(max_length=24, default="sandbox", editable=False)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.CREATED)
    amount = models.DecimalField(max_digits=11, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    failure_note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(fields=("contribution",), condition=Q(status__in=("created", "succeeded")), name="one_active_sandbox_payment_per_share"),
        ]
        indexes = [models.Index(fields=("status", "created_at"), name="finance_payment_status_idx")]

    def __str__(self):
        return f"Sandbox payment {self.reference} · {self.status}"


class SandboxRefund(models.Model):
    """Legacy admin-only sandbox refund; no money is sent."""
    payment = models.OneToOneField(SandboxPayment, on_delete=models.PROTECT, related_name="sandbox_refund")
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    amount = models.DecimalField(max_digits=11, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    reason = models.CharField(max_length=500)
    processed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="processed_sandbox_refunds")
    processed_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Sandbox refund {self.reference}"


class RazorpayPayment(models.Model):
    """Legacy Razorpay Test Mode order and verified payment."""
    class Status(models.TextChoices):
        CREATED = "created", "Order created"
        CAPTURED = "captured", "Payment captured"
        FAILED = "failed", "Payment failed"

    contribution = models.ForeignKey(PassengerContribution, on_delete=models.PROTECT, related_name="razorpay_payments")
    order_id = models.CharField(max_length=64, unique=True)
    payment_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.CREATED)
    amount = models.DecimalField(max_digits=11, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    test_mode = models.BooleanField(default=True)
    failure_reason = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(fields=("contribution",), condition=Q(status="created"), name="one_open_razorpay_order_per_share"),
        ]
        indexes = [models.Index(fields=("status", "created_at"), name="razorpay_status_date_idx")]

    def __str__(self):
        return f"Razorpay test order {self.order_id} · {self.status}"


class BookingTestPayment(models.Model):
    """Simulated upfront payment for a booking; never moves money."""
    class Status(models.TextChoices):
        CREATED = "created", "Awaiting simulated payment"
        SUCCEEDED = "succeeded", "Simulated payment successful"
        FAILED = "failed", "Simulated payment failed"

    booking = models.ForeignKey("bookings.Booking", on_delete=models.PROTECT, related_name="payments")
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    driver_amount = models.DecimalField(max_digits=11, decimal_places=2)
    platform_fee = models.DecimalField(max_digits=11, decimal_places=2)
    amount = models.DecimalField(max_digits=11, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.CREATED)
    failure_note = models.CharField(max_length=300, blank=True)
    test_mode = models.BooleanField(default=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(fields=("booking",), condition=Q(status__in=("created", "succeeded")), name="one_open_booking_test_payment"),
        ]

    def __str__(self):
        return f"Booking test payment #{self.pk}: {self.amount} {self.currency}"


class DriverPayoutTestRecord(models.Model):
    """Simulated payable ledger entry. It is not an actual bank or UPI transfer."""
    class Status(models.TextChoices):
        READY = "ready_test", "Ready in test ledger"

    booking = models.OneToOneField("bookings.Booking", on_delete=models.PROTECT, related_name="test_payout")
    driver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="test_driver_payouts")
    upi_id_snapshot = models.CharField(max_length=100, blank=True)
    amount = models.DecimalField(max_digits=11, decimal_places=2)
    platform_fee = models.DecimalField(max_digits=11, decimal_places=2)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.READY)
    test_mode = models.BooleanField(default=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"Test payout for booking #{self.booking_id}: {self.amount} INR"


class BookingRazorpayPayment(models.Model):
    """Razorpay Test Mode checkout attached directly to a confirmed booking."""
    class Status(models.TextChoices):
        CREATED = "created", "Order created"
        CAPTURED = "captured", "Payment captured"
        FAILED = "failed", "Payment failed"

    booking = models.ForeignKey("bookings.Booking", on_delete=models.PROTECT, related_name="razorpay_checkout_payments")
    order_id = models.CharField(max_length=64, unique=True)
    payment_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    amount = models.DecimalField(max_digits=11, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.CREATED)
    test_mode = models.BooleanField(default=True, editable=False)
    failure_reason = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(fields=("booking",), condition=models.Q(status="created"), name="one_open_booking_razorpay_order"),
            models.UniqueConstraint(fields=("booking",), condition=models.Q(status="captured"), name="one_captured_booking_razorpay_payment"),
        ]

class PlatformPaymentCost(models.Model):
    """Actual or estimated payment-provider fees absorbed by WayTogether.

    Costs are recorded against the platform's commission; they never reduce
    the driver amount or increase the passenger checkout total.
    """
    class Status(models.TextChoices):
        ESTIMATED = "estimated", "Estimated"
        CONFIRMED = "confirmed", "Confirmed by provider"

    payment = models.OneToOneField(
        "finance.BookingRazorpayPayment",
        on_delete=models.PROTECT,
        related_name="platform_cost",
    )
    gateway_fee = models.DecimalField(max_digits=11, decimal_places=2, default=Decimal("0.00"))
    gateway_fee_tax = models.DecimalField(max_digits=11, decimal_places=2, default=Decimal("0.00"))
    payout_fee = models.DecimalField(max_digits=11, decimal_places=2, default=Decimal("0.00"))
    payout_fee_tax = models.DecimalField(max_digits=11, decimal_places=2, default=Decimal("0.00"))
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ESTIMATED)
    currency = models.CharField(max_length=3, default="INR")
    notes = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    @property
    def total_cost(self):
        return self.gateway_fee + self.gateway_fee_tax + self.payout_fee + self.payout_fee_tax

    def __str__(self):
        return f"Platform payment cost for {self.payment.order_id}: {self.total_cost} {self.currency}"


