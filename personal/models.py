from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models


class CoordinacionZona(models.Model):
    clave = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=150, unique=True)
    sede = models.CharField("Sede", max_length=120, blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "coordinación de zona"
        verbose_name_plural = "coordinaciones de zona"
        ordering = ["clave"]

    def __str__(self):
        return self.nombre


class CentroEducativo(models.Model):
    class Tipo(models.TextChoices):
        PLANTEL = "PLANTEL", "Plantel"
        CEMSAD = "CEMSAD", "CEMSaD"
        COORDINACION = "COORDINACION", "Coordinación de zona"
        OFICINAS = "OFICINAS", "Oficinas centrales"

    clave = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=150)
    tipo = models.CharField(max_length=15, choices=Tipo.choices, default=Tipo.PLANTEL)
    coordinacion = models.ForeignKey(CoordinacionZona, on_delete=models.PROTECT, related_name="centros", verbose_name="coordinación de zona")
    municipio = models.CharField(max_length=100, blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "centro educativo"
        verbose_name_plural = "centros educativos"
        ordering = ["clave"]

    def __str__(self):
        return f"{self.clave} · {self.nombre}"


class Trabajador(models.Model):
    """Padrón del personal docente y administrativo."""

    class Genero(models.TextChoices):
        HOMBRE = "H", "Hombre"
        MUJER = "M", "Mujer"

    class TipoPersonal(models.TextChoices):
        DOCENTE = "DOCENTE", "Docente"
        ADMINISTRATIVO = "ADMINISTRATIVO", "Administrativo"

    numero_empleado = models.CharField(
        "Número de empleado", max_length=20, unique=True,
        validators=[RegexValidator(r"^[A-Za-z0-9-]+$", "Solo letras, números y guiones.")],
    )
    nombre = models.CharField("Nombre(s)", max_length=100)
    primer_apellido = models.CharField(max_length=80)
    segundo_apellido = models.CharField(max_length=80, blank=True)
    genero = models.CharField("Género", max_length=1, choices=Genero.choices)
    tipo_personal = models.CharField("Tipo de personal", max_length=15, choices=TipoPersonal.choices)
    puesto = models.CharField(max_length=120, blank=True)
    centro = models.ForeignKey(CentroEducativo, on_delete=models.PROTECT, related_name="trabajadores", verbose_name="centro educativo")
    correo_personal = models.EmailField(blank=True)
    telefono = models.CharField("Teléfono", max_length=20, blank=True)
    correo_institucional = models.EmailField(
        "Correo institucional", blank=True, null=True, unique=True,
        help_text="Se llena automáticamente cuando se atiende su solicitud de cuenta.",
    )
    activo = models.BooleanField(default=True)
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "trabajador"
        verbose_name_plural = "padrón de personal"
        ordering = ["primer_apellido", "segundo_apellido", "nombre"]
        indexes = [models.Index(fields=["primer_apellido", "nombre"])]

    def __str__(self):
        return f"{self.nombre_completo} ({self.numero_empleado})"

    @property
    def nombre_completo(self) -> str:
        return " ".join(p for p in [self.nombre, self.primer_apellido, self.segundo_apellido] if p)

    @property
    def coordinacion(self):
        return self.centro.coordinacion

    @property
    def tiene_correo(self) -> bool:
        return bool(self.correo_institucional)

    def clean(self):
        # Evita registrar dos veces a la misma persona en el mismo centro con distinto número de empleado.
        if self.centro_id and self.nombre and self.primer_apellido:
            duplicado = Trabajador.objects.filter(
                centro_id=self.centro_id,
                nombre__iexact=" ".join(self.nombre.split()),
                primer_apellido__iexact=" ".join(self.primer_apellido.split()),
                segundo_apellido__iexact=" ".join((self.segundo_apellido or "").split()),
            ).exclude(pk=self.pk)
            if duplicado.exists():
                raise ValidationError(f"Ya existe un trabajador con ese nombre en este centro educativo (núm. {duplicado.first().numero_empleado}).")

    def save(self, *args, **kwargs):
        self.numero_empleado = self.numero_empleado.strip().upper()
        self.nombre = " ".join(self.nombre.split())
        self.primer_apellido = " ".join(self.primer_apellido.split())
        self.segundo_apellido = " ".join(self.segundo_apellido.split())
        if self.correo_institucional:
            self.correo_institucional = self.correo_institucional.strip().lower()
        else:
            self.correo_institucional = None
        super().save(*args, **kwargs)
