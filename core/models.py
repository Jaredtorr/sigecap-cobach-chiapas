from django.conf import settings
from django.db import models


class Perfil(models.Model):
    """Datos adicionales de los usuarios del sistema."""

    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil")
    area = models.CharField("Área o departamento", max_length=150, blank=True)
    debe_cambiar_password = models.BooleanField(
        "Debe cambiar su contraseña", default=True,
        help_text="Se pide al iniciar sesión por primera vez o después de que un administrador la restablece.",
    )

    class Meta:
        verbose_name = "perfil de usuario"
        verbose_name_plural = "perfiles de usuario"

    def __str__(self):
        return f"Perfil de {self.usuario}"


class IntentoLogin(models.Model):
    """Intentos de inicio de sesión, para bloquear ataques de fuerza bruta."""

    usuario = models.CharField(max_length=150, db_index=True)
    ip = models.GenericIPAddressField(null=True, blank=True, db_index=True)
    exitoso = models.BooleanField(default=False)
    fecha = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "intento de inicio de sesión"
        verbose_name_plural = "intentos de inicio de sesión"
        ordering = ["-fecha"]


class Bitacora(models.Model):
    """Registro de las acciones importantes (quién hizo qué y cuándo)."""

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    accion = models.CharField(max_length=60)
    modulo = models.CharField(max_length=40)
    descripcion = models.CharField(max_length=300)
    ip = models.GenericIPAddressField(null=True, blank=True)
    fecha = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "registro de bitácora"
        verbose_name_plural = "bitácora"
        ordering = ["-fecha"]

    def __str__(self):
        return f"{self.fecha:%d/%m/%Y %H:%M} · {self.usuario} · {self.accion}"


class Consecutivo(models.Model):
    """
    Contador de folios (solicitudes, cursos, constancias).
    Se bloquea la fila mientras se asigna el número, así dos usuarios
    que guardan al mismo tiempo nunca reciben el mismo folio.
    """

    clave = models.CharField(max_length=40, primary_key=True)
    ultimo = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "consecutivo de folios"
        verbose_name_plural = "consecutivos de folios"

    def __str__(self):
        return f"{self.clave}: {self.ultimo}"


def asegurar_consecutivo(clave: str, inicial=lambda: 0) -> None:
    """
    Crea el contador si aún no existe. Debe llamarse ANTES de abrir la transacción que
    asigna el folio: así su creación se confirma de inmediato y no deja bloqueos que
    provoquen interbloqueos (deadlocks) cuando varios usuarios guardan a la vez.
    """
    from django.db import IntegrityError, transaction

    if Consecutivo.objects.filter(clave=clave).exists():
        return
    try:
        with transaction.atomic():
            Consecutivo.objects.create(clave=clave, ultimo=inicial())
    except IntegrityError:
        pass  # otro proceso lo creó al mismo tiempo


def siguiente_consecutivo(clave: str, inicial=lambda: 0) -> int:
    """
    Devuelve el siguiente número para `clave` bloqueando la fila del contador,
    de modo que dos usuarios que guardan al mismo tiempo nunca reciben el mismo folio.
    `inicial` calcula el último número ya usado si el contador no existía.
    """
    from django.db import transaction

    asegurar_consecutivo(clave, inicial)
    with transaction.atomic():
        contador = Consecutivo.objects.select_for_update().get(clave=clave)
        contador.ultimo += 1
        contador.save(update_fields=["ultimo"])
        return contador.ultimo


def ultimo_numero(queryset, campo: str, prefijo: str) -> int:
    """Último consecutivo usado en `campo` con el formato PREFIJO-00001."""
    valor = queryset.filter(**{f"{campo}__startswith": prefijo}).order_by(f"-{campo}").values_list(campo, flat=True).first()
    return int(valor.rsplit("-", 1)[-1]) if valor else 0
