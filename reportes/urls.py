from django.urls import path

from . import views

app_name = "reportes"

urlpatterns = [
    path("", views.PanelReportesView.as_view(), name="panel"),
    path("exportar/<slug:clave>/", views.ExportarReporteView.as_view(), name="exportar"),
]
