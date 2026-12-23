import django.core.validators
import django.db.models.deletion
import uuid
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
            name="Curso",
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
                ("clave", models.CharField(editable=False, max_length=20, unique=True)),
                (
                    "nombre",
                    models.CharField(max_length=200, verbose_name="Nombre del curso"),
                ),
                ("objetivo", models.TextField()),
                (
                    "descripcion",
                    models.TextField(blank=True, verbose_name="Descripción"),
                ),
                (
                    "modalidad",
                    models.CharField(
                        choices=[
                            ("PRESENCIAL", "Presencial"),
                            ("EN_LINEA", "En línea"),
                            ("MIXTA", "Mixta"),
                        ],
                        default="PRESENCIAL",
                        max_length=12,
                    ),
                ),
                ("fecha_inicio", models.DateField()),
                ("fecha_fin", models.DateField(verbose_name="Fecha de término")),
                (
                    "horario",
                    models.CharField(
                        help_text="Ej. Lunes a viernes de 10:00 a 12:00 h",
                        max_length=120,
                    ),
                ),
                (
                    "duracion_horas",
                    models.PositiveIntegerField(
                        validators=[django.core.validators.MinValueValidator(1)],
                        verbose_name="Duración (horas)",
                    ),
                ),
                (
                    "sede",
                    models.CharField(
                        blank=True,
                        help_text="Lugar donde se imparte o enlace de la videollamada.",
                        max_length=200,
                        verbose_name="Sede o enlace",
                    ),
                ),
                (
                    "responsable",
                    models.CharField(
                        help_text="Persona o área responsable del curso.",
                        max_length=150,
                    ),
                ),
                (
                    "instructor",
                    models.CharField(max_length=150, verbose_name="Instructor(a)"),
                ),
                (
                    "cupo",
                    models.PositiveIntegerField(
                        blank=True,
                        help_text="Vacío = sin límite.",
                        null=True,
                        verbose_name="Cupo máximo",
                    ),
                ),
                (
                    "dirigido_a",
                    models.CharField(
                        choices=[
                            ("TODOS", "Todo el personal"),
                            ("DOCENTE", "Personal docente"),
                            ("ADMINISTRATIVO", "Personal administrativo"),
                        ],
                        default="TODOS",
                        max_length=15,
                        verbose_name="Dirigido a",
                    ),
                ),
                (
                    "asistencia_minima",
                    models.PositiveIntegerField(
                        default=80,
                        validators=[
                            django.core.validators.MinValueValidator(1),
                            django.core.validators.MaxValueValidator(100),
                        ],
                        verbose_name="Asistencia mínima para acreditar (%)",
                    ),
                ),
                (
                    "tipo_constancia",
                    models.CharField(
                        choices=[
                            ("ACREDITACION", "Constancia de acreditación"),
                            ("PARTICIPACION", "Constancia de participación"),
                        ],
                        default="ACREDITACION",
                        max_length=15,
                    ),
                ),
                (
                    "estado",
                    models.CharField(
                        choices=[
                            ("PROGRAMADO", "Programado"),
                            ("EN_CURSO", "En curso"),
                            ("CONCLUIDO", "Concluido"),
                            ("CANCELADO", "Cancelado"),
                        ],
                        db_index=True,
                        default="PROGRAMADO",
                        max_length=12,
                    ),
                ),
                ("creado", models.DateTimeField(auto_now_add=True)),
                ("actualizado", models.DateTimeField(auto_now=True)),
                (
                    "creado_por",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "curso",
                "verbose_name_plural": "cursos de capacitación",
                "ordering": ["-fecha_inicio"],
            },
        ),
        migrations.CreateModel(
            name="Inscripcion",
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
                    "estado",
                    models.CharField(
                        choices=[("INSCRITO", "Inscrito"), ("BAJA", "Baja")],
                        default="INSCRITO",
                        max_length=10,
                    ),
                ),
                ("fecha_inscripcion", models.DateTimeField(auto_now_add=True)),
                (
                    "curso",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="inscripciones",
                        to="capacitacion.curso",
                    ),
                ),
                (
                    "inscrito_por",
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
                        related_name="inscripciones",
                        to="personal.trabajador",
                    ),
                ),
            ],
            options={
                "verbose_name": "inscripción",
                "verbose_name_plural": "inscripciones",
                "ordering": ["trabajador__primer_apellido", "trabajador__nombre"],
            },
        ),
        migrations.CreateModel(
            name="Constancia",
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
                ("folio", models.CharField(editable=False, max_length=30, unique=True)),
                (
                    "codigo_verificacion",
                    models.UUIDField(default=uuid.uuid4, editable=False, unique=True),
                ),
                (
                    "tipo",
                    models.CharField(
                        choices=[
                            ("ACREDITACION", "Constancia de acreditación"),
                            ("PARTICIPACION", "Constancia de participación"),
                        ],
                        max_length=15,
                    ),
                ),
                ("nombre_participante", models.CharField(max_length=250)),
                ("nombre_curso", models.CharField(max_length=200)),
                ("duracion_horas", models.PositiveIntegerField()),
                ("periodo", models.CharField(max_length=60)),
                ("modalidad", models.CharField(max_length=30)),
                ("porcentaje_asistencia", models.PositiveIntegerField()),
                ("emitida", models.DateTimeField(auto_now_add=True)),
                (
                    "vigente",
                    models.BooleanField(
                        default=True,
                        help_text="Una constancia cancelada aparece como no válida al verificarla.",
                    ),
                ),
                ("motivo_cancelacion", models.CharField(blank=True, max_length=250)),
                (
                    "emitida_por",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "inscripcion",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="constancia",
                        to="capacitacion.inscripcion",
                    ),
                ),
            ],
            options={
                "verbose_name": "constancia",
                "verbose_name_plural": "constancias",
                "ordering": ["-emitida"],
            },
        ),
        migrations.CreateModel(
            name="Sesion",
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
                ("fecha", models.DateField()),
                ("tema", models.CharField(blank=True, max_length=200)),
                (
                    "curso",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="sesiones",
                        to="capacitacion.curso",
                    ),
                ),
            ],
            options={
                "verbose_name": "sesión",
                "verbose_name_plural": "sesiones",
                "ordering": ["fecha"],
            },
        ),
        migrations.CreateModel(
            name="Asistencia",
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
                ("presente", models.BooleanField(default=False)),
                ("registrado", models.DateTimeField(auto_now=True)),
                (
                    "registrado_por",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "inscripcion",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="asistencias",
                        to="capacitacion.inscripcion",
                    ),
                ),
                (
                    "sesion",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="asistencias",
                        to="capacitacion.sesion",
                    ),
                ),
            ],
            options={
                "verbose_name": "asistencia",
                "verbose_name_plural": "asistencias",
            },
        ),
        migrations.AddConstraint(
            model_name="inscripcion",
            constraint=models.UniqueConstraint(
                fields=("curso", "trabajador"), name="inscripcion_unica"
            ),
        ),
        migrations.AddConstraint(
            model_name="sesion",
            constraint=models.UniqueConstraint(
                fields=("curso", "fecha"), name="sesion_unica_por_dia"
            ),
        ),
        migrations.AddConstraint(
            model_name="asistencia",
            constraint=models.UniqueConstraint(
                fields=("sesion", "inscripcion"), name="asistencia_unica"
            ),
        ),
    ]
