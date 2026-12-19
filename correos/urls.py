from django.urls import path

from . import views

app_name = "correos"

urlpatterns = [
    path("", views.SolicitudListView.as_view(), name="lista"),
    path("nueva/", views.SolicitudCreateView.as_view(), name="nueva"),
    path("sugerir/", views.SugerirCorreoView.as_view(), name="sugerir"),
    path("buscar-trabajador/", views.BuscarTrabajadorView.as_view(), name="buscar_trabajador"),
    path("<int:pk>/", views.SolicitudDetailView.as_view(), name="detalle"),
    path("<int:pk>/editar/", views.SolicitudUpdateView.as_view(), name="editar"),
]
