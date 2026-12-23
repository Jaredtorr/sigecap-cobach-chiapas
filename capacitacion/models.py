import uuid
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.utils import timezone

from personal.models import Trabajador


MAX_DIAS_CURSO = 366
MAX_SESIONES = 200
MAX_HORAS = 1000
MAX_CUPO = 5000
ANIO_MIN, ANIO_MAX = 2000, 2100


class Curso(models.Model):
    """Curso de capacitación impartido por el Departamento."""

    class Modalidad(models.TextChoices):
        PRESENCIAL = "PRESENCIAL", "Presencial"
        EN_LINEA = "EN_LINEA", "En línea"
        MIXTA = "MIXTA", "Mixta"

    class Estado(models.TextChoices):
        PROGRAMADO = "PROGRAMADO", "Programado"
        EN_CURSO = "EN_CURSO", "En curso"
        CONCLUIDO = "CONCLUIDO", "Concluido"
        CANCELADO = "CANCELADO", "Cancelado"

    class TipoConstancia(models.TextChoices):
        ACREDITACION = "ACREDITACION", "Constancia de acreditación"
        PARTICIPACION = "PARTICIPACION", "Constancia de participación"

    clave = models.CharField(max_length=20, unique=True, editable=False)
    nombre = models.CharField("Nombre del curso", max_length=200)
    objetivo = models.TextField()
    descripcion = models.TextField("Descripción", blank=True)
    modalidad = models.CharField(max_length=12, choices=Modalidad.choices, default=Modalidad.PRESENCIAL)
    fecha_inicio = models.DateField()
    fecha_fin = models.DateField("Fecha de término")
    horario = models.CharField(max_length=120, help_text="Ej. Lunes a viernes de 10:00 a 12:00 h")
    duracion_horas = models.PositiveIntegerField("Duración (horas)", validators=[MinValueValidator(1), MaxValueValidator(MAX_HORAS)])
    sede = models.CharField("Sede o enlace", max_length=200, blank=True, help_text="Lugar donde se imparte o enlace de la videollamada.")
    responsable = models.CharField(max_length=150, help_text="Persona o área responsable del curso.")
    instructor = models.CharField("Instructor(a)", max_length=150)
    cupo = models.PositiveIntegerField("Cupo máximo", null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(MAX_CUPO)], help_text="Vacío = sin límite.")
    dirigido_a = models.CharField(
        "Dirigido a", max_length=15, default="TODOS",
        choices=[("TODOS", "Todo el personal"), ("DOCENTE", "Personal docente"), ("ADMINISTRATIVO", "Personal administrativo")],
    )
    asistencia_minima = models.PositiveIntegerField(
        "Asistencia mínima para acreditar (%)", default=80, validators=[MinValueValidator(1), MaxValueValidator(100)],
    )
    tipo_constancia = models.CharField(max_length=15, choices=TipoConstancia.choices, default=TipoConstancia.ACREDITACION)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PROGRAMADO, db_index=True)
    creado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "curso"
        verbose_name_plural = "cursos de capacitación"
        ordering = ["-fecha_inicio"]

    def __str__(self):
        return f"{self.clave} · {self.nombre}"

    def clean(self):
        if self.fecha_inicio and self.fecha_fin:
            if self.fecha_fin < self.fecha_inicio:
                raise ValidationError({"fecha_fin": "La fecha de término no puede ser anterior a la de inicio."})
            # Límite razonable: evita errores de captura (año 9999) y que se generen miles de sesiones.
            if (self.fecha_fin - self.fecha_inicio).days > MAX_DIAS_CURSO:
                raise ValidationError({"fecha_fin": f"Un curso no puede durar más de {MAX_DIAS_CURSO} días."})
        if self.fecha_inicio and not (ANIO_MIN <= self.fecha_inicio.year <= ANIO_MAX):
            raise ValidationError({"fecha_inicio": f"Indica un año entre {ANIO_MIN} y {ANIO_MAX}."})

    def save(self, *args, **kwargs):
        if not self.clave:
            from core.models import asegurar_consecutivo, siguiente_consecutivo, ultimo_numero

            prefijo = f"CAP-{(self.fecha_inicio or timezone.localdate()).year}-"
            inicial = lambda: ultimo_numero(Curso.objects, "clave", prefijo)  # noqa: E731
            asegurar_consecutivo(prefijo, inicial)
            with transaction.atomic():
                n = siguiente_consecutivo(prefijo, inicial)
                self.clave = f"{prefijo}{n:03d}"
                super().save(*args, **kwargs)
                return
        super().save(*args, **kwargs)

    @property
    def inscritos_activos(self):
        return self.inscripciones.filter(estado=Inscripcion.Estado.INSCRITO)

    @property
    def lugares_disponibles(self):
        return None if self.cupo is None else max(0, self.cupo - self.inscritos_activos.count())

    @property
    def periodo(self) -> str:
        if self.fecha_inicio == self.fecha_fin:
            return self.fecha_inicio.strftime("%d/%m/%Y")
        return f"{self.fecha_inicio:%d/%m/%Y} al {self.fecha_fin:%d/%m/%Y}"

    def generar_sesiones(self, dias_semana: list[int]) -> int:
        """Crea una sesión por cada día del periodo que caiga en `dias_semana` (0 = lunes). Tope: MAX_SESIONES."""
        existentes = set(self.sesiones.values_list("fecha", flat=True))
        lugares = MAX_SESIONES - len(existentes)
        nuevas, dia = [], self.fecha_inicio
        while dia <= self.fecha_fin and len(nuevas) < lugares:
            if dia.weekday() in dias_semana and dia not in existentes:
                nuevas.append(Sesion(curso=self, fecha=dia))
            dia += timedelta(days=1)
        Sesion.objects.bulk_create(nuevas, ignore_conflicts=True)
        return len(nuevas)


class Sesion(models.Model):
    """Cada día o sesión del curso en que se toma asistencia."""

    curso = models.ForeignKey(Curso, on_delete=models.CASCADE, related_name="sesiones")
    fecha = models.DateField()
    tema = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "sesión"
        verbose_name_plural = "sesiones"
        ordering = ["fecha"]
        constraints = [models.UniqueConstraint(fields=["curso", "fecha"], name="sesion_unica_por_dia")]

    def __str__(self):
        return f"{self.curso.clave} · {self.fecha:%d/%m/%Y}"


class Inscripcion(models.Model):
    class Estado(models.TextChoices):
        INSCRITO = "INSCRITO", "Inscrito"
        BAJA = "BAJA", "Baja"

    curso = models.ForeignKey(Curso, on_delete=models.CASCADE, related_name="inscripciones")
    trabajador = models.ForeignKey(Trabajador, on_delete=models.PROTECT, related_name="inscripciones")
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.INSCRITO)
    fecha_inscripcion = models.DateTimeField(auto_now_add=True)
    inscrito_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        verbose_name = "inscripción"
        verbose_name_plural = "inscripciones"
        ordering = ["trabajador__primer_apellido", "trabajador__nombre"]
        # Evita inscribir dos veces a la misma persona en el mismo curso.
        constraints = [models.UniqueConstraint(fields=["curso", "trabajador"], name="inscripcion_unica")]

    def __str__(self):
        return f"{self.trabajador.nombre_completo} en {self.curso.clave}"

    # -- Asistencia y acreditación ------------------------------------------------
    def resumen_asistencia(self, total_sesiones: int | None = None, presentes: int | None = None) -> dict:
        total = total_sesiones if total_sesiones is not None else self.curso.sesiones.count()
        presentes = presentes if presentes is not None else self.asistencias.filter(presente=True).count()
        porcentaje = round(presentes * 100 / total) if total else 0
        return {"total": total, "presentes": presentes, "porcentaje": porcentaje,
                "acredita": self.estado == self.Estado.INSCRITO and total > 0 and porcentaje >= self.curso.asistencia_minima}

    @property
    def acredita(self) -> bool:
        return self.resumen_asistencia()["acredita"]


class Asistencia(models.Model):
    sesion = models.ForeignKey(Sesion, on_delete=models.CASCADE, related_name="asistencias")
    inscripcion = models.ForeignKey(Inscripcion, on_delete=models.CASCADE, related_name="asistencias")
    presente = models.BooleanField(default=False)
    registrado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    registrado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "asistencia"
        verbose_name_plural = "asistencias"
        constraints = [models.UniqueConstraint(fields=["sesion", "inscripcion"], name="asistencia_unica")]


class Constancia(models.Model):
    """Constancia emitida. Guarda una copia de los datos para que no cambie si se edita el curso."""

    folio = models.CharField(max_length=30, unique=True, editable=False)
    codigo_verificacion = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    inscripcion = models.OneToOneField(Inscripcion, on_delete=models.PROTECT, related_name="constancia")
    tipo = models.CharField(max_length=15, choices=Curso.TipoConstancia.choices)
    nombre_participante = models.CharField(max_length=250)
    nombre_curso = models.CharField(max_length=200)
    duracion_horas = models.PositiveIntegerField()
    periodo = models.CharField(max_length=60)
    modalidad = models.CharField(max_length=30)
    porcentaje_asistencia = models.PositiveIntegerField()
    emitida = models.DateTimeField(auto_now_add=True)
    emitida_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    vigente = models.BooleanField(default=True, help_text="Una constancia cancelada aparece como no válida al verificarla.")
    motivo_cancelacion = models.CharField(max_length=250, blank=True)

    class Meta:
        verbose_name = "constancia"
        verbose_name_plural = "constancias"
        ordering = ["-emitida"]

    def __str__(self):
        return f"{self.folio} · {self.nombre_participante}"

    @staticmethod
    def _prefijo_folio() -> str:
        return f"COBACH-DTEPD-{timezone.localdate().year}-"

    @classmethod
    def emitir(cls, inscripcion: Inscripcion, usuario) -> "Constancia":
        """Emite la constancia si el participante cumple los requisitos (una sola por inscripción)."""
        from core.models import asegurar_consecutivo, ultimo_numero

        prefijo = cls._prefijo_folio()
        asegurar_consecutivo(prefijo, lambda: ultimo_numero(cls.objects, "folio", prefijo))
        return cls._emitir(inscripcion, usuario)

    @classmethod
    @transaction.atomic
    def _emitir(cls, inscripcion: Inscripcion, usuario) -> "Constancia":
        from core.models import siguiente_consecutivo, ultimo_numero

        # Bloquea la inscripción: si dos usuarios emiten la misma constancia a la vez, solo se crea una.
        Inscripcion.objects.select_for_update().filter(pk=inscripcion.pk).first()
        existente = cls.objects.filter(inscripcion=inscripcion).first()
        if existente:
            return existente
        resumen = inscripcion.resumen_asistencia()
        if not resumen["acredita"]:
            raise ValidationError(
                f"{inscripcion.trabajador.nombre_completo} no cumple el requisito de asistencia "
                f"({resumen['porcentaje']} % de {inscripcion.curso.asistencia_minima} % requerido)."
            )
        curso = inscripcion.curso
        prefijo = cls._prefijo_folio()
        n = siguiente_consecutivo(prefijo, lambda: ultimo_numero(cls.objects, "folio", prefijo))
        return cls.objects.create(
            folio=f"{prefijo}{n:05d}",
            inscripcion=inscripcion,
            tipo=curso.tipo_constancia,
            nombre_participante=inscripcion.trabajador.nombre_completo,
            nombre_curso=curso.nombre,
            duracion_horas=curso.duracion_horas,
            periodo=curso.periodo,
            modalidad=curso.get_modalidad_display(),
            porcentaje_asistencia=resumen["porcentaje"],
            emitida_por=usuario,
        )
