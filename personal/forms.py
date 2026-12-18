from django import forms

from core.utils import BootstrapFormMixin

from .models import CentroEducativo, CoordinacionZona, Trabajador


class TrabajadorForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Trabajador
        fields = [
            "numero_empleado", "nombre", "primer_apellido", "segundo_apellido", "genero", "tipo_personal",
            "puesto", "centro", "correo_personal", "telefono", "correo_institucional", "activo",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["centro"].queryset = CentroEducativo.objects.filter(activo=True).select_related("coordinacion")
        self.fields["centro"].label_from_instance = lambda c: f"{c.clave} · {c.nombre} ({c.coordinacion.nombre})"


class CoordinacionForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = CoordinacionZona
        fields = ["clave", "nombre", "sede", "activo"]


class CentroForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = CentroEducativo
        fields = ["clave", "nombre", "tipo", "coordinacion", "municipio", "activo"]


class FiltroPersonalForm(BootstrapFormMixin, forms.Form):
    q = forms.CharField(label="Buscar", required=False, widget=forms.TextInput(attrs={"placeholder": "Nombre, número de empleado o correo"}))
    coordinacion = forms.ModelChoiceField(CoordinacionZona.objects.all(), required=False, empty_label="Todas las zonas", label="Coordinación de zona")
    centro = forms.ModelChoiceField(CentroEducativo.objects.select_related("coordinacion"), required=False, empty_label="Todos los centros", label="Centro educativo")
    genero = forms.ChoiceField(choices=[("", "Hombres y mujeres")] + list(Trabajador.Genero.choices), required=False, label="Género")
    tipo_personal = forms.ChoiceField(choices=[("", "Todo el personal")] + list(Trabajador.TipoPersonal.choices), required=False, label="Tipo de personal")
    correo = forms.ChoiceField(choices=[("", "Con y sin correo"), ("si", "Con correo institucional"), ("no", "Sin correo institucional")], required=False, label="Correo")
    activo = forms.ChoiceField(choices=[("si", "Activos"), ("no", "Inactivos"), ("", "Activos e inactivos")], required=False, label="Estado", initial="si")

    def filtrar(self, qs):
        if not self.is_valid():
            return qs.filter(activo=True)
        d = self.cleaned_data
        from django.db.models import Q

        if d.get("q"):
            for palabra in d["q"].split():
                qs = qs.filter(
                    Q(nombre__icontains=palabra) | Q(primer_apellido__icontains=palabra) | Q(segundo_apellido__icontains=palabra)
                    | Q(numero_empleado__icontains=palabra) | Q(correo_institucional__icontains=palabra)
                )
        if d.get("coordinacion"):
            qs = qs.filter(centro__coordinacion=d["coordinacion"])
        if d.get("centro"):
            qs = qs.filter(centro=d["centro"])
        if d.get("genero"):
            qs = qs.filter(genero=d["genero"])
        if d.get("tipo_personal"):
            qs = qs.filter(tipo_personal=d["tipo_personal"])
        if d.get("correo") == "si":
            qs = qs.exclude(correo_institucional__isnull=True)
        elif d.get("correo") == "no":
            qs = qs.filter(correo_institucional__isnull=True)
        activo = self.data.get("activo", "si")
        if activo == "si":
            qs = qs.filter(activo=True)
        elif activo == "no":
            qs = qs.filter(activo=False)
        return qs


class ImportarPadronForm(BootstrapFormMixin, forms.Form):
    archivo = forms.FileField(label="Archivo de Excel (.xlsx)", help_text="Descarga la plantilla, llénala y súbela aquí.")

    def clean_archivo(self):
        archivo = self.cleaned_data["archivo"]
        if not archivo.name.lower().endswith(".xlsx"):
            raise forms.ValidationError("El archivo debe ser de Excel (.xlsx).")
        if archivo.size > 5 * 1024 * 1024:
            raise forms.ValidationError("El archivo no debe pesar más de 5 MB.")
        return archivo
