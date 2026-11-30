from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("bookings", "0002_booking_completion_confirmations"),
        ("finance", "0003_booking_test_workflow"),
    ]

    operations = [
        migrations.CreateModel(
            name="BookingRazorpayPayment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("order_id", models.CharField(max_length=64, unique=True)),
                ("payment_id", models.CharField(blank=True, max_length=64, null=True, unique=True)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=11)),
                ("currency", models.CharField(default="INR", max_length=3)),
                ("status", models.CharField(choices=[("created", "Order created"), ("captured", "Payment captured"), ("failed", "Payment failed")], default="created", max_length=16)),
                ("test_mode", models.BooleanField(default=True, editable=False)),
                ("failure_reason", models.CharField(blank=True, max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("booking", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="razorpay_checkout_payments", to="bookings.booking")),
            ],
            options={"ordering": ("-created_at",)},
        ),
        migrations.AddConstraint(
            model_name="bookingrazorpaypayment",
            constraint=models.UniqueConstraint(condition=models.Q(("status", "created")), fields=("booking",), name="one_open_booking_razorpay_order"),
        ),
        migrations.AddConstraint(
            model_name="bookingrazorpaypayment",
            constraint=models.UniqueConstraint(condition=models.Q(("status", "captured")), fields=("booking",), name="one_captured_booking_razorpay_payment"),
        ),
    ]
