from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("drivers", "0004_vehicle_category_and_review_rules"),
    ]

    operations = [
        migrations.AddField(
            model_name="driverprofile",
            name="upi_id",
            field=models.CharField(blank=True, max_length=100),
        ),
    ]
