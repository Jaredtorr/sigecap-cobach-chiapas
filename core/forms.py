from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm

from .roles import DESCRIPCION_ROLES, ROLES
from .utils import BootstrapFormMixin

User = get_user_model()


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    error_messages = {
        "invalid_login": "Usuario o contraseña incorrectos.",
        "inactive": "Esta cuenta está desactivada. Comunícate con la administración del sistema.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Usuario"
        self.fields["username"].widget.attrs.update({"placeholder": "Tu usuario", "autofocus": True})
        self.fields["password"].widget.attrs.update({"placeholder": "••••••••"})


class CambiarPasswordForm(BootstrapFormMixin, PasswordChangeForm):
    pass


class UsuarioForm(BootstrapFormMixin, forms.ModelForm):
    """Alta y edición de usuarios del sistema (solo Administrador)."""

    rol = forms.ChoiceField(choices=[(r, r) for r in ROLES], help_text=" · ".join(f"{k}: {v}" for k, v in DESCRIPCION_ROLES.items()))
    area = forms.CharField(label="Área o departamento", max_length=150, required=False)
    password = forms.CharField(
        label="Contraseña temporal", widget=forms.PasswordInput, required=False,
        help_text="El usuario deberá cambiarla al iniciar sesión. Mínimo 8 caracteres.",
    )

    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "email", "is_active"]
        labels = {"username": "Usuario", "first_name": "Nombre(s)", "last_name": "Apellidos", "email": "Correo", "is_active": "Cuenta activa"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.es_nuevo = self.instance.pk is None
        self.fields["password"].required = self.es_nuevo
        if not self.es_nuevo:
            self.fields["password"].label = "Nueva contraseña temporal (opcional)"
            self.fields["password"].help_text = "Déjala vacía para no cambiarla. Si la escribes, el usuario deberá cambiarla al entrar."

    def clean_password(self):
        password = self.cleaned_data.get("password")
        if password:
            password_validation.validate_password(password, self.instance)
        return password
