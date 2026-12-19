import unicodedata

from django import forms
from django.conf import settings

from core.utils import BootstrapFormMixin
from personal.models import CoordinacionZona, Trabajador

from .models import SolicitudCorreo


def sugerir_correo(trabajador: Trabajador) -> str:
    """Propone nombre.apellido@dominio (sin acentos ni espacios)."""
    def limpio(texto: str) -> str:
        texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
        return "".join(ch for ch in texto.lower() if ch.isalnum())

    dominio = getattr(settings, "SIGECAP_DOMINIO_CORREO", "cobach.edu.mx")
    base = f"{limpio(trabajador.nombre.split()[0])}.{limpio(trabajador.primer_apellido)}"
    correo, n = f"{base}@{dominio}", 1
    while Trabajador.objects.filter(correo_institucional=correo).exclude(pk=trabajador.pk).exists():
        n += 1
        correo = f"{base}{n}@{dominio}"
    return correo


class SolicitudForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = SolicitudCorreo
        fields = ["trabajador", "tipo", "correo_propuesto", "solicitante", "oficio", "fecha_solicitud", "observaciones"]
        widgets = {"fecha_solicitud": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"), "observaciones": forms.Textarea(attrs={"rows": 3})}
        help_texts = {"correo_propuesto": "Si lo dejas vacío se propone uno con el formato nombre.apellido."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Con miles de trabajadores una lista desplegable sería enorme: se usa un buscador (campo oculto + búsqueda en vivo).
        campo = self.fields["trabajador"]
        campo.queryset = Trabajador.objects.filter(activo=True).select_related("centro")
        campo.widget = forms.HiddenInput()
        campo.error_messages["invalid_choice"] = "Elige un trabajador activo de la lista de resultados."
        self.trabajador_elegido = self._trabajador_inicial()

    def _trabajador_inicial(self):
        valor = self.data.get(self.add_prefix("trabajador")) if self.is_bound else self.initial.get("trabajador") or self.instance.trabajador_id
        if not valor:
            return None
        try:
            return Trabajador.objects.select_related("centro").filter(pk=int(getattr(valor, "pk", valor))).first()
        except (TypeError, ValueError):
            return None

    def clean(self):
        datos = super().clean()
        trabajador = datos.get("trabajador")
        if trabajador and not datos.get("correo_propuesto") and datos.get("tipo") in (SolicitudCorreo.Tipo.ALTA, SolicitudCorreo.Tipo.REACTIVACION):
            datos["correo_propuesto"] = sugerir_correo(trabajador)
            self.instance.correo_propuesto = datos["correo_propuesto"]
        return datos


class CambioEstadoForm(BootstrapFormMixin, forms.Form):
    estado = forms.ChoiceField(label="Nuevo estado")
    correo_asignado = forms.EmailField(label="Correo institucional asignado", required=False)
    comentario = forms.CharField(label="Comentario", required=False, widget=forms.Textarea(attrs={"rows": 2}))

    def __init__(self, *args, solicitud: SolicitudCorreo, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["estado"].choices = solicitud.estados_siguientes
        self.fields["correo_asignado"].initial = solicitud.correo_asignado or solicitud.correo_propuesto


class FiltroSolicitudesForm(BootstrapFormMixin, forms.Form):
    q = forms.CharField(label="Buscar", required=False, widget=forms.TextInput(attrs={"placeholder": "Folio, nombre o número de empleado"}))
    estado = forms.ChoiceField(choices=[("", "Todos los estados")] + list(SolicitudCorreo.Estado.choices), required=False)
    tipo = forms.ChoiceField(choices=[("", "Todos los tipos")] + list(SolicitudCorreo.Tipo.choices), required=False)
    coordinacion = forms.ModelChoiceField(CoordinacionZona.objects.all(), required=False, empty_label="Todas las zonas", label="Coordinación de zona")
    desde = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}), label="Desde")
    hasta = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}), label="Hasta")

    def filtrar(self, qs):
        if not self.is_valid():
            return qs
        from django.db.models import Q

        d = self.cleaned_data
        if d.get("q"):
            for p in d["q"].split():
                qs = qs.filter(Q(folio__icontains=p) | Q(trabajador__nombre__icontains=p) | Q(trabajador__primer_apellido__icontains=p)
                               | Q(trabajador__segundo_apellido__icontains=p) | Q(trabajador__numero_empleado__icontains=p))
        if d.get("estado"):
            qs = qs.filter(estado=d["estado"])
        if d.get("tipo"):
            qs = qs.filter(tipo=d["tipo"])
        if d.get("coordinacion"):
            qs = qs.filter(trabajador__centro__coordinacion=d["coordinacion"])
        if d.get("desde"):
            qs = qs.filter(fecha_solicitud__gte=d["desde"])
        if d.get("hasta"):
            qs = qs.filter(fecha_solicitud__lte=d["hasta"])
        return qs
