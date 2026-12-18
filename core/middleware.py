import time

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.urls import reverse


class InactividadMiddleware:
    """
    - Cierra la sesión después de SIGECAP_INACTIVIDAD_MINUTOS sin actividad.
    - Obliga a cambiar la contraseña cuando el perfil lo indica (primera vez o
      después de un restablecimiento).
    """

    RUTAS_LIBRES = ("core:password_cambiar", "core:logout")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            ahora = time.time()
            ultima = request.session.get("ultima_actividad")
            limite = settings.SIGECAP_INACTIVIDAD_MINUTOS * 60
            if ultima and ahora - ultima > limite:
                logout(request)
                messages.warning(request, "Tu sesión se cerró por inactividad. Vuelve a iniciar sesión.")
                return redirect(settings.LOGIN_URL)
            request.session["ultima_actividad"] = ahora

            perfil = getattr(request.user, "perfil", None)
            libres = {reverse(r) for r in self.RUTAS_LIBRES}
            if perfil and perfil.debe_cambiar_password and request.path not in libres and not request.path.startswith("/static/"):
                return redirect("core:password_cambiar")

        return self.get_response(request)
