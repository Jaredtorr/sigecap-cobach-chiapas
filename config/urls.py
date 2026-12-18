"""Rutas principales de SIGECAP-COBACH."""
from django.contrib import admin
from django.urls import include, path

from capacitacion.views import verificar

admin.site.site_header = "SIGECAP-COBACH · Administración técnica"
admin.site.site_title = "SIGECAP-COBACH"

urlpatterns = [
    path("", include("core.urls")),
    path("personal/", include("personal.urls")),
    path("correos/", include("correos.urls")),
    path("capacitacion/", include("capacitacion.urls")),
    path("reportes/", include("reportes.urls")),
    # Verificación pública de constancias (no requiere iniciar sesión)
    path("verificar/", verificar, name="verificar"),
    path("verificar/<uuid:codigo>/", verificar, name="verificar_codigo"),
    # Administración técnica de Django (solo superusuarios)
    path("admin-tecnico/", admin.site.urls),
]
