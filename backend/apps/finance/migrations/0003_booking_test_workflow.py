from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import uuid


class Migration(migrations.Migration):
    dependencies = [
        ("bookings", "0001_initial"),
        ("drivers", "0004_vehicle_category_and_review_rules"),
        ("finance", "0002_razorpay_payment"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="driverprofile",
            name="upi_id",
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name="booking",
            name="passenger_completed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="booking",
            name="driver_completed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name="BookingTestPayment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("reference", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("driver_amount", models.DecimalField(decimal_places=2, max_digits=11)),
                ("platform_fee", models.DecimalField(decimal_places=2, max_digits=11)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=11)),
                ("currency", models.CharField(default="INR", max_length=3)),
                ("status", models.CharField(choices=[("created", "Awaiting simulated payment"), ("succeeded", "Simulated payment successful"), ("failed", "Simulated payment failed")], default="created", max_length=12)),
                ("failure_note", models.CharField(blank=True, max_length=300)),
                ("test_mode", models.BooleanField(default=True, editable=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("booking", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="payments", to="bookings.booking")),
            ],
            options={"ordering": ("-created_at",)},
        ),
        migrations.AddConstraint(
            model_name="bookingtestpayment",
            constraint=models.UniqueConstraint(condition=models.Q(("status__in", ("created", "succeeded"))), fields=("booking",), name="one_open_booking_test_payment"),
        ),
        migrations.CreateModel(
            name="DriverPayoutTestRecord",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("upi_id_snapshot", models.CharField(blank=True, max_length=100)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=11)),
                ("platform_fee", models.DecimalField(decimal_places=2, max_digits=11)),
                ("status", models.CharField(choices=[("ready_test", "Ready in test ledger")], default="ready_test", max_length=16)),
                ("test_mode", models.BooleanField(default=True, editable=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("booking", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="test_payout", to="bookings.booking")),
                ("driver", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="test_driver_payouts", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ("-created_at",)},
        ),
    ]
