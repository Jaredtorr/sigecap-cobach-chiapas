from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import ListView, TemplateView

from .forms import CambiarPasswordForm, LoginForm, UsuarioForm
from .models import Bitacora, IntentoLogin, Perfil
from .roles import ADMINISTRADOR, ROLES, asignar_rol, rol_de, DESCRIPCION_ROLES
from .utils import PermisoMixin, ip_cliente, registrar

User = get_user_model()


# --------------------------------------------------------------------------- #
#  Inicio y cierre de sesión
# --------------------------------------------------------------------------- #
class LoginView(auth_views.LoginView):
    """Inicio de sesión con bloqueo temporal tras varios intentos fallidos."""

    template_name = "registration/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def _bloqueado(self, usuario: str, ip: str | None) -> bool:
        desde = timezone.now() - timedelta(minutes=settings.SIGECAP_LOGIN_BLOQUEO_MINUTOS)
        fallos = IntentoLogin.objects.filter(exitoso=False, fecha__gte=desde)
        por_usuario = fallos.filter(usuario=usuario).count()
        por_ip = fallos.filter(ip=ip).count() if ip else 0
        return por_usuario >= settings.SIGECAP_LOGIN_MAX_INTENTOS or por_ip >= settings.SIGECAP_LOGIN_MAX_INTENTOS * 4

    def post(self, request, *args, **kwargs):
        usuario = (request.POST.get("username") or "").strip().lower()
        if self._bloqueado(usuario, ip_cliente(request)):
            form = self.get_form()
            form.add_error(None, f"Demasiados intentos fallidos. Por seguridad, espera {settings.SIGECAP_LOGIN_BLOQUEO_MINUTOS} minutos e inténtalo de nuevo.")
            return self.form_invalid(form)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        user = form.get_user()
        IntentoLogin.objects.create(usuario=user.username.lower(), ip=ip_cliente(self.request), exitoso=True)
        IntentoLogin.objects.filter(usuario=user.username.lower(), exitoso=False).delete()
        response = super().form_valid(form)
        registrar(self.request, "Inicio de sesión", "Sistema", f"{user.username} inició sesión")
        return response

    def form_invalid(self, form):
        usuario = (self.request.POST.get("username") or "").strip().lower()
        if usuario and not any("Demasiados intentos" in e for e in form.non_field_errors()):
            IntentoLogin.objects.create(usuario=usuario, ip=ip_cliente(self.request), exitoso=False)
            desde = timezone.now() - timedelta(minutes=settings.SIGECAP_LOGIN_BLOQUEO_MINUTOS)
            restantes = settings.SIGECAP_LOGIN_MAX_INTENTOS - IntentoLogin.objects.filter(usuario=usuario, exitoso=False, fecha__gte=desde).count()
            if 0 < restantes <= 2:
                form.add_error(None, f"Te quedan {restantes} intento(s) antes de un bloqueo temporal.")
        return super().form_invalid(form)


class LogoutView(auth_views.LogoutView):
    next_page = reverse_lazy("core:login")


class CambiarPasswordView(auth_views.PasswordChangeView):
    template_name = "registration/cambiar_password.html"
    form_class = CambiarPasswordForm
    success_url = reverse_lazy("core:panel")

    def form_valid(self, form):
        response = super().form_valid(form)
        Perfil.objects.update_or_create(usuario=self.request.user, defaults={"debe_cambiar_password": False})
        update_session_auth_hash(self.request, form.user)
        registrar(self.request, "Cambio de contraseña", "Sistema", f"{self.request.user.username} cambió su contraseña")
        messages.success(self.request, "Tu contraseña se cambió correctamente.")
        return response


# --------------------------------------------------------------------------- #
#  Panel principal
# --------------------------------------------------------------------------- #
class PanelView(PermisoMixin, TemplateView):
    template_name = "core/panel.html"

    def get_context_data(self, **kwargs):
        from capacitacion.models import Constancia, Curso, Inscripcion
        from correos.models import SolicitudCorreo
        from personal.models import Trabajador

        ctx = super().get_context_data(**kwargs)
        personal = Trabajador.objects.filter(activo=True)
        solicitudes = SolicitudCorreo.objects.aggregate(
            pendientes=Count("id", filter=Q(estado=SolicitudCorreo.Estado.PENDIENTE)),
            en_proceso=Count("id", filter=Q(estado=SolicitudCorreo.Estado.EN_PROCESO)),
            atendidas=Count("id", filter=Q(estado=SolicitudCorreo.Estado.ATENDIDA)),
        )
        hoy = timezone.localdate()
        ctx.update(
            total_personal=personal.count(),
            con_correo=personal.exclude(correo_institucional__isnull=True).exclude(correo_institucional="").count(),
            solicitudes=solicitudes,
            cursos_activos=Curso.objects.filter(fecha_fin__gte=hoy).exclude(estado=Curso.Estado.CANCELADO).count(),
            total_inscripciones=Inscripcion.objects.count(),
            total_constancias=Constancia.objects.count(),
            ultimas_solicitudes=SolicitudCorreo.objects.select_related("trabajador")[:5],
            proximos_cursos=Curso.objects.filter(fecha_fin__gte=hoy).exclude(estado=Curso.Estado.CANCELADO).order_by("fecha_inicio")[:5],
        )
        return ctx


# --------------------------------------------------------------------------- #
#  Usuarios del sistema (solo Administrador)
# --------------------------------------------------------------------------- #
class UsuarioListView(PermisoMixin, ListView):
    permiso = "administrar"
    template_name = "core/usuarios.html"
    context_object_name = "usuarios"

    def get_queryset(self):
        return User.objects.prefetch_related("groups").select_related("perfil").order_by("username")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        for u in ctx["usuarios"]:
            u.rol = rol_de(u) or "Sin rol"
        ctx["roles"] = [(r, DESCRIPCION_ROLES[r]) for r in ROLES]
        return ctx


def _admins_activos():
    return [u for u in User.objects.filter(is_active=True) if rol_de(u) == ADMINISTRADOR]


class UsuarioFormView(PermisoMixin, View):
    permiso = "administrar"
    template_name = "core/usuario_form.html"

    def get(self, request, pk=None):
        usuario = get_object_or_404(User, pk=pk) if pk is not None else None
        inicial = {"rol": rol_de(usuario) or "Consulta", "area": getattr(getattr(usuario, "perfil", None), "area", "")} if usuario else {"rol": "Consulta"}
        return render(request, self.template_name, {"form": UsuarioForm(instance=usuario, initial=inicial), "usuario": usuario})

    def post(self, request, pk=None):
        usuario = get_object_or_404(User, pk=pk) if pk is not None else None
        form = UsuarioForm(request.POST, instance=usuario)
        if form.is_valid():
            nuevo_rol = form.cleaned_data["rol"]
            # Protecciones: no quitarse a sí mismo el rol o la cuenta, y que siempre quede un administrador.
            if usuario and usuario == request.user and (nuevo_rol != rol_de(usuario) or not form.cleaned_data["is_active"]):
                form.add_error(None, "No puedes cambiar tu propio rol ni desactivar tu propia cuenta.")
            elif usuario and rol_de(usuario) == ADMINISTRADOR and (nuevo_rol != ADMINISTRADOR or not form.cleaned_data["is_active"]) and len(_admins_activos()) <= 1:
                form.add_error(None, "Debe existir al menos un administrador activo.")
            else:
                user = form.save(commit=False)
                user.username = user.username.strip().lower()
                password = form.cleaned_data.get("password")
                if password:
                    user.set_password(password)
                user.save()
                asignar_rol(user, nuevo_rol)
                Perfil.objects.update_or_create(
                    usuario=user,
                    defaults={"area": form.cleaned_data.get("area", ""), **({"debe_cambiar_password": True} if password else {})},
                )
                accion = "Alta de usuario" if form.es_nuevo else "Edición de usuario"
                registrar(request, accion, "Usuarios", f"{user.username} · rol {nuevo_rol} · {'activo' if user.is_active else 'inactivo'}")
                messages.success(request, f"Usuario «{user.username}» guardado con el rol {nuevo_rol}.")
                return redirect("core:usuarios")
        return render(request, self.template_name, {"form": form, "usuario": usuario})


class BitacoraView(PermisoMixin, ListView):
    permiso = "administrar"
    template_name = "core/bitacora.html"
    context_object_name = "registros"
    paginate_by = 50

    def get_queryset(self):
        qs = Bitacora.objects.select_related("usuario")
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(Q(descripcion__icontains=q) | Q(accion__icontains=q) | Q(usuario__username__icontains=q))
        return qs


# --------------------------------------------------------------------------- #
#  Respaldos (solo Administrador)
# --------------------------------------------------------------------------- #
class RespaldosView(PermisoMixin, View):
    permiso = "administrar"

    def get(self, request):
        carpeta = settings.SIGECAP_RESPALDOS_DIR
        carpeta.mkdir(parents=True, exist_ok=True)
        archivos = sorted((p for p in carpeta.iterdir() if p.suffix in {".json", ".sql", ".gz"}), key=lambda p: p.stat().st_mtime, reverse=True)
        respaldos = [{"nombre": p.name, "tamano": p.stat().st_size, "fecha": timezone.datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.get_current_timezone())} for p in archivos]
        return render(request, "core/respaldos.html", {"respaldos": respaldos, "carpeta": carpeta})

    def post(self, request):
        from .respaldo import crear_respaldo

        ruta = crear_respaldo()
        registrar(request, "Respaldo", "Sistema", f"Respaldo generado: {ruta.name}")
        messages.success(request, f"Respaldo generado: {ruta.name}")
        return redirect("core:respaldos")


class DescargarRespaldoView(PermisoMixin, View):
    permiso = "administrar"

    def get(self, request, nombre):
        carpeta = settings.SIGECAP_RESPALDOS_DIR.resolve()
        ruta = (carpeta / nombre).resolve()
        if ruta.parent != carpeta or not ruta.is_file():
            raise Http404
        registrar(request, "Descarga de respaldo", "Sistema", nombre)
        return FileResponse(open(ruta, "rb"), as_attachment=True, filename=ruta.name)
