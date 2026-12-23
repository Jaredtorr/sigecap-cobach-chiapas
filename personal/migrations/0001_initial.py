import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="CoordinacionZona",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("clave", models.CharField(max_length=20, unique=True)),
                ("nombre", models.CharField(max_length=150, unique=True)),
                (
                    "sede",
                    models.CharField(blank=True, max_length=120, verbose_name="Sede"),
                ),
                ("activo", models.BooleanField(default=True)),
            ],
            options={
                "verbose_name": "coordinación de zona",
                "verbose_name_plural": "coordinaciones de zona",
                "ordering": ["clave"],
            },
        ),
        migrations.CreateModel(
            name="CentroEducativo",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("clave", models.CharField(max_length=20, unique=True)),
                ("nombre", models.CharField(max_length=150)),
                (
                    "tipo",
                    models.CharField(
                        choices=[
                            ("PLANTEL", "Plantel"),
                            ("CEMSAD", "CEMSaD"),
                            ("COORDINACION", "Coordinación de zona"),
                            ("OFICINAS", "Oficinas centrales"),
                        ],
                        default="PLANTEL",
                        max_length=15,
                    ),
                ),
                ("municipio", models.CharField(blank=True, max_length=100)),
                ("activo", models.BooleanField(default=True)),
                (
                    "coordinacion",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="centros",
                        to="personal.coordinacionzona",
                        verbose_name="coordinación de zona",
                    ),
                ),
            ],
            options={
                "verbose_name": "centro educativo",
                "verbose_name_plural": "centros educativos",
                "ordering": ["clave"],
            },
        ),
        migrations.CreateModel(
            name="Trabajador",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "numero_empleado",
                    models.CharField(
                        max_length=20,
                        unique=True,
                        validators=[
                            django.core.validators.RegexValidator(
                                "^[A-Za-z0-9-]+$", "Solo letras, números y guiones."
                            )
                        ],
                        verbose_name="Número de empleado",
                    ),
                ),
                ("nombre", models.CharField(max_length=100, verbose_name="Nombre(s)")),
                ("primer_apellido", models.CharField(max_length=80)),
                ("segundo_apellido", models.CharField(blank=True, max_length=80)),
                (
                    "genero",
                    models.CharField(
                        choices=[("H", "Hombre"), ("M", "Mujer")],
                        max_length=1,
                        verbose_name="Género",
                    ),
                ),
                (
                    "tipo_personal",
                    models.CharField(
                        choices=[
                            ("DOCENTE", "Docente"),
                            ("ADMINISTRATIVO", "Administrativo"),
                        ],
                        max_length=15,
                        verbose_name="Tipo de personal",
                    ),
                ),
                ("puesto", models.CharField(blank=True, max_length=120)),
                ("correo_personal", models.EmailField(blank=True, max_length=254)),
                (
                    "telefono",
                    models.CharField(
                        blank=True, max_length=20, verbose_name="Teléfono"
                    ),
                ),
                (
                    "correo_institucional",
                    models.EmailField(
                        blank=True,
                        help_text="Se llena automáticamente cuando se atiende su solicitud de cuenta.",
                        max_length=254,
                        null=True,
                        unique=True,
                        verbose_name="Correo institucional",
                    ),
                ),
                ("activo", models.BooleanField(default=True)),
                ("creado", models.DateTimeField(auto_now_add=True)),
                ("actualizado", models.DateTimeField(auto_now=True)),
                (
                    "centro",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="trabajadores",
                        to="personal.centroeducativo",
                        verbose_name="centro educativo",
                    ),
                ),
            ],
            options={
                "verbose_name": "trabajador",
                "verbose_name_plural": "padrón de personal",
                "ordering": ["primer_apellido", "segundo_apellido", "nombre"],
                "indexes": [
                    models.Index(
                        fields=["primer_apellido", "nombre"],
                        name="personal_tr_primer__86a182_idx",
                    )
                ],
            },
        ),
    ]
