from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Consecutivo",
            fields=[
                (
                    "clave",
                    models.CharField(max_length=40, primary_key=True, serialize=False),
                ),
                ("ultimo", models.PositiveIntegerField(default=0)),
            ],
            options={
                "verbose_name": "consecutivo de folios",
                "verbose_name_plural": "consecutivos de folios",
            },
        ),
    ]
