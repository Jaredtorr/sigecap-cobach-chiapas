"""Genera el diccionario de datos (docs/diccionario_datos.md) a partir de los modelos."""
from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import connection, models

APPS = ["core", "personal", "correos", "capacitacion"]
DESCRIPCION_TABLAS = {
    "Perfil": "Datos complementarios de cada usuario del sistema.",
    "IntentoLogin": "Intentos de inicio de sesión, usados para bloquear ataques de fuerza bruta.",
    "Bitacora": "Registro de las operaciones realizadas por los usuarios (auditoría).",
    "CoordinacionZona": "Catálogo de coordinaciones de zona del COBACH.",
    "CentroEducativo": "Catálogo de planteles, CEMSaD y oficinas, cada uno ligado a una coordinación de zona.",
    "Trabajador": "Padrón del personal docente y administrativo, con su correo institucional.",
    "SolicitudCorreo": "Solicitudes de alta, reactivación, restablecimiento o baja de correos institucionales.",
    "HistorialSolicitud": "Cada cambio de estado de una solicitud de correo (seguimiento).",
    "Curso": "Cursos de capacitación con modalidad, fechas, horario, responsable e instructor.",
    "Sesion": "Días de sesión de un curso, para el control de asistencia.",
    "Inscripcion": "Participantes inscritos en un curso.",
    "Asistencia": "Asistencia de cada participante en cada sesión.",
    "Constancia": "Constancias emitidas con folio único y código de verificación (QR).",
}


def tipo_sql(campo):
    try:
        t = campo.db_type(connection)
    except Exception:
        t = None
    if isinstance(campo, (models.ForeignKey, models.OneToOneField)):
        return f"{t or 'integer'} (FK → {campo.related_model._meta.db_table})"
    return t or campo.get_internal_type()


class Command(BaseCommand):
    help = "Genera docs/diccionario_datos.md con todas las tablas y campos del sistema."

    def handle(self, *args, **opts):
        lineas = ["# Diccionario de datos · SIGECAP-COBACH", "",
                  f"Motor de base de datos: **{connection.vendor}** · Generado automáticamente con `python manage.py diccionario_datos`.", "",
                  "Además de estas tablas, Django crea las suyas: `auth_user` (usuarios), `auth_group` (roles), `django_session` (sesiones) y otras internas.", ""]
        for etiqueta in APPS:
            for modelo in apps.get_app_config(etiqueta).get_models():
                meta = modelo._meta
                lineas += [f"## {meta.db_table}", "", f"**{meta.verbose_name.capitalize()}.** {DESCRIPCION_TABLAS.get(modelo.__name__, '')}", "",
                           "| Campo | Tipo | Nulo | Único | Descripción |", "|---|---|---|---|---|"]
                for campo in meta.concrete_fields:
                    desc = str(campo.verbose_name).capitalize()
                    if campo.help_text:
                        desc += f". {campo.help_text}"
                    if campo.choices:
                        desc += ". Valores: " + ", ".join(f"`{k}` {v}" for k, v in campo.choices)
                    if campo.primary_key:
                        desc = "Identificador (llave primaria)"
                    lineas.append(f"| `{campo.column}` | {tipo_sql(campo)} | {'Sí' if campo.null else 'No'} | {'Sí' if campo.unique else 'No'} | {desc.replace('|', '/')} |")
                restricciones = [", ".join(u) for u in meta.unique_together] + [", ".join(c.fields) for c in meta.constraints if getattr(c, "fields", None)]
                if restricciones:
                    lineas += ["", "Combinaciones únicas: " + "; ".join(f"({r})" for r in restricciones)]
                lineas.append("")
        destino = settings.BASE_DIR / "docs" / "diccionario_datos.md"
        destino.parent.mkdir(exist_ok=True)
        destino.write_text("\n".join(lineas), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Diccionario de datos generado en {destino}"))
