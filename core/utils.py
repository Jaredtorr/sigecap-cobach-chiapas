from django.contrib.auth.mixins import AccessMixin

from .models import Bitacora
from .roles import puede


def ip_cliente(request) -> str | None:
    return request.META.get("REMOTE_ADDR")


def registrar(request, accion: str, modulo: str, descripcion: str) -> None:
    Bitacora.objects.create(
        usuario=request.user if request.user.is_authenticated else None,
        accion=accion,
        modulo=modulo,
        descripcion=descripcion[:300],
        ip=ip_cliente(request),
    )


class PermisoMixin(AccessMixin):

    permiso = "ver"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not puede(request.user, self.permiso):
            self.raise_exception = True
            return self.handle_no_permission()
        return super().dispatch(request, *args, **kwargs)


class BootstrapFormMixin:

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            tipo = widget.__class__.__name__
            if tipo in {"CheckboxInput"}:
                widget.attrs.setdefault("class", "form-check-input")
            elif tipo in {"Select", "SelectMultiple"}:
                widget.attrs.setdefault("class", "form-select")
            else:
                widget.attrs.setdefault("class", "form-control")
