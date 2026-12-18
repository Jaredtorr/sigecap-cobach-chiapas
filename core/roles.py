"""
Perfiles de usuario del sistema (punto 12.2 del proyecto):

- Administrador: acceso total, gestiona usuarios del sistema, catálogos y respaldos.
- Operador: registra y actualiza información (padrón, solicitudes, cursos,
  inscripciones, asistencia y constancias).
- Consulta: solo puede consultar y exportar información.

Los roles se guardan como grupos de Django. Para cambiar lo que puede hacer
un rol basta con editar PERMISOS_POR_ROL.
"""

ADMINISTRADOR = "Administrador"
OPERADOR = "Operador"
CONSULTA = "Consulta"
ROLES = [ADMINISTRADOR, OPERADOR, CONSULTA]

DESCRIPCION_ROLES = {
    ADMINISTRADOR: "Acceso total: usuarios del sistema, catálogos, respaldos y todos los módulos.",
    OPERADOR: "Registra y actualiza padrón, solicitudes de correo, cursos, inscripciones, asistencia y constancias.",
    CONSULTA: "Consulta información y exporta reportes. No puede modificar datos.",
}

# Acciones generales del sistema.
VER = "ver"                  # consultar cualquier módulo
EXPORTAR = "exportar"        # descargar reportes y listas en Excel o PDF
EDITAR = "editar"            # registrar y modificar información
ADMINISTRAR = "administrar"  # usuarios, catálogos, eliminar registros, respaldos

PERMISOS_POR_ROL = {
    ADMINISTRADOR: {VER, EXPORTAR, EDITAR, ADMINISTRAR},
    OPERADOR: {VER, EXPORTAR, EDITAR},
    CONSULTA: {VER, EXPORTAR},
}


def rol_de(user) -> str | None:
    """Rol del usuario (el superusuario de Django cuenta como Administrador)."""
    if not getattr(user, "is_authenticated", False) or not user.is_active:
        return None
    if user.is_superuser:
        return ADMINISTRADOR
    nombres = set(user.groups.values_list("name", flat=True))
    for rol in ROLES:  # en orden de mayor a menor privilegio
        if rol in nombres:
            return rol
    return None


def puede(user, accion: str) -> bool:
    rol = rol_de(user)
    return rol is not None and accion in PERMISOS_POR_ROL[rol]


def asignar_rol(user, rol: str) -> None:
    from django.contrib.auth.models import Group

    if rol not in ROLES:
        raise ValueError(f"Rol desconocido: {rol}")
    user.groups.remove(*Group.objects.filter(name__in=ROLES))
    user.groups.add(Group.objects.get_or_create(name=rol)[0])
