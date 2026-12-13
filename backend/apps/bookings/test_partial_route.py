from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase

from .partial_route import (
    calculate_refund,
    confirmed_seats_on_segment,
    prorated_driver_fare,
    segments_overlap,
    validate_segment,
)


class PartialRouteAllocationTests(SimpleTestCase):
    def test_adjacent_segments_do_not_overlap(self):
        self.assertFalse(segments_overlap(0, 1, 1, 3))

    def test_intersecting_segments_overlap(self):
        self.assertTrue(segments_overlap(0, 2, 1, 3))

    def test_segment_bounds_are_forward_and_within_route(self):
        self.assertEqual(validate_segment(0, 2, 3), (0, 2))
        with self.assertRaises(ValueError):
            validate_segment(2, 1, 3)
        with self.assertRaises(ValueError):
            validate_segment(0, 5, 3)

    def test_capacity_counts_only_confirmed_overlapping_bookings(self):
        bookings = [
            SimpleNamespace(status="confirmed", seats_requested=2, pickup_stop_index=0, dropoff_stop_index=2),
            SimpleNamespace(status="confirmed", seats_requested=1, pickup_stop_index=2, dropoff_stop_index=3),
            SimpleNamespace(status="pending", seats_requested=4, pickup_stop_index=0, dropoff_stop_index=3),
        ]
        self.assertEqual(confirmed_seats_on_segment(bookings, 1, 3), 3)

    def test_fare_is_prorated_from_driver_entered_fare(self):
        self.assertEqual(prorated_driver_fare("1000", "25", "100"), Decimal("250.00"))

    def test_refund_tiers_and_driver_cancellation(self):
        self.assertEqual(calculate_refund("1000", 25)["refund_amount"], Decimal("1000.00"))
        self.assertEqual(calculate_refund("1000", 12)["refund_amount"], Decimal("900.00"))
        self.assertEqual(calculate_refund("1000", 2)["refund_amount"], Decimal("500.00"))
        self.assertEqual(calculate_refund("1000", 1, cancelled_by_driver=True)["refund_amount"], Decimal("1000.00"))

    def test_retained_amount_is_not_split_without_policy(self):
        result = calculate_refund("1000", 2)
        self.assertEqual(result["retained_amount"], Decimal("500.00"))
        self.assertEqual(result["retained_allocation"], "pending_policy")
