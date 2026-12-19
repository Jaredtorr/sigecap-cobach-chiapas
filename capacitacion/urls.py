from django.urls import path

from . import views

app_name = "capacitacion"

urlpatterns = [
    path("", views.CursoListView.as_view(), name="lista"),
    path("nuevo/", views.CursoCreateView.as_view(), name="nuevo"),
    path("<int:pk>/", views.CursoDetailView.as_view(), name="detalle"),
    path("<int:pk>/editar/", views.CursoUpdateView.as_view(), name="editar"),
    path("<int:pk>/inscribir/", views.InscribirView.as_view(), name="inscribir"),
    path("inscripcion/<int:pk>/cambiar/", views.CambiarInscripcionView.as_view(), name="cambiar_inscripcion"),
    path("<int:pk>/asistencia/", views.AsistenciaView.as_view(), name="asistencia"),
    path("<int:pk>/sesiones/", views.SesionesView.as_view(), name="sesiones"),
    path("<int:pk>/participantes/", views.ListaParticipantesView.as_view(), name="participantes"),
    path("<int:pk>/lista-firmas/", views.ListaAsistenciaImprimibleView.as_view(), name="lista_firmas"),
    path("<int:pk>/constancias/emitir/", views.EmitirConstanciasView.as_view(), name="emitir_constancias"),
    path("<int:pk>/constancias/pdf/", views.ConstanciasCursoPdfView.as_view(), name="constancias_curso_pdf"),
    path("constancias/", views.ConstanciaListView.as_view(), name="constancias"),
    path("constancias/<int:pk>/pdf/", views.ConstanciaPdfView.as_view(), name="constancia_pdf"),
    path("constancias/<int:pk>/cancelar/", views.CancelarConstanciaView.as_view(), name="cancelar_constancia"),
]
