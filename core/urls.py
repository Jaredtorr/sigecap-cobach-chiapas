from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.PanelView.as_view(), name="panel"),
    path("entrar/", views.LoginView.as_view(), name="login"),
    path("salir/", views.LogoutView.as_view(), name="logout"),
    path("mi-cuenta/contrasena/", views.CambiarPasswordView.as_view(), name="password_cambiar"),
    path("usuarios/", views.UsuarioListView.as_view(), name="usuarios"),
    path("usuarios/nuevo/", views.UsuarioFormView.as_view(), name="usuario_nuevo"),
    path("usuarios/<int:pk>/", views.UsuarioFormView.as_view(), name="usuario_editar"),
    path("bitacora/", views.BitacoraView.as_view(), name="bitacora"),
    path("respaldos/", views.RespaldosView.as_view(), name="respaldos"),
    path("respaldos/<str:nombre>/", views.DescargarRespaldoView.as_view(), name="respaldo_descargar"),
]
