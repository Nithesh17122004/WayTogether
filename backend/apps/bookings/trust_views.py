from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Booking, BookingDispute, BookingRating


class BookingRatingCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        booking = get_object_or_404(
            Booking.objects.select_related("journey", "passenger"),
            pk=pk,
            status=Booking.Status.CONFIRMED,
        )
        if not booking.passenger_completed_at or not booking.driver_completed_at:
            return Response({"detail": "Both participants must confirm journey completion before ratings are enabled."}, status=409)
        if request.user.id == booking.passenger_id:
            reviewee = booking.journey.driver
        elif request.user.id == booking.journey.driver_id:
            reviewee = booking.passenger
        else:
            return Response({"detail": "Only the driver and passenger can rate this booking."}, status=404)
        try:
            stars = int(request.data.get("stars"))
        except (TypeError, ValueError):
            return Response({"detail": "Provide a star rating from 1 to 5."}, status=400)
        if stars < 1 or stars > 5:
            return Response({"detail": "Star rating must be between 1 and 5."}, status=400)
        comment = str(request.data.get("comment", "")).strip()[:1000]
        try:
            rating = BookingRating.objects.create(
                booking=booking, reviewer=request.user, reviewee=reviewee,
                stars=stars, comment=comment,
            )
        except IntegrityError:
            return Response({"detail": "You have already rated this booking."}, status=409)
        return Response({
            "detail": "Your rating has been submitted.",
            "rating": {"id": rating.pk, "stars": rating.stars, "comment": rating.comment},
        }, status=201)


class BookingDisputeCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        booking = get_object_or_404(
            Booking.objects.select_related("journey"),
            pk=pk,
        )
        if request.user.id not in (booking.passenger_id, booking.journey.driver_id):
            return Response({"detail": "Only booking participants can open a dispute."}, status=404)
        category = str(request.data.get("category", "")).strip()[:40]
        description = str(request.data.get("description", "")).strip()
        if not category or len(description) < 20:
            return Response({"detail": "Choose a dispute category and provide at least 20 characters of detail."}, status=400)
        dispute = BookingDispute.objects.create(
            booking=booking, opened_by=request.user,
            category=category, description=description[:4000],
        )
        return Response({
            "detail": "Dispute submitted to the WayTogether admin team.",
            "dispute_id": dispute.pk,
            "status": dispute.status,
        }, status=201)
