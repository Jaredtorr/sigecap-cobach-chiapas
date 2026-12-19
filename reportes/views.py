from django import forms
from django.http import Http404
from django.utils import timezone
from django.views import View
from django.shortcuts import render

from core.utils import BootstrapFormMixin, PermisoMixin, registrar
from personal.models import CoordinacionZona

from .datos import REPORTES
from .exportar import a_excel, a_pdf


class FiltroReportesForm(BootstrapFormMixin, forms.Form):
    coordinacion = forms.ModelChoiceField(CoordinacionZona.objects.all(), required=False, empty_label="Todas las coordinaciones de zona", label="Coordinación de zona")
    anio = forms.IntegerField(required=False, label="Año (capacitación y solicitudes)", widget=forms.NumberInput(attrs={"placeholder": "Todos los años"}))


def _filtros(request):
    form = FiltroReportesForm(request.GET or None)
    filtros = form.cleaned_data if form.is_valid() else {}
    partes = []
    if filtros.get("coordinacion"):
        partes.append(f"Coordinación: {filtros['coordinacion']}")
    if filtros.get("anio"):
        partes.append(f"Año: {filtros['anio']}")
    return form, filtros, " · ".join(partes) or "Todo el Colegio"


class PanelReportesView(PermisoMixin, View):
    def get(self, request):
        form, filtros, descripcion = _filtros(request)
        reportes = {clave: funcion(filtros) for clave, funcion in REPORTES.items()}
        params = request.GET.copy()
        params.pop("formato", None)
        return render(request, "reportes/panel.html", {
            "form": form, "reportes": reportes, "descripcion": descripcion, "kpis": reportes["general"]["kpis"], "querystring": params.urlencode(),
        })


class ExportarReporteView(PermisoMixin, View):
    permiso = "exportar"

    def get(self, request, clave):
        _, filtros, descripcion = _filtros(request)
        formato = request.GET.get("formato", "excel")

        if clave == "todos":
            reportes = [funcion(filtros) for funcion in REPORTES.values()]
            registrar(request, "Exportación", "Reportes", f"Todos los reportes ({formato}) · {descripcion}")
            if formato == "excel":
                primero, *resto = reportes
                return a_excel(primero["titulo"], primero["columnas"], primero["filas"], descripcion,
                               hojas_extra={r["titulo"][:31]: (r["columnas"], r["filas"]) for r in resto})
            raise Http404

        if clave not in REPORTES:
            raise Http404
        r = REPORTES[clave](filtros)
        registrar(request, "Exportación", "Reportes", f"{r['titulo']} ({formato}) · {descripcion}")
        if formato == "pdf":
            return a_pdf(r["titulo"], r["columnas"], r["filas"], f"{descripcion} · Corte al {timezone.localtime():%d/%m/%Y}", anchos=r.get("anchos"))
        return a_excel(r["titulo"], r["columnas"], r["filas"], descripcion)
