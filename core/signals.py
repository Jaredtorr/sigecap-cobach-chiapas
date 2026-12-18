from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Perfil


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def crear_perfil(sender, instance, created, **kwargs):
    """Cada usuario nuevo recibe su perfil; deberá cambiar su contraseña al entrar."""
    if created:
        Perfil.objects.get_or_create(usuario=instance, defaults={"debe_cambiar_password": not instance.is_superuser})
