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
