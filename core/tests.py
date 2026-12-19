"""
Pruebas del sistema. Ejecutar con:  python manage.py test
Recorren las pantallas con cada rol, las exportaciones, el flujo de correos,
la asistencia, las constancias y las reglas de seguridad.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from capacitacion.models import Asistencia, Constancia, Curso, Inscripcion
from core.models import Bitacora
from core.roles import ADMINISTRADOR, CONSULTA, OPERADOR, asignar_rol
from correos.models import SolicitudCorreo
from personal.models import Trabajador

User = get_user_model()
PASSWORD = "Clave.Segura2026"


def crear_usuario(nombre, rol):
    u = User.objects.create_user(nombre, password=PASSWORD)
    asignar_rol(u, rol)
    u.perfil.debe_cambiar_password = False
    u.perfil.save()
    return u


@override_settings(STORAGES={"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
class BaseSigecap(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("inicializar", password=PASSWORD, verbosity=0)
        call_command("cargar_demo", personal=40, verbosity=0)
        cls.admin = crear_usuario("admin2", ADMINISTRADOR)
        cls.operador = crear_usuario("operador", OPERADOR)
        cls.consulta = crear_usuario("consulta", CONSULTA)
        cls.curso = Curso.objects.filter(inscripciones__constancia__isnull=False).distinct().first()
        cls.trabajador = Trabajador.objects.first()
        cls.solicitud = SolicitudCorreo.objects.first()
        cls.constancia = Constancia.objects.first()


class PantallasTest(BaseSigecap):
    def urls_lectura(self):
        return [
            reverse("core:panel"), reverse("personal:lista"), reverse("personal:detalle", args=[self.trabajador.pk]),
            reverse("personal:catalogos"), reverse("correos:lista"), reverse("correos:detalle", args=[self.solicitud.pk]),
            reverse("capacitacion:lista"), reverse("capacitacion:detalle", args=[self.curso.pk]), reverse("capacitacion:asistencia", args=[self.curso.pk]),
            reverse("capacitacion:constancias"), reverse("reportes:panel"), reverse("reportes:panel") + "?anio=2026",
            reverse("personal:lista") + "?q=a&genero=M&correo=si",
        ]

    def urls_edicion(self):
        return [reverse("personal:nuevo"), reverse("personal:editar", args=[self.trabajador.pk]), reverse("personal:importar"),
                reverse("correos:nueva"), reverse("capacitacion:nuevo"), reverse("capacitacion:editar", args=[self.curso.pk]),
                reverse("capacitacion:inscribir", args=[self.curso.pk]) + "?q="]

    def urls_admin(self):
        return [reverse("core:usuarios"), reverse("core:usuario_nuevo"), reverse("core:bitacora"), reverse("core:respaldos"),
                reverse("personal:zona_nueva"), reverse("personal:centro_nuevo")]

    def test_sin_sesion_redirige_al_login(self):
        r = self.client.get(reverse("core:panel"))
        self.assertRedirects(r, reverse("core:login") + "?next=/")

    def test_administrador_ve_todo(self):
        self.client.force_login(self.admin)
        for url in self.urls_lectura() + self.urls_edicion() + self.urls_admin():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_operador_edita_pero_no_administra(self):
        self.client.force_login(self.operador)
        for url in self.urls_lectura() + self.urls_edicion():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        for url in self.urls_admin():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_consulta_solo_lee(self):
        self.client.force_login(self.consulta)
        for url in self.urls_lectura():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        for url in self.urls_edicion() + self.urls_admin():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_verificacion_publica(self):
        r = self.client.get(reverse("verificar_codigo", args=[self.constancia.codigo_verificacion]))
        self.assertContains(r, "Constancia válida")
        from capacitacion.views import nombre_protegido

        self.assertContains(self.client.get(reverse("verificar") + f"?folio={self.constancia.folio}"), nombre_protegido(self.constancia.nombre_participante))
        self.assertContains(self.client.get(reverse("verificar") + "?folio=NO-EXISTE"), "No se encontró")


class ExportacionesTest(BaseSigecap):
    XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    def test_excel_y_pdf(self):
        self.client.force_login(self.consulta)
        casos = [(reverse("personal:lista"), True), (reverse("correos:lista"), True),
                 (reverse("capacitacion:participantes", args=[self.curso.pk]), True)]
        casos += [(reverse("reportes:exportar", args=[clave]), True) for clave in ["general", "centros", "zonas", "genero", "tipo", "solicitudes", "cursos"]]
        for url, _ in casos:
            with self.subTest(url=url):
                r = self.client.get(url + "?formato=excel")
                self.assertEqual(r["Content-Type"], self.XLSX)
                self.assertTrue(r.content.startswith(b"PK"))
                r = self.client.get(url + "?formato=pdf")
                self.assertEqual(r["Content-Type"], "application/pdf")
                self.assertTrue(r.content.startswith(b"%PDF"))
        r = self.client.get(reverse("reportes:exportar", args=["todos"]) + "?formato=excel")
        self.assertTrue(r.content.startswith(b"PK"))

    def test_constancias_pdf(self):
        self.client.force_login(self.consulta)
        r = self.client.get(reverse("capacitacion:constancia_pdf", args=[self.constancia.pk]))
        self.assertTrue(r.content.startswith(b"%PDF"))
        r = self.client.get(reverse("capacitacion:constancias_curso_pdf", args=[self.curso.pk]))
        self.assertTrue(r.content.startswith(b"%PDF"))

    def test_plantilla_e_importacion(self):
        from io import BytesIO

        from django.core.files.uploadedfile import SimpleUploadedFile
        from openpyxl import Workbook

        self.client.force_login(self.operador)
        self.assertTrue(self.client.get(reverse("personal:plantilla")).content.startswith(b"PK"))
        wb = Workbook()
        ws = wb.active
        ws.title = "Padron"
        ws.append(["numero_empleado", "nombre", "primer_apellido", "segundo_apellido", "genero", "tipo_personal", "puesto", "clave_centro", "correo_personal", "telefono", "correo_institucional"])
        ws.append(["IMP-001", "Prueba", "Importada", "", "M", "DOCENTE", "Docente", "DEMO-P01", "", "", ""])
        ws.append(["IMP-002", "Sin", "Centro", "", "H", "DOCENTE", "", "NO-EXISTE", "", "", ""])
        buffer = BytesIO()
        wb.save(buffer)
        archivo = SimpleUploadedFile("padron.xlsx", buffer.getvalue(), content_type=self.XLSX)
        r = self.client.post(reverse("personal:importar"), {"archivo": archivo})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Trabajador.objects.filter(numero_empleado="IMP-001").exists())
        self.assertFalse(Trabajador.objects.filter(numero_empleado="IMP-002").exists())
        self.assertEqual(len(r.context["resultado"]["errores"]), 1)


class FlujosTest(BaseSigecap):
    def test_flujo_solicitud_de_correo(self):
        self.client.force_login(self.operador)
        t = Trabajador.objects.filter(correo_institucional__isnull=True, solicitudes_correo__isnull=True).first()
        r = self.client.post(reverse("correos:nueva"), {"trabajador": t.pk, "tipo": "ALTA", "correo_propuesto": "", "solicitante": "Dirección",
                                                         "fecha_solicitud": timezone.localdate().isoformat()})
        s = SolicitudCorreo.objects.get(trabajador=t)
        self.assertRedirects(r, reverse("correos:detalle", args=[s.pk]))
        self.assertTrue(s.folio.startswith("SOL-"))
        # No se permite otra solicitud de alta abierta para la misma persona
        r = self.client.post(reverse("correos:nueva"), {"trabajador": t.pk, "tipo": "ALTA", "solicitante": "Dirección", "fecha_solicitud": timezone.localdate().isoformat()})
        self.assertEqual(SolicitudCorreo.objects.filter(trabajador=t).count(), 1)
        # Sin correo propuesto ni asignado no se puede marcar como atendida
        SolicitudCorreo.objects.filter(pk=s.pk).update(correo_propuesto="")
        self.client.post(reverse("correos:detalle", args=[s.pk]), {"estado": "ATENDIDA", "correo_asignado": ""})
        s.refresh_from_db()
        self.assertEqual(s.estado, "PENDIENTE")
        self.client.post(reverse("correos:detalle", args=[s.pk]), {"estado": "ATENDIDA", "correo_asignado": "nuevo.correo@cobach.edu.mx"})
        s.refresh_from_db()
        t.refresh_from_db()
        self.assertEqual(s.estado, "ATENDIDA")
        self.assertEqual(t.correo_institucional, "nuevo.correo@cobach.edu.mx")
        self.assertEqual(s.historial.count(), 2)

    def test_consulta_no_puede_cambiar_estado(self):
        self.client.force_login(self.consulta)
        s = SolicitudCorreo.objects.filter(estado="PENDIENTE").first()
        self.client.post(reverse("correos:detalle", args=[s.pk]), {"estado": "CANCELADA"})
        s.refresh_from_db()
        self.assertEqual(s.estado, "PENDIENTE")

    def test_curso_asistencia_y_constancia(self):
        self.client.force_login(self.operador)
        hoy = timezone.localdate()
        datos = {"nombre": "Curso de prueba", "objetivo": "Probar", "modalidad": "PRESENCIAL", "fecha_inicio": hoy.isoformat(),
                 "fecha_fin": (hoy + timedelta(days=6)).isoformat(), "horario": "10 a 12", "duracion_horas": 10, "responsable": "Depto",
                 "instructor": "Instructora", "cupo": 2, "dirigido_a": "TODOS", "asistencia_minima": 80, "tipo_constancia": "ACREDITACION", "estado": "EN_CURSO"}
        self.client.post(reverse("capacitacion:nuevo"), datos)
        curso = Curso.objects.get(nombre="Curso de prueba")
        self.assertTrue(curso.clave.startswith("CAP-"))
        self.assertEqual(curso.sesiones.count(), 5)
        personas = list(Trabajador.objects.filter(activo=True)[:3])
        # El cupo es 2: inscribir 3 se rechaza
        self.client.post(reverse("capacitacion:inscribir", args=[curso.pk]), {"trabajadores": [p.pk for p in personas]})
        self.assertEqual(curso.inscripciones.count(), 0)
        self.client.post(reverse("capacitacion:inscribir", args=[curso.pk]), {"trabajadores": [p.pk for p in personas[:2]]})
        self.assertEqual(curso.inscripciones.count(), 2)
        a, b = curso.inscripciones.order_by("pk")
        sesiones = list(curso.sesiones.all())
        marcas = [f"{a.pk}-{s.pk}" for s in sesiones] + [f"{b.pk}-{s.pk}" for s in sesiones[:2]]
        self.client.post(reverse("capacitacion:asistencia", args=[curso.pk]), {"asistio": marcas})
        self.assertEqual(Asistencia.objects.filter(inscripcion=a, presente=True).count(), 5)
        self.assertTrue(Inscripcion.objects.get(pk=a.pk).acredita)
        self.assertFalse(Inscripcion.objects.get(pk=b.pk).acredita)
        self.client.post(reverse("capacitacion:emitir_constancias", args=[curso.pk]))
        self.assertTrue(Constancia.objects.filter(inscripcion=a).exists())
        self.assertFalse(Constancia.objects.filter(inscripcion=b).exists())
        c = Constancia.objects.get(inscripcion=a)
        self.assertRegex(c.folio, r"^COBACH-DTEPD-\d{4}-\d{5}$")
        # Con constancia no se puede dar de baja
        self.client.post(reverse("capacitacion:cambiar_inscripcion", args=[a.pk]))
        self.assertEqual(Inscripcion.objects.get(pk=a.pk).estado, "INSCRITO")

    def test_cancelar_constancia_solo_admin(self):
        c = Constancia.objects.filter(vigente=True).first()
        self.client.force_login(self.operador)
        self.assertEqual(self.client.post(reverse("capacitacion:cancelar_constancia", args=[c.pk]), {"motivo": "x"}).status_code, 403)
        self.client.force_login(self.admin)
        self.client.post(reverse("capacitacion:cancelar_constancia", args=[c.pk]), {"motivo": "Error en el nombre"})
        c.refresh_from_db()
        self.assertFalse(c.vigente)
        self.assertContains(self.client.get(reverse("verificar_codigo", args=[c.codigo_verificacion])), "cancelada")

    def test_respaldo(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as carpeta, self.settings(SIGECAP_RESPALDOS_DIR=Path(carpeta)):
            self.client.force_login(self.admin)
            self.client.post(reverse("core:respaldos"))
            archivos = list(Path(carpeta).glob("*.json.gz"))
            self.assertEqual(len(archivos), 1)
            r = self.client.get(reverse("core:respaldo_descargar", args=[archivos[0].name]))
            self.assertEqual(r.status_code, 200)
            self.assertEqual(self.client.get(reverse("core:respaldo_descargar", args=["..%2Fsettings.py"])).status_code, 404)


class SeguridadTest(BaseSigecap):
    def test_bloqueo_por_intentos_fallidos(self):
        url = reverse("core:login")
        for _ in range(5):
            self.client.post(url, {"username": "operador", "password": "incorrecta"})
        r = self.client.post(url, {"username": "operador", "password": PASSWORD})
        self.assertEqual(r.status_code, 200)  # sigue en el login: cuenta bloqueada temporalmente
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_correcto_registra_bitacora(self):
        r = self.client.post(reverse("core:login"), {"username": "operador", "password": PASSWORD})
        self.assertRedirects(r, reverse("core:panel"))
        self.assertTrue(Bitacora.objects.filter(usuario=self.operador, accion__icontains="inicio").exists())

    def test_cambio_de_contrasena_obligatorio(self):
        admin = User.objects.get(username="admin")
        self.client.force_login(admin)
        self.assertRedirects(self.client.get(reverse("core:panel")), reverse("core:password_cambiar"))

    def test_no_se_queda_sin_administradores(self):
        self.client.force_login(self.admin)
        unico = User.objects.get(username="admin")
        datos = {"username": "admin", "first_name": "A", "last_name": "B", "email": "", "is_active": "on", "rol": "Consulta", "area": ""}
        # Hay dos admins (admin y admin2): se puede bajar uno, pero no ambos
        self.client.post(reverse("core:usuario_editar", args=[unico.pk]), datos)
        r = self.client.post(reverse("core:usuario_editar", args=[self.admin.pk]), {**datos, "username": "admin2", "rol": "Consulta"})
        self.assertContains(r, "No puedes cambiar tu propio rol")
