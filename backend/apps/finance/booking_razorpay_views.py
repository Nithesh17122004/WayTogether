from django.conf import settings
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bookings.models import Booking
from apps.finance.models import BookingRazorpayPayment, PlatformPaymentCost
from apps.finance.permissions import IsVerifiedPassenger
from apps.finance.razorpay_gateway import (
    RazorpayGatewayError, RazorpayNotConfigured, create_booking_order,
    verify_and_capture_booking_payment,
)


class BookingRazorpayOrderView(APIView):
    permission_classes = [IsAuthenticated, IsVerifiedPassenger]
    throttle_scope = "finance_action"

    def post(self, request, booking_id):
        booking = get_object_or_404(
            Booking.objects.select_related("journey", "passenger"),
            pk=booking_id, passenger=request.user, status=Booking.Status.CONFIRMED,
        )
        if BookingRazorpayPayment.objects.filter(
            booking=booking, status=BookingRazorpayPayment.Status.CAPTURED
        ).exists():
            return Response({"detail": "This booking has already been paid."}, status=409)
        amount = booking.journey.passenger_total_per_passenger * booking.seats_requested
        try:
            with transaction.atomic():
                booking = Booking.objects.select_for_update().select_related("journey").get(pk=booking.pk)
                payment = BookingRazorpayPayment.objects.filter(
                    booking=booking, status=BookingRazorpayPayment.Status.CREATED
                ).first()
                if payment is None:
                    order = create_booking_order(booking=booking, amount=amount)
                    payment = BookingRazorpayPayment.objects.create(
                        booking=booking, order_id=order["id"], amount=amount, currency="INR"
                    )
        except RazorpayNotConfigured as exc:
            return Response({"detail": str(exc)}, status=503)
        except RazorpayGatewayError as exc:
            return Response({"detail": str(exc)}, status=502)
        except IntegrityError:
            payment = BookingRazorpayPayment.objects.filter(
                booking=booking, status=BookingRazorpayPayment.Status.CREATED
            ).first()
            if payment is None:
                return Response({"detail": "Could not create a checkout order. Please retry."}, status=503)
        return Response({
            "detail": "Razorpay Test Mode checkout is ready. No real money will be charged.",
            "key_id": settings.RAZORPAY_KEY_ID,
            "order": {"id": payment.order_id, "amount": int(payment.amount * 100), "currency": payment.currency},
            "customer": {"name": request.user.display_name, "email": request.user.email},
            "payment_id": payment.pk,
            "amount_inr": str(payment.amount),
        }, status=201)


class BookingRazorpayVerifyView(APIView):
    permission_classes = [IsAuthenticated, IsVerifiedPassenger]
    throttle_scope = "finance_action"

    def post(self, request, booking_id):
        payment = get_object_or_404(
            BookingRazorpayPayment.objects.select_related("booking", "booking__passenger", "booking__journey"),
            booking_id=booking_id, booking__passenger=request.user,
        )
        order_id = str(request.data.get("razorpay_order_id", "")).strip()
        payment_id = str(request.data.get("razorpay_payment_id", "")).strip()
        signature = str(request.data.get("razorpay_signature", "")).strip()
        if order_id != payment.order_id or not payment_id or not signature:
            return Response({"detail": "Razorpay returned incomplete or mismatched checkout details."}, status=400)
        try:
            payment = verify_and_capture_booking_payment(
                local_payment=payment, gateway_payment_id=payment_id, signature=signature
            )
            # Option A: payment processing fees are borne by WayTogether.
            # Keep the driver amount and passenger checkout price unchanged.
            # This is an estimate until the provider's actual fee statement is reconciled.
            from decimal import Decimal, ROUND_HALF_UP
            gateway_fee = (payment.amount * Decimal("0.02")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            gateway_fee_tax = (gateway_fee * Decimal("0.18")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            PlatformPaymentCost.objects.update_or_create(
                payment=payment,
                defaults={
                    "gateway_fee": gateway_fee,
                    "gateway_fee_tax": gateway_fee_tax,
                    "payout_fee": Decimal("0.00"),
                    "payout_fee_tax": Decimal("0.00"),
                    "status": PlatformPaymentCost.Status.ESTIMATED,
                    "notes": "Illustrative 2% gateway fee + 18% GST. Replace with actual Razorpay settlement fee.",
                },
            )
        except RazorpayNotConfigured as exc:
            return Response({"detail": str(exc)}, status=503)
        except RazorpayGatewayError as exc:
            return Response({"detail": str(exc)}, status=400)
        cost = getattr(payment, "platform_cost", None)
        return Response({
            "detail": "Payment captured and verified in Razorpay Test Mode. Razorpay processing fees are borne by WayTogether; the driver amount and passenger total are unchanged.",
            "payment_status": payment.status,
            "fee_policy": "platform_absorbs",
            "estimated_gateway_fee": str(cost.gateway_fee) if cost else "0.00",
            "estimated_gateway_fee_tax": str(cost.gateway_fee_tax) if cost else "0.00",
            "estimated_net_commission": str(
                (payment.amount - (payment.booking.journey.driver_amount_per_passenger * payment.booking.seats_requested))
                - (cost.total_cost if cost else 0)
            ),
        })


class BookingRazorpayFailureView(APIView):
    permission_classes = [IsAuthenticated, IsVerifiedPassenger]
    throttle_scope = "finance_action"

    def post(self, request, booking_id):
        payment = get_object_or_404(
            BookingRazorpayPayment.objects.select_related("booking"),
            booking_id=booking_id, booking__passenger=request.user,
        )
        if payment.status == BookingRazorpayPayment.Status.CAPTURED:
            return Response({"detail": "A captured payment cannot be marked as failed."}, status=409)
        payment.status = BookingRazorpayPayment.Status.FAILED
        payment.failure_reason = str(request.data.get("failure_reason", "Checkout was not completed."))[:500]
        payment.completed_at = None
        payment.save(update_fields=["status", "failure_reason", "completed_at", "updated_at"])
        return Response({"detail": "Payment attempt recorded as failed. You can retry."})
