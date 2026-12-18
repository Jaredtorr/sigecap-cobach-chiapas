from django.urls import path

from . import views

app_name = "personal"

urlpatterns = [
    path("", views.TrabajadorListView.as_view(), name="lista"),
    path("nuevo/", views.TrabajadorCreateView.as_view(), name="nuevo"),
    path("<int:pk>/", views.TrabajadorDetailView.as_view(), name="detalle"),
    path("<int:pk>/editar/", views.TrabajadorUpdateView.as_view(), name="editar"),
    path("importar/", views.ImportarPadronView.as_view(), name="importar"),
    path("importar/plantilla/", views.PlantillaPadronView.as_view(), name="plantilla"),
    path("catalogos/", views.CatalogosView.as_view(), name="catalogos"),
    path("catalogos/zona/nueva/", views.CoordinacionFormView.as_view(), name="zona_nueva"),
    path("catalogos/zona/<int:pk>/", views.CoordinacionFormView.as_view(), name="zona_editar"),
    path("catalogos/centro/nuevo/", views.CentroFormView.as_view(), name="centro_nuevo"),
    path("catalogos/centro/<int:pk>/", views.CentroFormView.as_view(), name="centro_editar"),
]
