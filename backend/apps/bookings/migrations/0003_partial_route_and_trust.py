import django.core.validators
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("bookings", "0002_booking_completion_confirmations"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="BookingRouteSegment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("pickup_stop_index", models.PositiveSmallIntegerField()),
                ("dropoff_stop_index", models.PositiveSmallIntegerField()),
                ("pickup_name", models.CharField(max_length=200)),
                ("dropoff_name", models.CharField(max_length=200)),
                ("pickup_latitude", models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                ("pickup_longitude", models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                ("dropoff_latitude", models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                ("dropoff_longitude", models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                ("pickup_source", models.CharField(choices=[("journey_stop", "Published journey stop"), ("nearby_request", "Passenger nearby-point request")], default="journey_stop", max_length=20)),
                ("dropoff_source", models.CharField(choices=[("journey_stop", "Published journey stop"), ("nearby_request", "Passenger nearby-point request")], default="journey_stop", max_length=20)),
                ("segment_distance_km", models.DecimalField(decimal_places=2, max_digits=8)),
                ("driver_amount_per_passenger", models.DecimalField(decimal_places=2, max_digits=9)),
                ("platform_fee_per_passenger", models.DecimalField(decimal_places=2, max_digits=9)),
                ("passenger_total_per_passenger", models.DecimalField(decimal_places=2, max_digits=9)),
                ("nearby_points_approved", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("booking", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="route_segment", to="bookings.booking")),
            ],
        ),
        migrations.CreateModel(
            name="BookingRating",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("stars", models.PositiveSmallIntegerField(validators=[django.core.validators.MinValueValidator(1), django.core.validators.MaxValueValidator(5)])),
                ("comment", models.CharField(blank=True, max_length=1000)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("booking", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="ratings", to="bookings.booking")),
                ("reviewee", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="received_booking_ratings", to=settings.AUTH_USER_MODEL)),
                ("reviewer", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="given_booking_ratings", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ("-created_at",)},
        ),
        migrations.AddConstraint(
            model_name="bookingrating",
            constraint=models.UniqueConstraint(fields=("booking", "reviewer"), name="one_rating_per_booking_reviewer"),
        ),
        migrations.CreateModel(
            name="BookingDispute",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("category", models.CharField(max_length=40)),
                ("description", models.TextField(max_length=4000)),
                ("status", models.CharField(choices=[("open", "Open"), ("under_review", "Under review"), ("resolved", "Resolved"), ("rejected", "Rejected")], default="open", max_length=16)),
                ("resolution_note", models.CharField(blank=True, max_length=2000)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("resolved_at", models.DateTimeField(blank=True, null=True)),
                ("booking", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="disputes", to="bookings.booking")),
                ("opened_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="opened_booking_disputes", to=settings.AUTH_USER_MODEL)),
                ("resolved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="resolved_booking_disputes", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ("-created_at",)},
        ),
        migrations.CreateModel(
            name="BookingCancellationSettlement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("amount_paid", models.DecimalField(decimal_places=2, max_digits=11)),
                ("refund_percent", models.DecimalField(decimal_places=2, max_digits=5)),
                ("refund_amount", models.DecimalField(decimal_places=2, max_digits=11)),
                ("retained_amount", models.DecimalField(decimal_places=2, max_digits=11)),
                ("retained_allocation_status", models.CharField(default="pending_policy", max_length=24)),
                ("provider_refund_id", models.CharField(blank=True, max_length=100)),
                ("refund_status", models.CharField(default="calculated", max_length=20)),
                ("reason", models.CharField(blank=True, max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("booking", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="cancellation_settlement", to="bookings.booking")),
                ("cancelled_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="booking_cancellation_settlements", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ("-created_at",)},
        ),
    ]
