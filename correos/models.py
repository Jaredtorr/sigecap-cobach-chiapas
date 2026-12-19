from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from personal.models import Trabajador


class SolicitudCorreo(models.Model):
    """Solicitud de creación de cuenta de correo institucional."""

    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente"
        EN_PROCESO = "EN_PROCESO", "En proceso"
        ATENDIDA = "ATENDIDA", "Atendida"
        CANCELADA = "CANCELADA", "Cancelada"

    class Tipo(models.TextChoices):
        ALTA = "ALTA", "Creación de cuenta nueva"
        REACTIVACION = "REACTIVACION", "Reactivación de cuenta"
        RESTABLECER = "RESTABLECER", "Restablecimiento de contraseña"
        BAJA = "BAJA", "Baja de cuenta"

    # Cambios de estado permitidos (seguimiento desde la recepción hasta la conclusión).
    TRANSICIONES = {
        Estado.PENDIENTE: [Estado.EN_PROCESO, Estado.ATENDIDA, Estado.CANCELADA],
        Estado.EN_PROCESO: [Estado.ATENDIDA, Estado.PENDIENTE, Estado.CANCELADA],
        Estado.ATENDIDA: [],
        Estado.CANCELADA: [Estado.PENDIENTE],
    }

    folio = models.CharField(max_length=20, unique=True, editable=False)
    trabajador = models.ForeignKey(Trabajador, on_delete=models.PROTECT, related_name="solicitudes_correo")
    tipo = models.CharField("Tipo de solicitud", max_length=15, choices=Tipo.choices, default=Tipo.ALTA)
    correo_propuesto = models.EmailField("Correo propuesto", blank=True)
    solicitante = models.CharField("Quién solicita", max_length=150, help_text="Nombre o área que hace la solicitud (dirección del plantel, coordinación, etc.).")
    oficio = models.CharField("Número de oficio", max_length=60, blank=True)
    fecha_solicitud = models.DateField(default=timezone.localdate)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PENDIENTE, db_index=True)
    correo_asignado = models.EmailField("Correo asignado", blank=True)
    observaciones = models.TextField(blank=True)
    fecha_atencion = models.DateTimeField(null=True, blank=True)
    atendida_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    registrada_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    creada = models.DateTimeField(auto_now_add=True)
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "solicitud de correo"
        verbose_name_plural = "solicitudes de correo"
        ordering = ["-creada"]

    def __str__(self):
        return f"{self.folio} · {self.trabajador.nombre_completo}"

    @property
    def estados_siguientes(self):
        return [(e, self.Estado(e).label) for e in self.TRANSICIONES[self.Estado(self.estado)]]

    @property
    def esta_abierta(self) -> bool:
        return self.estado in (self.Estado.PENDIENTE, self.Estado.EN_PROCESO)

    def clean(self):
        # Evita solicitudes duplicadas: un trabajador no puede tener dos solicitudes abiertas del mismo tipo.
        if self.trabajador_id and self.esta_abierta:
            abiertas = SolicitudCorreo.objects.filter(
                trabajador_id=self.trabajador_id, tipo=self.tipo, estado__in=[self.Estado.PENDIENTE, self.Estado.EN_PROCESO]
            ).exclude(pk=self.pk)
            if abiertas.exists():
                raise ValidationError(f"Este trabajador ya tiene una solicitud abierta de este tipo ({abiertas.first().folio}).")
        if self.tipo == self.Tipo.ALTA and self.trabajador_id and not self.pk and self.trabajador.correo_institucional:
            raise ValidationError(f"El trabajador ya tiene correo institucional ({self.trabajador.correo_institucional}).")

    def save(self, *args, **kwargs):
        if not self.folio:
            from core.models import asegurar_consecutivo, siguiente_consecutivo, ultimo_numero

            prefijo = f"SOL-{timezone.localdate().year}-"
            inicial = lambda: ultimo_numero(SolicitudCorreo.objects, "folio", prefijo)  # noqa: E731
            asegurar_consecutivo(prefijo, inicial)
            with transaction.atomic():
                n = siguiente_consecutivo(prefijo, inicial)
                self.folio = f"{prefijo}{n:05d}"
                super().save(*args, **kwargs)
                return
        super().save(*args, **kwargs)

    @transaction.atomic
    def cambiar_estado(self, nuevo: str, usuario, comentario: str = "", correo_asignado: str = ""):
        """Cambia el estado validando la transición y deja constancia en el historial."""
        actual = self.Estado(self.estado)
        nuevo = self.Estado(nuevo)
        if nuevo not in self.TRANSICIONES[actual]:
            raise ValidationError(f"No se puede pasar de «{actual.label}» a «{nuevo.label}».")

        if nuevo == self.Estado.ATENDIDA:
            if self.tipo in (self.Tipo.ALTA, self.Tipo.REACTIVACION):
                correo = (correo_asignado or self.correo_propuesto).strip().lower()
                if not correo:
                    raise ValidationError("Para marcarla como atendida indica el correo institucional asignado.")
                ocupado = Trabajador.objects.filter(correo_institucional=correo).exclude(pk=self.trabajador_id).first()
                if ocupado:
                    raise ValidationError(f"El correo {correo} ya está asignado a {ocupado.nombre_completo}.")
                self.correo_asignado = correo
                self.trabajador.correo_institucional = correo
                self.trabajador.save(update_fields=["correo_institucional", "actualizado"])
            elif self.tipo == self.Tipo.BAJA:
                self.trabajador.correo_institucional = None
                self.trabajador.save(update_fields=["correo_institucional", "actualizado"])
            self.fecha_atencion = timezone.now()
            self.atendida_por = usuario

        HistorialSolicitud.objects.create(solicitud=self, estado_anterior=actual, estado_nuevo=nuevo, comentario=comentario, usuario=usuario)
        self.estado = nuevo
        self.save()


class HistorialSolicitud(models.Model):
    """Historial de atención de cada solicitud."""

    solicitud = models.ForeignKey(SolicitudCorreo, on_delete=models.CASCADE, related_name="historial")
    estado_anterior = models.CharField(max_length=12, choices=SolicitudCorreo.Estado.choices, blank=True)
    estado_nuevo = models.CharField(max_length=12, choices=SolicitudCorreo.Estado.choices)
    comentario = models.TextField(blank=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "movimiento de solicitud"
        verbose_name_plural = "historial de solicitudes"
        ordering = ["fecha", "id"]
