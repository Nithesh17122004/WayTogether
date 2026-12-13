from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("bookings", "0003_partial_route_and_trust"),
    ]

    operations = [
        migrations.AlterField(
            model_name="bookingcancellationsettlement",
            name="refund_status",
            field=models.CharField(default="calculated", max_length=40),
        ),
    ]
