from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bookings.models import Booking
from apps.finance.models import BookingTestPayment, DriverPayoutTestRecord
from apps.finance.booking_test_workflow import (
    complete_booking_test_payment,
    confirm_booking_completion,
    create_booking_test_payment,
)
from apps.finance.permissions import IsVerifiedPassenger, IsVerifiedDriver


class BookingTestPaymentCreateView(APIView):
    permission_classes = [IsAuthenticated, IsVerifiedPassenger]
    throttle_scope = "finance_action"

    def post(self, request, booking_id):
        booking = get_object_or_404(Booking.objects.select_related("journey", "passenger"), pk=booking_id)
        payment = create_booking_test_payment(booking=booking, passenger=request.user)
        return Response({
            "detail": "Test payment created. No money has been collected.",
            "payment": {
                "id": payment.pk, "reference": str(payment.reference),
                "driver_amount": str(payment.driver_amount),
                "platform_fee": str(payment.platform_fee),
                "amount": str(payment.amount), "currency": payment.currency,
                "status": payment.status, "test_mode": True,
            },
        }, status=status.HTTP_201_CREATED)


class BookingTestPaymentResultView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "finance_action"

    def post(self, request, booking_id):
        booking = get_object_or_404(Booking.objects.select_related("journey"), pk=booking_id)
        outcome = str(request.data.get("outcome", "")).lower()
        if outcome in ("succeeded", "failed"):
            payment = booking.payments.filter(status=BookingTestPayment.Status.CREATED).first()
            if payment is None:
                return Response({"detail": "No open test payment exists."}, status=409)
            if request.user.id != booking.passenger_id:
                return Response({"detail": "Only the passenger who owns this booking can submit its payment result."}, status=403)
            try:
                payment = complete_booking_test_payment(
                    payment_id=payment.pk, passenger=request.user,
                    outcome=outcome, failure_note=str(request.data.get("failure_note", "")),
                )
            except BookingTestPayment.DoesNotExist:
                return Response({"detail": "Payment not found."}, status=404)
            return Response({
                "detail": "Test payment result recorded. No money moved.",
                "payment": {"id": payment.pk, "status": payment.status, "amount": str(payment.amount), "test_mode": True},
            })
        if outcome == "confirm_completion":
            try:
                booking, payout, created = confirm_booking_completion(booking_id=booking_id, user=request.user)
            except Booking.DoesNotExist:
                return Response({"detail": "Booking not found."}, status=404)
            return Response({
                "detail": "Completion confirmation recorded. Payout ledger is ready only after both parties confirm.",
                "completion": {
                    "passenger_confirmed": bool(booking.passenger_completed_at),
                    "driver_confirmed": bool(booking.driver_completed_at),
                    "both_confirmed": bool(booking.passenger_completed_at and booking.driver_completed_at),
                },
                "payout": None if payout is None else {
                    "id": payout.pk, "amount": str(payout.amount),
                    "platform_fee": str(payout.platform_fee),
                    "upi_id_snapshot": payout.upi_id_snapshot,
                    "status": payout.status, "test_mode": True,
                    "created_now": created,
                    "note": "Simulated ledger only. No UPI transfer was sent.",
                },
            })
        return Response({"detail": "Use outcome=succeeded, failed, or confirm_completion."}, status=400)


class BookingTestPayoutListView(ListAPIView):
    permission_classes = [IsAuthenticated, IsVerifiedDriver]

    def get_queryset(self):
        return DriverPayoutTestRecord.objects.filter(driver=self.request.user).select_related("booking", "booking__journey")
    
    def list(self, request, *args, **kwargs):
        data = [{
            "booking_id": item.booking_id,
            "journey_id": item.booking.journey_id,
            "driver_amount": str(item.amount),
            "platform_fee": str(item.platform_fee),
            "upi_id_snapshot": item.upi_id_snapshot,
            "status": item.status,
            "test_mode": True,
            "note": "Simulated ledger only; no money transferred.",
        } for item in self.get_queryset()]
        return Response(data)
