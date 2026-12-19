from django.contrib import admin

from .models import Asistencia, Constancia, Curso, Inscripcion, Sesion

admin.site.register(Curso, list_display=("clave", "nombre", "modalidad", "fecha_inicio", "fecha_fin", "estado"), list_filter=("estado", "modalidad"))
admin.site.register(Sesion, list_display=("curso", "fecha", "tema"))
admin.site.register(Inscripcion, list_display=("curso", "trabajador", "estado"), list_filter=("estado",))
admin.site.register(Asistencia, list_display=("sesion", "inscripcion", "presente"))


@admin.register(Constancia)
class ConstanciaAdmin(admin.ModelAdmin):
    list_display = ("folio", "nombre_participante", "nombre_curso", "emitida", "vigente")
    search_fields = ("folio", "nombre_participante")
    readonly_fields = [f.name for f in Constancia._meta.fields]
