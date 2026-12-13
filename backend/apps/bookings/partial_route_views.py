from decimal import Decimal, ROUND_HALF_UP
from math import asin, cos, radians, sin, sqrt

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.journeys.models import Journey
from .models import Booking, BookingRouteSegment
from .permissions import IsVerifiedDriver, IsVerifiedPassenger
from .partial_route import prorated_driver_fare


def _haversine_km(a, b):
    lon1, lat1 = map(radians, a)
    lon2, lat2 = map(radians, b)
    dlon, dlat = lon2 - lon1, lat2 - lat1
    h = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 6371.0088 * 2 * asin(sqrt(h))


def _route_metrics(geometry):
    if not isinstance(geometry, list) or len(geometry) < 2:
        raise ValueError("This journey does not have route geometry for segment booking.")
    points = []
    cumulative = [0.0]
    for item in geometry:
        if not isinstance(item, list) or len(item) != 2:
            raise ValueError("Journey route geometry is invalid.")
        lon, lat = float(item[0]), float(item[1])
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise ValueError("Journey route geometry is invalid.")
        points.append((lon, lat))
        if len(points) > 1:
            cumulative.append(cumulative[-1] + _haversine_km(points[-2], points[-1]))
    return points, cumulative


def _snap_to_route(point, points, cumulative):
    distances = [_haversine_km(point, route_point) for route_point in points]
    index = min(range(len(distances)), key=distances.__getitem__)
    return index, distances[index], cumulative[index]


class PassengerBookingRouteSegmentView(APIView):
    permission_classes = [IsAuthenticated, IsVerifiedPassenger]

    def post(self, request, pk):
        with transaction.atomic():
            booking = get_object_or_404(
                Booking.objects.select_for_update().select_related("journey"),
                pk=pk, passenger=request.user, status=Booking.Status.PENDING,
            )
            journey = booking.journey
            try:
                points, cumulative = _route_metrics(journey.route_geometry)
                pickup = request.data.get("pickup") or {}
                dropoff = request.data.get("dropoff") or {}
                pickup_name = str(pickup.get("name", "")).strip()[:200]
                dropoff_name = str(dropoff.get("name", "")).strip()[:200]
                if not pickup_name or not dropoff_name:
                    return Response({"detail": "Pickup and drop-off names are required."}, status=400)

                def point_data(value):
                    if not isinstance(value, dict):
                        raise ValueError("Pickup and drop-off must be location objects.")
                    try:
                        lat, lon = float(value["latitude"]), float(value["longitude"])
                    except (KeyError, TypeError, ValueError):
                        raise ValueError("Each pickup/drop-off needs valid latitude and longitude.")
                    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                        raise ValueError("Pickup/drop-off coordinates are outside valid bounds.")
                    return (lon, lat), Decimal(str(lat)), Decimal(str(lon))

                pickup_point, pickup_lat, pickup_lon = point_data(pickup)
                dropoff_point, dropoff_lat, dropoff_lon = point_data(dropoff)
                pickup_index, pickup_offset, pickup_distance = _snap_to_route(pickup_point, points, cumulative)
                dropoff_index, dropoff_offset, dropoff_distance = _snap_to_route(dropoff_point, points, cumulative)
                if pickup_offset > 2 or dropoff_offset > 2:
                    return Response({"detail": "Pickup and drop-off must be within 2 km of the published route."}, status=400)
                if pickup_distance >= dropoff_distance:
                    return Response({"detail": "Drop-off must be later than pickup along the published route."}, status=400)
                whole_distance = Decimal(str(cumulative[-1]))
                segment_distance = Decimal(str(dropoff_distance - pickup_distance)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                fare = prorated_driver_fare(
                    journey.driver_amount_per_passenger, segment_distance, whole_distance
                )
                platform_fee = (fare * Decimal("0.30")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                total = fare + platform_fee
                nearby = pickup_offset > 0.15 or dropoff_offset > 0.15
                segment, _ = BookingRouteSegment.objects.update_or_create(
                    booking=booking,
                    defaults={
                        "pickup_stop_index": pickup_index,
                        "dropoff_stop_index": dropoff_index,
                        "pickup_name": pickup_name,
                        "dropoff_name": dropoff_name,
                        "pickup_latitude": pickup_lat,
                        "pickup_longitude": pickup_lon,
                        "dropoff_latitude": dropoff_lat,
                        "dropoff_longitude": dropoff_lon,
                        "pickup_source": BookingRouteSegment.PointSource.NEARBY_REQUEST if nearby else BookingRouteSegment.PointSource.JOURNEY_STOP,
                        "dropoff_source": BookingRouteSegment.PointSource.NEARBY_REQUEST if nearby else BookingRouteSegment.PointSource.JOURNEY_STOP,
                        "segment_distance_km": segment_distance,
                        "driver_amount_per_passenger": fare,
                        "platform_fee_per_passenger": platform_fee,
                        "passenger_total_per_passenger": total,
                        "nearby_points_approved": not nearby,
                    },
                )
                booking.estimated_contribution_per_passenger = total
                booking.estimated_contribution_total = total * booking.seats_requested
                booking.save(update_fields=["estimated_contribution_per_passenger", "estimated_contribution_total", "updated_at"])
            except (ValueError, TypeError, ArithmeticError) as exc:
                return Response({"detail": str(exc)}, status=400)

        return Response({
            "detail": "Route segment saved. Nearby pickup/drop-off points require driver approval before the booking can be confirmed." if nearby else "Route segment saved.",
            "pickup": segment.pickup_name,
            "dropoff": segment.dropoff_name,
            "distance_km": str(segment.segment_distance_km),
            "driver_amount_per_passenger": str(fare),
            "platform_fee_per_passenger": str(platform_fee),
            "passenger_total_per_passenger": str(total),
            "nearby_points_approved": segment.nearby_points_approved,
        })


class DriverApproveNearbyRoutePointsView(APIView):
    permission_classes = [IsAuthenticated, IsVerifiedDriver]

    def post(self, request, pk):
        with transaction.atomic():
            booking = get_object_or_404(
                Booking.objects.select_for_update().select_related("journey"),
                pk=pk, journey__driver=request.user, status=Booking.Status.PENDING,
            )
            segment = get_object_or_404(BookingRouteSegment.objects.select_for_update(), booking=booking)
            segment.nearby_points_approved = True
            segment.save(update_fields=["nearby_points_approved"])
        return Response({"detail": "Nearby pickup/drop-off points approved. The driver can now confirm the booking."})
