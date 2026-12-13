from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("bookings", "0004_expand_refund_status"),
    ]

    operations = [
        migrations.AddField(
            model_name="bookingcancellationsettlement",
            name="driver_retained_amount",
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=11, null=True),
        ),
        migrations.AddField(
            model_name="bookingcancellationsettlement",
            name="platform_retained_amount",
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=11, null=True),
        ),
    ]
