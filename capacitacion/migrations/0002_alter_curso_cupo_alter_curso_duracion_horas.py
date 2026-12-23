import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("capacitacion", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="curso",
            name="cupo",
            field=models.PositiveIntegerField(
                blank=True,
                help_text="Vacío = sin límite.",
                null=True,
                validators=[
                    django.core.validators.MinValueValidator(1),
                    django.core.validators.MaxValueValidator(5000),
                ],
                verbose_name="Cupo máximo",
            ),
        ),
        migrations.AlterField(
            model_name="curso",
            name="duracion_horas",
            field=models.PositiveIntegerField(
                validators=[
                    django.core.validators.MinValueValidator(1),
                    django.core.validators.MaxValueValidator(1000),
                ],
                verbose_name="Duración (horas)",
            ),
        ),
    ]
