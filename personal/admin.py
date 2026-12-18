from django.contrib import admin

from .models import CentroEducativo, CoordinacionZona, Trabajador

admin.site.register(CoordinacionZona, list_display=("clave", "nombre", "sede", "activo"))
admin.site.register(CentroEducativo, list_display=("clave", "nombre", "tipo", "coordinacion", "activo"), list_filter=("tipo", "coordinacion"))
admin.site.register(Trabajador, list_display=("numero_empleado", "nombre_completo", "tipo_personal", "centro", "correo_institucional", "activo"),
                    search_fields=("numero_empleado", "nombre", "primer_apellido"), list_filter=("tipo_personal", "genero", "activo"))
