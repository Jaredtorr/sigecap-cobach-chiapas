from io import BytesIO

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, ProtectedError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from core.roles import puede
from core.utils import PermisoMixin, registrar
from reportes.exportar import exportar

from .forms import CentroForm, CoordinacionForm, FiltroPersonalForm, ImportarPadronForm, TrabajadorForm
from .models import CentroEducativo, CoordinacionZona, Trabajador


def _desc_filtros(form) -> str:
    if not form.is_valid():
        return ""
    partes = []
    d = form.cleaned_data
    if d.get("q"):
        partes.append(f"Búsqueda: {d['q']}")
    if d.get("coordinacion"):
        partes.append(f"Zona: {d['coordinacion']}")
    if d.get("centro"):
        partes.append(f"Centro: {d['centro']}")
    if d.get("genero"):
        partes.append(f"Género: {dict(Trabajador.Genero.choices)[d['genero']]}")
    if d.get("tipo_personal"):
        partes.append(f"Personal: {dict(Trabajador.TipoPersonal.choices)[d['tipo_personal']]}")
    if d.get("correo"):
        partes.append("Con correo" if d["correo"] == "si" else "Sin correo")
    return " · ".join(partes)


class TrabajadorListView(PermisoMixin, ListView):
    template_name = "personal/lista.html"
    context_object_name = "trabajadores"
    paginate_by = 25

    def get_queryset(self):
        self.filtro = FiltroPersonalForm(self.request.GET or None)
        qs = Trabajador.objects.select_related("centro", "centro__coordinacion")
        return self.filtro.filtrar(qs) if self.request.GET else qs.filter(activo=True)

    def get(self, request, *args, **kwargs):
        if request.GET.get("formato") in ("excel", "pdf"):
            if not puede(request.user, "exportar"):
                messages.error(request, "No tienes permiso para exportar.")
                return redirect("personal:lista")
            qs = self.get_queryset()
            columnas = ["Núm. empleado", "Nombre completo", "Género", "Tipo de personal", "Puesto", "Centro educativo", "Coordinación de zona", "Correo institucional", "Teléfono"]
            filas = [[t.numero_empleado, t.nombre_completo, t.get_genero_display(), t.get_tipo_personal_display(), t.puesto, t.centro.nombre,
                      t.centro.coordinacion.nombre, t.correo_institucional or "Sin correo", t.telefono] for t in qs]
            registrar(request, "Exportación", "Padrón", f"Padrón de personal ({len(filas)} registros)")
            return exportar(request, "Padrón de personal", columnas, filas, _desc_filtros(self.filtro),
                            anchos=[.08, .17, .06, .09, .1, .16, .13, .14, .07])
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["filtro"] = self.filtro if self.request.GET else FiltroPersonalForm()
        ctx["total"] = self.object_list.count()
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["querystring"] = params.urlencode()
        return ctx


class TrabajadorDetailView(PermisoMixin, DetailView):
    model = Trabajador
    template_name = "personal/detalle.html"
    context_object_name = "t"

    def get_queryset(self):
        return Trabajador.objects.select_related("centro", "centro__coordinacion")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        t = self.object
        ctx["solicitudes"] = t.solicitudes_correo.all()
        ctx["inscripciones"] = t.inscripciones.select_related("curso").prefetch_related("asistencias", "curso__sesiones")
        ctx["constancias"] = [i.constancia for i in t.inscripciones.select_related("constancia") if hasattr(i, "constancia")]
        return ctx


class TrabajadorCreateView(PermisoMixin, CreateView):
    permiso = "editar"
    model = Trabajador
    form_class = TrabajadorForm
    template_name = "personal/form.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        registrar(self.request, "Alta", "Padrón", f"{self.object}")
        messages.success(self.request, f"Se registró a {self.object.nombre_completo}.")
        return response

    def get_success_url(self):
        return reverse("personal:detalle", args=[self.object.pk])


class TrabajadorUpdateView(PermisoMixin, UpdateView):
    permiso = "editar"
    model = Trabajador
    form_class = TrabajadorForm
    template_name = "personal/form.html"

    def form_valid(self, form):
        cambios = ", ".join(form.changed_data) or "sin cambios"
        response = super().form_valid(form)
        registrar(self.request, "Actualización", "Padrón", f"{self.object} · {cambios}")
        messages.success(self.request, "Datos actualizados.")
        return response

    def get_success_url(self):
        return reverse("personal:detalle", args=[self.object.pk])


# --------------------------------------------------------------------------- #
#  Importación masiva del padrón desde Excel
# --------------------------------------------------------------------------- #
COLUMNAS_PLANTILLA = [
    "numero_empleado", "nombre", "primer_apellido", "segundo_apellido", "genero (H/M)",
    "tipo_personal (DOCENTE/ADMINISTRATIVO)", "puesto", "clave_centro", "correo_personal", "telefono", "correo_institucional",
]


class PlantillaPadronView(PermisoMixin, View):
    permiso = "editar"

    def get(self, request):
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill

        wb = Workbook()
        ws = wb.active
        ws.title = "Padron"
        ws.append(COLUMNAS_PLANTILLA)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="0E0D71")
        ws.append(["12345", "María", "López", "Gómez", "M", "DOCENTE", "Docente de Matemáticas", "P001", "maria@gmail.com", "9611234567", ""])
        for i in range(1, len(COLUMNAS_PLANTILLA) + 1):
            ws.column_dimensions[chr(64 + i)].width = 24
        centros = wb.create_sheet("Centros")
        centros.append(["clave_centro", "nombre", "coordinacion"])
        for c in CentroEducativo.objects.select_related("coordinacion"):
            centros.append([c.clave, c.nombre, c.coordinacion.nombre])
        buffer = BytesIO()
        wb.save(buffer)
        response = HttpResponse(buffer.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        response["Content-Disposition"] = 'attachment; filename="plantilla_padron_sigecap.xlsx"'
        return response


MAX_FILAS_IMPORTACION = 10000


class ImportarPadronView(PermisoMixin, View):
    permiso = "editar"
    template_name = "personal/importar.html"

    def get(self, request):
        return render(request, self.template_name, {"form": ImportarPadronForm()})

    def post(self, request):
        form = ImportarPadronForm(request.POST, request.FILES)
        if not form.is_valid():
            return render(request, self.template_name, {"form": form})

        from openpyxl import load_workbook

        try:
            ws = load_workbook(form.cleaned_data["archivo"], read_only=True, data_only=True).worksheets[0]
        except Exception:
            form.add_error("archivo", "No se pudo leer el archivo. Verifica que sea la plantilla en formato .xlsx.")
            return render(request, self.template_name, {"form": form})

        centros = {c.clave.upper(): c for c in CentroEducativo.objects.all()}
        creados, actualizados, errores = 0, 0, []
        # Tope de filas por archivo: protege al servidor de archivos enormes (se puede importar en varias partes).
        filas = []
        for fila in ws.iter_rows(min_row=2, values_only=True):
            if any(v not in (None, "") for v in fila):
                filas.append(fila)
                if len(filas) > MAX_FILAS_IMPORTACION:
                    form.add_error("archivo", f"El archivo tiene más de {MAX_FILAS_IMPORTACION:,} filas. Divídelo en varios archivos.")
                    return render(request, self.template_name, {"form": form})
        with transaction.atomic():
            for n, fila in enumerate(filas, start=2):
                valores = [("" if v is None else str(v).strip()) for v in (list(fila) + [None] * 11)[:11]]
                if not any(valores):
                    continue
                num, nombre, ap1, ap2, genero, tipo, puesto, clave_centro, correo_p, tel, correo_i = valores
                centro = centros.get(clave_centro.upper())
                if not centro:
                    errores.append(f"Fila {n}: la clave de centro «{clave_centro}» no existe.")
                    continue
                datos = {
                    "nombre": nombre, "primer_apellido": ap1, "segundo_apellido": ap2, "genero": genero.upper()[:1],
                    "tipo_personal": tipo.upper(), "puesto": puesto, "centro": centro, "correo_personal": correo_p,
                    "telefono": tel, "correo_institucional": correo_i or None,
                }
                existente = Trabajador.objects.filter(numero_empleado=num.upper()).first()
                trabajador = existente or Trabajador(numero_empleado=num)
                for campo, valor in datos.items():
                    setattr(trabajador, campo, valor)
                try:
                    trabajador.full_clean()
                    trabajador.save()
                    actualizados += 1 if existente else 0
                    creados += 0 if existente else 1
                except ValidationError as e:
                    errores.append(f"Fila {n} ({num or 'sin número'}): " + "; ".join(f"{k}: {', '.join(v)}" for k, v in e.message_dict.items()))
        registrar(request, "Importación", "Padrón", f"{creados} nuevos, {actualizados} actualizados, {len(errores)} con error")
        return render(request, self.template_name, {"form": ImportarPadronForm(), "resultado": {"creados": creados, "actualizados": actualizados, "errores": errores}})


# --------------------------------------------------------------------------- #
#  Catálogos: coordinaciones de zona y centros educativos (Administrador)
# --------------------------------------------------------------------------- #
class CatalogosView(PermisoMixin, View):
    def get(self, request):
        return render(request, "personal/catalogos.html", {
            "coordinaciones": CoordinacionZona.objects.annotate(n_centros=Count("centros")),
            "centros": CentroEducativo.objects.select_related("coordinacion").annotate(n_personal=Count("trabajadores")),
        })


class _CatalogoFormView(PermisoMixin, View):
    permiso = "administrar"
    model = None
    form_class = None
    titulo = ""

    def get(self, request, pk=None):
        obj = get_object_or_404(self.model, pk=pk) if pk is not None else None
        return render(request, "personal/catalogo_form.html", {"form": self.form_class(instance=obj), "titulo": self.titulo, "obj": obj})

    def post(self, request, pk=None):
        obj = get_object_or_404(self.model, pk=pk) if pk is not None else None
        if request.POST.get("eliminar") and obj:
            try:
                obj.delete()
                registrar(request, "Eliminación", "Catálogos", f"{self.titulo}: {obj}")
                messages.success(request, "Registro eliminado.")
            except ProtectedError:
                messages.error(request, "No se puede eliminar porque tiene registros asociados. Puedes desactivarlo.")
            return redirect("personal:catalogos")
        form = self.form_class(request.POST, instance=obj)
        if form.is_valid():
            guardado = form.save()
            registrar(request, "Edición" if obj else "Alta", "Catálogos", f"{self.titulo}: {guardado}")
            messages.success(request, "Catálogo actualizado.")
            return redirect("personal:catalogos")
        return render(request, "personal/catalogo_form.html", {"form": form, "titulo": self.titulo, "obj": obj})


class CoordinacionFormView(_CatalogoFormView):
    model = CoordinacionZona
    form_class = CoordinacionForm
    titulo = "Coordinación de zona"


class CentroFormView(_CatalogoFormView):
    model = CentroEducativo
    form_class = CentroForm
    titulo = "Centro educativo"


