from .roles import ADMINISTRAR, EDITAR, EXPORTAR, puede, rol_de


def sistema(request):
    """Datos disponibles en todas las plantillas."""
    user = request.user
    # Parámetros actuales sin «page» ni «formato»: sirven para paginar y exportar sin perder los filtros.
    params = request.GET.copy()
    params.pop("page", None)
    params.pop("formato", None)
    return {
        "querystring": params.urlencode(),
        "SISTEMA_NOMBRE": "SIGECAP-COBACH",
        "SISTEMA_DESCRIPCION": "Sistema Integral de Gestión de Cuentas Institucionales y Capacitación",
        "rol_usuario": rol_de(user),
        "puede_editar": puede(user, EDITAR),
        "puede_administrar": puede(user, ADMINISTRAR),
        "puede_exportar": puede(user, EXPORTAR),
    }
