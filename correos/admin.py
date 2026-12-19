from django.contrib import admin

from .models import HistorialSolicitud, SolicitudCorreo


class HistorialInline(admin.TabularInline):
    model = HistorialSolicitud
    extra = 0
    readonly_fields = ("estado_anterior", "estado_nuevo", "comentario", "usuario", "fecha")


@admin.register(SolicitudCorreo)
class SolicitudAdmin(admin.ModelAdmin):
    list_display = ("folio", "trabajador", "tipo", "estado", "fecha_solicitud")
    list_filter = ("estado", "tipo")
    search_fields = ("folio", "trabajador__nombre", "trabajador__numero_empleado")
    inlines = [HistorialInline]
