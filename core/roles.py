ADMINISTRADOR = "Administrador"
OPERADOR = "Operador"
CONSULTA = "Consulta"
ROLES = [ADMINISTRADOR, OPERADOR, CONSULTA]

DESCRIPCION_ROLES = {
    ADMINISTRADOR: "Acceso total: usuarios del sistema, catálogos, respaldos y todos los módulos.",
    OPERADOR: "Registra y actualiza padrón, solicitudes de correo, cursos, inscripciones, asistencia y constancias.",
    CONSULTA: "Consulta información y exporta reportes. No puede modificar datos.",
}

VER = "ver"
EXPORTAR = "exportar"
EDITAR = "editar"
ADMINISTRAR = "administrar"

PERMISOS_POR_ROL = {
    ADMINISTRADOR: {VER, EXPORTAR, EDITAR, ADMINISTRAR},
    OPERADOR: {VER, EXPORTAR, EDITAR},
    CONSULTA: {VER, EXPORTAR},
}


def rol_de(user) -> str | None:
    if not getattr(user, "is_authenticated", False) or not user.is_active:
        return None
    if user.is_superuser:
        return ADMINISTRADOR
    nombres = set(user.groups.values_list("name", flat=True))
    for rol in ROLES:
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
