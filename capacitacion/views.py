from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, ListView, UpdateView

from core.roles import puede
from core.utils import PermisoMixin, registrar
from personal.models import Trabajador
from reportes.exportar import a_excel, a_pdf

from .constancia_pdf import generar_pdf
from .forms import BuscarParticipantesForm, CursoForm, FiltroCursosForm, GenerarSesionesForm, SesionForm
from .models import MAX_SESIONES, Asistencia, Constancia, Curso, Inscripcion, Sesion


def entero(valor):
    """Convierte un id recibido del navegador; si es inválido devuelve -1 (no existe → 404)."""
    try:
        return int(valor)
    except (TypeError, ValueError):
        return -1


def enteros(valores):
    return [int(v) for v in valores if str(v).isdigit()]


# --------------------------------------------------------------------------- #
#  Cursos
# --------------------------------------------------------------------------- #
class CursoListView(PermisoMixin, ListView):
    template_name = "capacitacion/lista.html"
    context_object_name = "cursos"
    paginate_by = 20

    def get_queryset(self):
        self.filtro = FiltroCursosForm(self.request.GET or None)
        qs = Curso.objects.annotate(
            n_inscritos=Count("inscripciones", filter=Q(inscripciones__estado=Inscripcion.Estado.INSCRITO), distinct=True),
            n_sesiones=Count("sesiones", distinct=True),
            n_constancias=Count("inscripciones__constancia", distinct=True),
        ).order_by("-fecha_inicio", "-pk")
        if self.filtro.is_valid():
            d = self.filtro.cleaned_data
            if d.get("q"):
                qs = qs.filter(Q(clave__icontains=d["q"]) | Q(nombre__icontains=d["q"]) | Q(instructor__icontains=d["q"]))
            if d.get("estado"):
                qs = qs.filter(estado=d["estado"])
            if d.get("modalidad"):
                qs = qs.filter(modalidad=d["modalidad"])
            if d.get("anio"):
                qs = qs.filter(fecha_inicio__year=d["anio"])
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["filtro"] = self.filtro if self.request.GET else FiltroCursosForm()
        return ctx


class CursoCreateView(PermisoMixin, CreateView):
    permiso = "editar"
    model = Curso
    form_class = CursoForm
    template_name = "capacitacion/form.html"

    def form_valid(self, form):
        form.instance.creado_por = self.request.user
        response = super().form_valid(form)
        dias = [d for d in range(5)]
        n = self.object.generar_sesiones(dias)
        registrar(self.request, "Alta", "Capacitación", f"Curso {self.object}")
        messages.success(self.request, f"Curso {self.object.clave} registrado con {n} sesiones de lunes a viernes. Puedes ajustarlas en la pestaña Asistencia.")
        return response

    def get_success_url(self):
        return reverse("capacitacion:detalle", args=[self.object.pk])


class CursoUpdateView(PermisoMixin, UpdateView):
    permiso = "editar"
    model = Curso
    form_class = CursoForm
    template_name = "capacitacion/form.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        registrar(self.request, "Actualización", "Capacitación", f"Curso {self.object} · {', '.join(form.changed_data)}")
        messages.success(self.request, "Curso actualizado.")
        return response

    def get_success_url(self):
        return reverse("capacitacion:detalle", args=[self.object.pk])


def _participantes(curso):
    """Inscritos con su resumen de asistencia, calculado con pocas consultas."""
    total = curso.sesiones.count()
    inscripciones = (
        curso.inscripciones.select_related("trabajador__centro__coordinacion", "constancia")
        .annotate(presentes=Count("asistencias", filter=Q(asistencias__presente=True)))
    )
    filas = []
    for i in inscripciones:
        r = i.resumen_asistencia(total, i.presentes)
        r["constancia"] = getattr(i, "constancia", None)
        filas.append((i, r))
    return filas, total


class CursoDetailView(PermisoMixin, View):
    def get(self, request, pk):
        curso = get_object_or_404(Curso, pk=pk)
        filas, total_sesiones = _participantes(curso)
        activos = [f for f in filas if f[0].estado == Inscripcion.Estado.INSCRITO]
        return render(request, "capacitacion/detalle.html", {
            "curso": curso, "filas": filas, "total_sesiones": total_sesiones,
            "n_inscritos": len(activos),
            "n_acreditados": sum(1 for _, r in activos if r["acredita"]),
            "n_constancias": sum(1 for _, r in filas if r["constancia"]),
            "pendientes_constancia": sum(1 for _, r in activos if r["acredita"] and not r["constancia"]),
            "sesiones": curso.sesiones.all(),
        })


# --------------------------------------------------------------------------- #
#  Inscripción de participantes
# --------------------------------------------------------------------------- #
class InscribirView(PermisoMixin, View):
    permiso = "editar"
    template_name = "capacitacion/inscribir.html"

    def get(self, request, pk):
        curso = get_object_or_404(Curso, pk=pk)
        form = BuscarParticipantesForm(request.GET or None)
        candidatos = Trabajador.objects.none()
        if request.GET:
            candidatos = Trabajador.objects.filter(activo=True).exclude(inscripciones__curso=curso).select_related("centro__coordinacion")
            if curso.dirigido_a != "TODOS":
                candidatos = candidatos.filter(tipo_personal=curso.dirigido_a)
            if form.is_valid():
                d = form.cleaned_data
                for p in (d.get("q") or "").split():
                    candidatos = candidatos.filter(Q(nombre__icontains=p) | Q(primer_apellido__icontains=p) | Q(segundo_apellido__icontains=p) | Q(numero_empleado__icontains=p))
                if d.get("coordinacion"):
                    candidatos = candidatos.filter(centro__coordinacion=d["coordinacion"])
                if d.get("centro"):
                    candidatos = candidatos.filter(centro=d["centro"])
            candidatos = candidatos[:200]
        return render(request, self.template_name, {"curso": curso, "form": form, "candidatos": candidatos})

    def post(self, request, pk):
        curso = get_object_or_404(Curso, pk=pk)
        ids = enteros(request.POST.getlist("trabajadores"))
        if curso.estado == Curso.Estado.CANCELADO:
            messages.error(request, "El curso está cancelado.")
            return redirect("capacitacion:detalle", pk=pk)
        disponibles = curso.lugares_disponibles
        if disponibles is not None and len(ids) > disponibles:
            messages.error(request, f"Solo quedan {disponibles} lugares en el curso.")
            return redirect(request.get_full_path())
        creadas = 0
        for trabajador in Trabajador.objects.filter(pk__in=ids, activo=True):
            try:
                with transaction.atomic():
                    Inscripcion.objects.create(curso=curso, trabajador=trabajador, inscrito_por=request.user)
                    creadas += 1
            except IntegrityError:
                pass  # ya estaba inscrito
        registrar(request, "Inscripción", "Capacitación", f"{creadas} participantes inscritos en {curso.clave}")
        messages.success(request, f"Se inscribieron {creadas} participantes.")
        return redirect("capacitacion:detalle", pk=pk)


class CambiarInscripcionView(PermisoMixin, View):
    """Dar de baja o reactivar a un participante."""

    permiso = "editar"

    def post(self, request, pk):
        inscripcion = get_object_or_404(Inscripcion.objects.select_related("curso", "trabajador"), pk=pk)
        if hasattr(inscripcion, "constancia"):
            messages.error(request, "No se puede dar de baja: ya tiene constancia emitida.")
        else:
            inscripcion.estado = Inscripcion.Estado.BAJA if inscripcion.estado == Inscripcion.Estado.INSCRITO else Inscripcion.Estado.INSCRITO
            inscripcion.save(update_fields=["estado"])
            registrar(request, "Cambio de inscripción", "Capacitación", f"{inscripcion} → {inscripcion.get_estado_display()}")
            messages.success(request, f"{inscripcion.trabajador.nombre_completo}: {inscripcion.get_estado_display().lower()}.")
        return redirect("capacitacion:detalle", pk=inscripcion.curso_id)


# --------------------------------------------------------------------------- #
#  Sesiones y control de asistencia
# --------------------------------------------------------------------------- #
class SesionesView(PermisoMixin, View):
    permiso = "editar"

    def post(self, request, pk):
        curso = get_object_or_404(Curso, pk=pk)
        accion = request.POST.get("accion")
        if accion == "generar":
            form = GenerarSesionesForm(request.POST)
            if form.is_valid():
                n = curso.generar_sesiones(form.cleaned_data["dias"])
                messages.success(request, f"Se agregaron {n} sesiones.")
        elif accion == "agregar":
            form = SesionForm(request.POST)
            if form.is_valid():
                if curso.sesiones.count() >= MAX_SESIONES:
                    messages.error(request, f"Un curso puede tener como máximo {MAX_SESIONES} sesiones.")
                elif curso.fecha_inicio <= form.cleaned_data["fecha"] <= curso.fecha_fin:
                    Sesion.objects.get_or_create(curso=curso, fecha=form.cleaned_data["fecha"], defaults={"tema": form.cleaned_data["tema"]})
                    messages.success(request, "Sesión agregada.")
                else:
                    messages.error(request, "La fecha debe estar dentro del periodo del curso.")
        elif accion == "eliminar":
            sesion = get_object_or_404(Sesion, pk=entero(request.POST.get("sesion")), curso=curso)
            if sesion.asistencias.filter(presente=True).exists():
                messages.error(request, "No se puede eliminar una sesión con asistencias registradas.")
            else:
                sesion.delete()
                messages.success(request, "Sesión eliminada.")
        registrar(request, "Sesiones", "Capacitación", f"{curso.clave}: {accion}")
        return redirect(reverse("capacitacion:asistencia", args=[pk]))


class AsistenciaView(PermisoMixin, View):
    """Pase de lista: una tabla con participantes × sesiones."""

    template_name = "capacitacion/asistencia.html"

    def get(self, request, pk):
        curso = get_object_or_404(Curso, pk=pk)
        sesiones = list(curso.sesiones.all())
        inscripciones = list(curso.inscripciones.filter(estado=Inscripcion.Estado.INSCRITO).select_related("trabajador__centro"))
        marcadas = set(Asistencia.objects.filter(sesion__curso=curso, presente=True).values_list("inscripcion_id", "sesion_id"))
        tabla = []
        for i in inscripciones:
            celdas = [(s, (i.id, s.id) in marcadas) for s in sesiones]
            presentes = sum(1 for _, m in celdas if m)
            porcentaje = round(presentes * 100 / len(sesiones)) if sesiones else 0
            tabla.append({"inscripcion": i, "celdas": celdas, "presentes": presentes, "porcentaje": porcentaje, "acredita": bool(sesiones) and porcentaje >= curso.asistencia_minima})
        return render(request, self.template_name, {
            "curso": curso, "sesiones": sesiones, "tabla": tabla,
            "form_generar": GenerarSesionesForm(), "form_sesion": SesionForm(),
            "editable": puede(request.user, "editar") and curso.estado != Curso.Estado.CANCELADO,
        })

    def post(self, request, pk):
        if not puede(request.user, "editar"):
            messages.error(request, "No tienes permiso para registrar asistencia.")
            return redirect("capacitacion:asistencia", pk=pk)
        curso = get_object_or_404(Curso, pk=pk)
        marcadas = set(request.POST.getlist("asistio"))  # valores "inscripcion-sesion"
        sesiones = list(curso.sesiones.all())
        inscripciones = list(curso.inscripciones.filter(estado=Inscripcion.Estado.INSCRITO))
        with transaction.atomic():
            for i in inscripciones:
                for s in sesiones:
                    presente = f"{i.id}-{s.id}" in marcadas
                    Asistencia.objects.update_or_create(sesion=s, inscripcion=i, defaults={"presente": presente, "registrado_por": request.user})
        registrar(request, "Asistencia", "Capacitación", f"Pase de lista de {curso.clave}")
        messages.success(request, "Asistencia guardada.")
        return redirect("capacitacion:asistencia", pk=pk)


# --------------------------------------------------------------------------- #
#  Listas descargables
# --------------------------------------------------------------------------- #
class ListaParticipantesView(PermisoMixin, View):
    permiso = "exportar"

    def get(self, request, pk):
        curso = get_object_or_404(Curso, pk=pk)
        filas, total = _participantes(curso)
        columnas = ["#", "Núm. empleado", "Nombre", "Género", "Tipo", "Centro educativo", "Zona", "Asistencia", "Acredita", "Constancia"]
        datos = [[n, i.trabajador.numero_empleado, i.trabajador.nombre_completo, i.trabajador.get_genero_display(), i.trabajador.get_tipo_personal_display(),
                  i.trabajador.centro.nombre, i.trabajador.centro.coordinacion.nombre, f"{r['presentes']}/{r['total']} ({r['porcentaje']} %)",
                  ("Sí" if r["acredita"] else "No") if i.estado == Inscripcion.Estado.INSCRITO else "Baja", r["constancia"].folio if r["constancia"] else "—"]
                 for n, (i, r) in enumerate(filas, start=1)]
        desc = f"{curso.clave} · {curso.periodo} · {curso.get_modalidad_display()} · Instructor: {curso.instructor}"
        titulo = f"Participantes · {curso.nombre}"
        registrar(request, "Exportación", "Capacitación", f"Lista de participantes {curso.clave}")
        if request.GET.get("formato") == "excel":
            return a_excel(titulo, columnas, datos, desc)
        return a_pdf(titulo, columnas, datos, desc, anchos=[.03, .08, .19, .06, .09, .17, .12, .1, .06, .1])


class ListaAsistenciaImprimibleView(PermisoMixin, View):
    """Formato para recabar firmas en una sesión presencial."""

    permiso = "exportar"

    def get(self, request, pk):
        curso = get_object_or_404(Curso, pk=pk)
        inscripciones = curso.inscripciones.filter(estado=Inscripcion.Estado.INSCRITO).select_related("trabajador__centro")
        fecha = request.GET.get("fecha", "")
        columnas = ["#", "Núm. empleado", "Nombre", "Centro educativo", "Firma"]
        datos = [[n, i.trabajador.numero_empleado, i.trabajador.nombre_completo, i.trabajador.centro.nombre, ""] for n, i in enumerate(inscripciones, start=1)]
        desc = f"{curso.clave} · Sesión del {fecha or '____/____/______'} · Horario: {curso.horario} · Instructor: {curso.instructor}"
        return a_pdf(f"Lista de asistencia · {curso.nombre}", columnas, datos, desc, horizontal=False, anchos=[.05, .13, .32, .27, .23])


# --------------------------------------------------------------------------- #
#  Constancias
# --------------------------------------------------------------------------- #
class EmitirConstanciasView(PermisoMixin, View):
    """Emite las constancias de todos los participantes que cumplen el requisito de asistencia."""

    permiso = "editar"

    def post(self, request, pk):
        curso = get_object_or_404(Curso, pk=pk)
        ids = enteros(request.POST.getlist("inscripciones"))
        inscripciones = curso.inscripciones.filter(estado=Inscripcion.Estado.INSCRITO)
        if ids:
            inscripciones = inscripciones.filter(pk__in=ids)
        emitidas, rechazadas = 0, []
        for i in inscripciones.select_related("trabajador"):
            if hasattr(i, "constancia"):
                continue
            try:
                Constancia.emitir(i, request.user)
                emitidas += 1
            except ValidationError as e:
                if ids:
                    rechazadas.append(e.messages[0])
        registrar(request, "Emisión de constancias", "Constancias", f"{emitidas} constancias del curso {curso.clave}")
        if emitidas:
            messages.success(request, f"Se emitieron {emitidas} constancias.")
        for r in rechazadas:
            messages.warning(request, r)
        if not emitidas and not rechazadas:
            messages.info(request, "No hay participantes pendientes que cumplan el requisito de asistencia.")
        return redirect("capacitacion:detalle", pk=pk)


class ConstanciaPdfView(PermisoMixin, View):
    permiso = "exportar"

    def get(self, request, pk):
        constancia = get_object_or_404(Constancia, pk=pk)
        registrar(request, "Descarga de constancia", "Constancias", constancia.folio)
        response = HttpResponse(generar_pdf([constancia]), content_type="application/pdf")
        disposicion = "attachment" if request.GET.get("descargar") else "inline"
        response["Content-Disposition"] = f'{disposicion}; filename="constancia_{constancia.folio}.pdf"'
        return response


class ConstanciasCursoPdfView(PermisoMixin, View):
    """Todas las constancias del curso en un solo PDF (una por página)."""

    permiso = "exportar"

    def get(self, request, pk):
        curso = get_object_or_404(Curso, pk=pk)
        constancias = Constancia.objects.filter(inscripcion__curso=curso).order_by("nombre_participante")
        if not constancias:
            messages.info(request, "Este curso aún no tiene constancias emitidas.")
            return redirect("capacitacion:detalle", pk=pk)
        registrar(request, "Descarga de constancias", "Constancias", f"{constancias.count()} del curso {curso.clave}")
        response = HttpResponse(generar_pdf(constancias), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="constancias_{curso.clave}.pdf"'
        return response


class ConstanciaListView(PermisoMixin, ListView):
    template_name = "capacitacion/constancias.html"
    context_object_name = "constancias"
    paginate_by = 30

    def get_queryset(self):
        qs = Constancia.objects.select_related("inscripcion__curso", "inscripcion__trabajador")
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(Q(folio__icontains=q) | Q(nombre_participante__icontains=q) | Q(nombre_curso__icontains=q) | Q(inscripcion__trabajador__numero_empleado__icontains=q))
        return qs


class CancelarConstanciaView(PermisoMixin, View):
    permiso = "administrar"

    def post(self, request, pk):
        constancia = get_object_or_404(Constancia, pk=pk)
        motivo = request.POST.get("motivo", "").strip()
        if not motivo:
            messages.error(request, "Indica el motivo de la cancelación.")
        else:
            constancia.vigente = False
            constancia.motivo_cancelacion = motivo[:250]
            constancia.save(update_fields=["vigente", "motivo_cancelacion"])
            registrar(request, "Cancelación de constancia", "Constancias", f"{constancia.folio}: {motivo}")
            messages.success(request, f"La constancia {constancia.folio} se marcó como cancelada.")
        return redirect("capacitacion:constancias")


# --------------------------------------------------------------------------- #
#  Verificación pública (sin iniciar sesión)
# --------------------------------------------------------------------------- #
def nombre_protegido(nombre: str) -> str:
    """«José Ramos Martínez» → «José R. M.». Evita sacar nombres completos probando folios consecutivos."""
    partes = nombre.split()
    return " ".join([partes[0]] + [f"{p[0]}." for p in partes[1:]]) if partes else ""


def verificar(request, codigo=None):
    constancia, buscado = None, False
    folio = request.GET.get("folio", "").strip().upper()
    if codigo:
        buscado = True
        constancia = Constancia.objects.filter(codigo_verificacion=codigo).first()
    elif folio:
        buscado = True
        constancia = Constancia.objects.filter(folio=folio).first()
    nombre = ""
    if constancia:
        # Con el código QR (imposible de adivinar) se muestra el nombre completo; con solo el folio, abreviado.
        nombre = constancia.nombre_participante if codigo else nombre_protegido(constancia.nombre_participante)
    return render(request, "capacitacion/verificar.html", {"constancia": constancia, "buscado": buscado, "folio": folio, "nombre": nombre, "por_qr": bool(codigo)})
