import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="IntentoLogin",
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
                ("usuario", models.CharField(db_index=True, max_length=150)),
                (
                    "ip",
                    models.GenericIPAddressField(blank=True, db_index=True, null=True),
                ),
                ("exitoso", models.BooleanField(default=False)),
                ("fecha", models.DateTimeField(auto_now_add=True, db_index=True)),
            ],
            options={
                "verbose_name": "intento de inicio de sesión",
                "verbose_name_plural": "intentos de inicio de sesión",
                "ordering": ["-fecha"],
            },
        ),
        migrations.CreateModel(
            name="Bitacora",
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
                ("accion", models.CharField(max_length=60)),
                ("modulo", models.CharField(max_length=40)),
                ("descripcion", models.CharField(max_length=300)),
                ("ip", models.GenericIPAddressField(blank=True, null=True)),
                ("fecha", models.DateTimeField(auto_now_add=True, db_index=True)),
                (
                    "usuario",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "registro de bitácora",
                "verbose_name_plural": "bitácora",
                "ordering": ["-fecha"],
            },
        ),
        migrations.CreateModel(
            name="Perfil",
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
                    "area",
                    models.CharField(
                        blank=True, max_length=150, verbose_name="Área o departamento"
                    ),
                ),
                (
                    "debe_cambiar_password",
                    models.BooleanField(
                        default=True,
                        help_text="Se pide al iniciar sesión por primera vez o después de que un administrador la restablece.",
                        verbose_name="Debe cambiar su contraseña",
                    ),
                ),
                (
                    "usuario",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="perfil",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "perfil de usuario",
                "verbose_name_plural": "perfiles de usuario",
            },
        ),
    ]
