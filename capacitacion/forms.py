from django import forms

from core.utils import BootstrapFormMixin
from personal.models import CentroEducativo, CoordinacionZona

from .models import Curso, Sesion

FECHA = {"type": "date"}


class CursoForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Curso
        fields = [
            "nombre", "objetivo", "descripcion", "modalidad", "fecha_inicio", "fecha_fin", "horario", "duracion_horas",
            "sede", "responsable", "instructor", "cupo", "dirigido_a", "asistencia_minima", "tipo_constancia", "estado",
        ]
        widgets = {
            "objetivo": forms.Textarea(attrs={"rows": 2}),
            "descripcion": forms.Textarea(attrs={"rows": 3}),
            "fecha_inicio": forms.DateInput(attrs=FECHA, format="%Y-%m-%d"),
            "fecha_fin": forms.DateInput(attrs=FECHA, format="%Y-%m-%d"),
        }


class SesionForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Sesion
        fields = ["fecha", "tema"]
        widgets = {"fecha": forms.DateInput(attrs=FECHA, format="%Y-%m-%d")}


DIAS = [(0, "Lunes"), (1, "Martes"), (2, "Miércoles"), (3, "Jueves"), (4, "Viernes"), (5, "Sábado"), (6, "Domingo")]


class GenerarSesionesForm(forms.Form):
    dias = forms.TypedMultipleChoiceField(choices=DIAS, coerce=int, initial=[0, 1, 2, 3, 4], widget=forms.CheckboxSelectMultiple(attrs={"class": "form-check-input"}), label="Días en que hay sesión")


class FiltroCursosForm(BootstrapFormMixin, forms.Form):
    q = forms.CharField(required=False, label="Buscar", widget=forms.TextInput(attrs={"placeholder": "Clave, nombre o instructor"}))
    estado = forms.ChoiceField(choices=[("", "Todos los estados")] + list(Curso.Estado.choices), required=False)
    modalidad = forms.ChoiceField(choices=[("", "Todas las modalidades")] + list(Curso.Modalidad.choices), required=False)
    anio = forms.IntegerField(required=False, label="Año", widget=forms.NumberInput(attrs={"placeholder": "Año"}))


class BuscarParticipantesForm(BootstrapFormMixin, forms.Form):
    q = forms.CharField(required=False, label="Buscar personal", widget=forms.TextInput(attrs={"placeholder": "Nombre o número de empleado"}))
    coordinacion = forms.ModelChoiceField(CoordinacionZona.objects.all(), required=False, empty_label="Todas las zonas", label="Zona")
    centro = forms.ModelChoiceField(CentroEducativo.objects.all(), required=False, empty_label="Todos los centros", label="Centro")
