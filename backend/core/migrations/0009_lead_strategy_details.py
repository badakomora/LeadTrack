from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0008_product_categories"),
    ]

    operations = [
        migrations.AddField(
            model_name="lead",
            name="strategy_details",
            field=models.TextField(blank=True, help_text="How, when and where the lead came from, for example the fair name, date and booth.", verbose_name="lead source details"),
        ),
    ]
