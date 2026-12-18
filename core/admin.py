from django.contrib import admin

from .models import Bitacora, IntentoLogin, Perfil


@admin.register(Perfil)
class PerfilAdmin(admin.ModelAdmin):
    list_display = ("usuario", "area", "debe_cambiar_password")


@admin.register(Bitacora)
class BitacoraAdmin(admin.ModelAdmin):
    list_display = ("fecha", "usuario", "modulo", "accion", "descripcion", "ip")
    list_filter = ("modulo",)
    search_fields = ("descripcion", "usuario__username")

    def has_change_permission(self, request, obj=None):
        return False  # la bitácora no se modifica

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(IntentoLogin)
class IntentoLoginAdmin(admin.ModelAdmin):
    list_display = ("fecha", "usuario", "ip", "exitoso")
    list_filter = ("exitoso",)
