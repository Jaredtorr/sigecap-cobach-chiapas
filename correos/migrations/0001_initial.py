import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("personal", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SolicitudCorreo",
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
                ("folio", models.CharField(editable=False, max_length=20, unique=True)),
                (
                    "tipo",
                    models.CharField(
                        choices=[
                            ("ALTA", "Creación de cuenta nueva"),
                            ("REACTIVACION", "Reactivación de cuenta"),
                            ("RESTABLECER", "Restablecimiento de contraseña"),
                            ("BAJA", "Baja de cuenta"),
                        ],
                        default="ALTA",
                        max_length=15,
                        verbose_name="Tipo de solicitud",
                    ),
                ),
                (
                    "correo_propuesto",
                    models.EmailField(
                        blank=True, max_length=254, verbose_name="Correo propuesto"
                    ),
                ),
                (
                    "solicitante",
                    models.CharField(
                        help_text="Nombre o área que hace la solicitud (dirección del plantel, coordinación, etc.).",
                        max_length=150,
                        verbose_name="Quién solicita",
                    ),
                ),
                (
                    "oficio",
                    models.CharField(
                        blank=True, max_length=60, verbose_name="Número de oficio"
                    ),
                ),
                (
                    "fecha_solicitud",
                    models.DateField(default=django.utils.timezone.localdate),
                ),
                (
                    "estado",
                    models.CharField(
                        choices=[
                            ("PENDIENTE", "Pendiente"),
                            ("EN_PROCESO", "En proceso"),
                            ("ATENDIDA", "Atendida"),
                            ("CANCELADA", "Cancelada"),
                        ],
                        db_index=True,
                        default="PENDIENTE",
                        max_length=12,
                    ),
                ),
                (
                    "correo_asignado",
                    models.EmailField(
                        blank=True, max_length=254, verbose_name="Correo asignado"
                    ),
                ),
                ("observaciones", models.TextField(blank=True)),
                ("fecha_atencion", models.DateTimeField(blank=True, null=True)),
                ("creada", models.DateTimeField(auto_now_add=True)),
                ("actualizada", models.DateTimeField(auto_now=True)),
                (
                    "atendida_por",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "registrada_por",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "trabajador",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="solicitudes_correo",
                        to="personal.trabajador",
                    ),
                ),
            ],
            options={
                "verbose_name": "solicitud de correo",
                "verbose_name_plural": "solicitudes de correo",
                "ordering": ["-creada"],
            },
        ),
        migrations.CreateModel(
            name="HistorialSolicitud",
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
                    "estado_anterior",
                    models.CharField(
                        blank=True,
                        choices=[
                            ("PENDIENTE", "Pendiente"),
                            ("EN_PROCESO", "En proceso"),
                            ("ATENDIDA", "Atendida"),
                            ("CANCELADA", "Cancelada"),
                        ],
                        max_length=12,
                    ),
                ),
                (
                    "estado_nuevo",
                    models.CharField(
                        choices=[
                            ("PENDIENTE", "Pendiente"),
                            ("EN_PROCESO", "En proceso"),
                            ("ATENDIDA", "Atendida"),
                            ("CANCELADA", "Cancelada"),
                        ],
                        max_length=12,
                    ),
                ),
                ("comentario", models.TextField(blank=True)),
                ("fecha", models.DateTimeField(auto_now_add=True)),
                (
                    "usuario",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "solicitud",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="historial",
                        to="correos.solicitudcorreo",
                    ),
                ),
            ],
            options={
                "verbose_name": "movimiento de solicitud",
                "verbose_name_plural": "historial de solicitudes",
                "ordering": ["fecha", "id"],
            },
        ),
    ]
