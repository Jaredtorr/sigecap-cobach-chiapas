from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, ListView, UpdateView

from core.roles import puede
from core.utils import PermisoMixin, registrar
from personal.models import Trabajador
from reportes.exportar import exportar

from .forms import CambioEstadoForm, FiltroSolicitudesForm, SolicitudForm, sugerir_correo
from .models import HistorialSolicitud, SolicitudCorreo


class SolicitudListView(PermisoMixin, ListView):
    template_name = "correos/lista.html"
    context_object_name = "solicitudes"
    paginate_by = 25

    def get_queryset(self):
        self.filtro = FiltroSolicitudesForm(self.request.GET or None)
        qs = SolicitudCorreo.objects.select_related("trabajador", "trabajador__centro", "trabajador__centro__coordinacion")
        return self.filtro.filtrar(qs)

    def get(self, request, *args, **kwargs):
        if request.GET.get("formato") in ("excel", "pdf") and puede(request.user, "exportar"):
            qs = self.get_queryset()
            columnas = ["Folio", "Fecha", "Trabajador", "Núm. empleado", "Centro educativo", "Zona", "Tipo", "Estado", "Correo asignado", "Solicitante"]
            filas = [[s.folio, s.fecha_solicitud.strftime("%d/%m/%Y"), s.trabajador.nombre_completo, s.trabajador.numero_empleado, s.trabajador.centro.nombre,
                      s.trabajador.centro.coordinacion.nombre, s.get_tipo_display(), s.get_estado_display(), s.correo_asignado or "—", s.solicitante] for s in qs]
            registrar(request, "Exportación", "Correos", f"Solicitudes de correo ({len(filas)})")
            return exportar(request, "Solicitudes de correo institucional", columnas, filas, anchos=[.08, .07, .15, .07, .14, .11, .1, .07, .12, .09])
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["filtro"] = self.filtro if self.request.GET else FiltroSolicitudesForm()
        ctx["conteo"] = SolicitudCorreo.objects.aggregate(**{e.value.lower(): Count("id", filter=Q(estado=e.value)) for e in SolicitudCorreo.Estado})
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["querystring"] = params.urlencode()
        return ctx


class SolicitudCreateView(PermisoMixin, CreateView):
    permiso = "editar"
    model = SolicitudCorreo
    form_class = SolicitudForm
    template_name = "correos/form.html"

    def get_initial(self):
        inicial = super().get_initial()
        if self.request.GET.get("trabajador"):
            inicial["trabajador"] = self.request.GET["trabajador"]
        return inicial

    def form_valid(self, form):
        form.instance.registrada_por = self.request.user
        response = super().form_valid(form)
        HistorialSolicitud.objects.create(solicitud=self.object, estado_nuevo=SolicitudCorreo.Estado.PENDIENTE, comentario="Solicitud registrada", usuario=self.request.user)
        registrar(self.request, "Alta", "Correos", f"Solicitud {self.object.folio}")
        messages.success(self.request, f"Solicitud {self.object.folio} registrada como pendiente.")
        return response

    def get_success_url(self):
        return reverse("correos:detalle", args=[self.object.pk])


class SolicitudUpdateView(PermisoMixin, UpdateView):
    permiso = "editar"
    model = SolicitudCorreo
    form_class = SolicitudForm
    template_name = "correos/form.html"

    def get_queryset(self):
        return SolicitudCorreo.objects.filter(estado__in=[SolicitudCorreo.Estado.PENDIENTE, SolicitudCorreo.Estado.EN_PROCESO])

    def form_valid(self, form):
        response = super().form_valid(form)
        registrar(self.request, "Actualización", "Correos", f"Solicitud {self.object.folio}")
        messages.success(self.request, "Solicitud actualizada.")
        return response

    def get_success_url(self):
        return reverse("correos:detalle", args=[self.object.pk])


class SolicitudDetailView(PermisoMixin, View):
    template_name = "correos/detalle.html"

    def _contexto(self, solicitud, form=None):
        return {
            "s": solicitud,
            "historial": solicitud.historial.select_related("usuario"),
            "form": form or (CambioEstadoForm(solicitud=solicitud) if solicitud.estados_siguientes else None),
        }

    def get(self, request, pk):
        solicitud = get_object_or_404(SolicitudCorreo.objects.select_related("trabajador__centro__coordinacion"), pk=pk)
        return render(request, self.template_name, self._contexto(solicitud))

    def post(self, request, pk):
        if not puede(request.user, "editar"):
            messages.error(request, "No tienes permiso para cambiar el estado.")
            return redirect("correos:detalle", pk=pk)
        solicitud = get_object_or_404(SolicitudCorreo, pk=pk)
        form = CambioEstadoForm(request.POST, solicitud=solicitud)
        if form.is_valid():
            try:
                anterior = solicitud.get_estado_display()
                solicitud.cambiar_estado(form.cleaned_data["estado"], request.user, form.cleaned_data["comentario"], form.cleaned_data["correo_asignado"])
                registrar(request, "Cambio de estado", "Correos", f"{solicitud.folio}: {anterior} → {solicitud.get_estado_display()}")
                messages.success(request, f"La solicitud {solicitud.folio} ahora está «{solicitud.get_estado_display()}».")
                return redirect("correos:detalle", pk=pk)
            except ValidationError as e:
                form.add_error(None, e.messages[0])
        return render(request, self.template_name, self._contexto(solicitud, form))


class BuscarTrabajadorView(PermisoMixin, View):
    """Búsqueda en vivo de personal activo para los formularios (máximo 15 resultados)."""

    permiso = "editar"

    def get(self, request):
        from django.http import JsonResponse

        q = request.GET.get("q", "").strip()[:60]
        if len(q) < 2:
            return JsonResponse({"resultados": []})
        qs = Trabajador.objects.filter(activo=True).select_related("centro")
        for palabra in q.split()[:4]:
            qs = qs.filter(Q(nombre__icontains=palabra) | Q(primer_apellido__icontains=palabra) | Q(segundo_apellido__icontains=palabra) | Q(numero_empleado__icontains=palabra))
        resultados = [{"id": t.pk, "texto": f"{t.nombre_completo} · {t.numero_empleado}", "centro": t.centro.nombre,
                       "correo": t.correo_institucional or ""} for t in qs.order_by("primer_apellido", "nombre")[:15]]
        return JsonResponse({"resultados": resultados})


class SugerirCorreoView(PermisoMixin, View):
    """Devuelve una sugerencia de correo para el trabajador elegido (usado por el formulario)."""

    permiso = "editar"

    def get(self, request):
        from django.http import JsonResponse

        valor = request.GET.get("trabajador", "")
        trabajador = get_object_or_404(Trabajador, pk=int(valor) if valor.isdigit() else -1)
        return JsonResponse({"correo": sugerir_correo(trabajador), "tiene_correo": trabajador.correo_institucional or ""})
