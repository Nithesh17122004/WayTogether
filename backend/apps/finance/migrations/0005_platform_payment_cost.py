from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("bookings", "0002_booking_completion_confirmations"),
        ("finance", "0004_booking_razorpay_checkout"),
    ]

    operations = [
        migrations.CreateModel(
            name="PlatformPaymentCost",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("gateway_fee", models.DecimalField(decimal_places=2, default=0, max_digits=11)),
                ("gateway_fee_tax", models.DecimalField(decimal_places=2, default=0, max_digits=11)),
                ("payout_fee", models.DecimalField(decimal_places=2, default=0, max_digits=11)),
                ("payout_fee_tax", models.DecimalField(decimal_places=2, default=0, max_digits=11)),
                ("status", models.CharField(choices=[("estimated", "Estimated"), ("confirmed", "Confirmed by provider")], default="estimated", max_length=12)),
                ("currency", models.CharField(default="INR", max_length=3)),
                ("notes", models.CharField(blank=True, max_length=300)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("payment", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="platform_cost", to="finance.bookingrazorpaypayment")),
            ],
            options={"ordering": ("-created_at",)},
        ),
    ]
