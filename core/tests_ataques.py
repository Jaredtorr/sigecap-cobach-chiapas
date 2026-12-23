"""
Pruebas de ataque más agresivas: datos basura y extremos (fuzzing), abuso de recursos,
manipulación de peticiones, fijación de sesión, asignación masiva de campos y
suplantación de IP. Ninguna debe provocar un error 500 ni saltarse permisos.
"""
import random
import string
from datetime import timedelta
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import Workbook

from capacitacion.models import Constancia, Curso, Sesion
from core.models import Bitacora, IntentoLogin
from core.roles import ADMINISTRADOR, CONSULTA, OPERADOR, asignar_rol
from correos.models import SolicitudCorreo
from personal.models import CentroEducativo, Trabajador

User = get_user_model()
PASSWORD = "Clave.Segura2026"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

BASURA = [
    "", " ", "\x00", "a\x00b", "' OR 1=1 --", "<script>alert(1)</script>", "{{ 7*7 }}", "{% debug %}", "${7*7}", "../../../etc/passwd",
    "%00", "%s%s%s%n", "\u202e\u0644\u0627", "😀" * 50, "A" * 10000, "-1", "0", "99999999999999999999", "1e309", "NaN", "null", "[]", "{}",
    "2026-02-30", "9999-12-31", "0000-00-00", "<img src=x onerror=alert(1)>", "javascript:alert(1)", "=cmd|' /C calc'!A0", "\r\nSet-Cookie: x=1",
]


def usuario(nombre, rol):
    u = User.objects.create_user(nombre, password=PASSWORD)
    asignar_rol(u, rol)
    u.perfil.debe_cambiar_password = False
    u.perfil.save()
    return u


class BaseAtaque(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_demo", personal=15, verbosity=0)
        cls.admin = usuario("admin_a", ADMINISTRADOR)
        cls.operador = usuario("operador_a", OPERADOR)
        cls.consulta = usuario("consulta_a", CONSULTA)
        cls.curso = Curso.objects.first()
        cls.trabajador = Trabajador.objects.first()
        cls.centro = CentroEducativo.objects.first()
        cls.solicitud = SolicitudCorreo.objects.filter(estado="PENDIENTE").first()


class FuzzingTest(BaseAtaque):
    """Manda basura a cada formulario y filtro: el sistema debe responder 200/302/400/404, nunca 500."""

    def comprobar(self, metodo, url, datos):
        r = getattr(self.client, metodo)(url, datos)
        self.assertIn(r.status_code, (200, 302, 400, 403, 404), f"{metodo.upper()} {url} con {str(datos)[:80]!r} → {r.status_code}")

    def test_filtros_y_busquedas(self):
        self.client.force_login(self.admin)
        urls = [reverse("personal:lista"), reverse("correos:lista"), reverse("capacitacion:lista"), reverse("capacitacion:constancias"),
                reverse("core:bitacora"), reverse("reportes:panel"), reverse("capacitacion:inscribir", args=[self.curso.pk]),
                reverse("correos:buscar_trabajador"), reverse("correos:sugerir"), reverse("verificar"), reverse("correos:nueva"), reverse("personal:importar")]
        campos = ["q", "page", "estado", "tipo", "genero", "tipo_personal", "coordinacion", "centro", "correo", "activo", "desde", "hasta",
                  "anio", "modalidad", "folio", "formato", "trabajador"]
        for url in urls:
            for valor in BASURA:
                self.comprobar("get", url, {c: valor for c in campos})

    def test_formularios_de_alta(self):
        self.client.force_login(self.admin)
        formularios = {
            reverse("personal:nuevo"): ["numero_empleado", "nombre", "primer_apellido", "segundo_apellido", "genero", "tipo_personal", "puesto", "centro",
                                        "correo_personal", "telefono", "correo_institucional"],
            reverse("correos:nueva"): ["trabajador", "tipo", "correo_propuesto", "solicitante", "oficio", "fecha_solicitud", "observaciones"],
            reverse("capacitacion:nuevo"): ["nombre", "objetivo", "descripcion", "modalidad", "fecha_inicio", "fecha_fin", "horario", "duracion_horas",
                                            "sede", "responsable", "instructor", "cupo", "dirigido_a", "asistencia_minima", "tipo_constancia", "estado"],
            reverse("core:usuario_nuevo"): ["username", "first_name", "last_name", "email", "rol", "area", "password"],
            reverse("personal:zona_nueva"): ["clave", "nombre", "sede"],
            reverse("personal:centro_nuevo"): ["clave", "nombre", "tipo", "coordinacion", "municipio"],
        }
        rnd = random.Random(1)
        for url, campos in formularios.items():
            for valor in BASURA:
                self.comprobar("post", url, {c: valor for c in campos})
            for _ in range(15):  # combinaciones aleatorias
                self.comprobar("post", url, {c: rnd.choice(BASURA) for c in campos})

    def test_acciones_con_datos_invalidos(self):
        self.client.force_login(self.admin)
        acciones = [
            (reverse("correos:detalle", args=[self.solicitud.pk]), ["estado", "comentario", "correo_asignado"]),
            (reverse("capacitacion:asistencia", args=[self.curso.pk]), ["asistio"]),
            (reverse("capacitacion:sesiones", args=[self.curso.pk]), ["accion", "fecha", "tema", "dias", "sesion"]),
            (reverse("capacitacion:inscribir", args=[self.curso.pk]), ["trabajadores"]),
            (reverse("capacitacion:emitir_constancias", args=[self.curso.pk]), ["inscripciones"]),
            (reverse("capacitacion:cancelar_constancia", args=[Constancia.objects.first().pk]), ["motivo"]),
        ]
        for url, campos in acciones:
            for valor in BASURA:
                self.comprobar("post", url, {c: valor for c in campos})
        self.comprobar("post", reverse("capacitacion:sesiones", args=[self.curso.pk]), {"accion": "eliminar", "sesion": Sesion.objects.exclude(curso=self.curso).first().pk})

    def test_ids_inexistentes(self):
        self.client.force_login(self.admin)
        for nombre in ["personal:detalle", "personal:editar", "correos:detalle", "correos:editar", "capacitacion:detalle", "capacitacion:asistencia",
                       "capacitacion:constancia_pdf", "core:usuario_editar", "personal:zona_editar", "personal:centro_editar"]:
            for pk in [0, 999999999, 2**31 + 5]:
                with self.subTest(nombre=nombre, pk=pk):
                    self.assertEqual(self.client.get(reverse(nombre, args=[pk])).status_code, 404)
        for raro in ["/personal/abc/", "/personal/-1/", "/verificar/no-es-uuid/", "/capacitacion/1.5/"]:
            self.assertEqual(self.client.get(raro).status_code, 404)


class AbusoDeRecursosTest(BaseAtaque):
    def test_curso_con_fechas_absurdas(self):
        """Un periodo de miles de años generaría millones de sesiones y tumbaría el servidor."""
        self.client.force_login(self.operador)
        hoy = timezone.localdate()
        datos = {"nombre": "Curso eterno", "objetivo": "x", "modalidad": "PRESENCIAL", "fecha_inicio": hoy.isoformat(), "fecha_fin": "9999-12-31",
                 "horario": "x", "duracion_horas": 10, "responsable": "r", "instructor": "i", "dirigido_a": "TODOS", "asistencia_minima": 80,
                 "tipo_constancia": "ACREDITACION", "estado": "PROGRAMADO"}
        r = self.client.post(reverse("capacitacion:nuevo"), datos)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Curso.objects.filter(nombre="Curso eterno").exists())
        self.assertLess(Sesion.objects.count(), 5000)

    def test_numeros_fuera_de_rango(self):
        self.client.force_login(self.operador)
        hoy = timezone.localdate()
        base = {"nombre": "C", "objetivo": "x", "modalidad": "PRESENCIAL", "fecha_inicio": hoy.isoformat(), "fecha_fin": (hoy + timedelta(days=3)).isoformat(),
                "horario": "x", "responsable": "r", "instructor": "i", "dirigido_a": "TODOS", "tipo_constancia": "ACREDITACION", "estado": "PROGRAMADO"}
        for extra in [{"duracion_horas": 0, "asistencia_minima": 80}, {"duracion_horas": -5, "asistencia_minima": 80}, {"duracion_horas": 10**12, "asistencia_minima": 80},
                      {"duracion_horas": 10, "asistencia_minima": 150}, {"duracion_horas": 10, "asistencia_minima": 80, "cupo": -3}, {"duracion_horas": 10, "asistencia_minima": 80, "cupo": 10**12}]:
            with self.subTest(extra=extra):
                r = self.client.post(reverse("capacitacion:nuevo"), {**base, **extra})
                self.assertEqual(r.status_code, 200)
        self.assertFalse(Curso.objects.filter(nombre="C").exists())

    def test_importacion_con_demasiadas_filas(self):
        """Un Excel con cientos de miles de filas no debe procesarse completo en una sola petición."""
        wb = Workbook(write_only=True)
        ws = wb.create_sheet("Padron")
        ws.append(["numero_empleado", "nombre", "primer_apellido", "segundo_apellido", "genero", "tipo_personal", "puesto", "clave_centro", "correo_personal", "telefono", "correo_institucional"])
        for i in range(60000):
            ws.append([f"B-{i}", "N", "A", "", "H", "DOCENTE", "", self.centro.clave, "", "", ""])
        buffer = BytesIO()
        wb.save(buffer)
        self.client.force_login(self.operador)
        r = self.client.post(reverse("personal:importar"), {"archivo": SimpleUploadedFile("grande.xlsx", buffer.getvalue(), content_type=XLSX)})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Trabajador.objects.filter(numero_empleado__startswith="B-").exists())
        self.assertTrue(r.context["form"].errors)

    def test_busqueda_muy_larga(self):
        self.client.force_login(self.admin)
        for url in [reverse("personal:lista"), reverse("correos:buscar_trabajador")]:
            self.assertEqual(self.client.get(url, {"q": "palabra " * 3000}).status_code, 200)


class ManipulacionTest(BaseAtaque):
    def test_metodos_no_permitidos(self):
        self.client.force_login(self.admin)
        for url in [reverse("capacitacion:emitir_constancias", args=[self.curso.pk]), reverse("capacitacion:cancelar_constancia", args=[Constancia.objects.first().pk]),
                    reverse("capacitacion:cambiar_inscripcion", args=[self.curso.inscripciones.first().pk]), reverse("capacitacion:sesiones", args=[self.curso.pk])]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 405)  # acciones que cambian datos nunca por GET
        self.assertEqual(self.client.delete(reverse("personal:detalle", args=[self.trabajador.pk])).status_code, 405)

    def test_asignacion_masiva_de_campos(self):
        """Mandar campos extra (is_superuser, folio, vigente…) no debe tener efecto."""
        self.client.force_login(self.admin)
        r = self.client.post(reverse("core:usuario_nuevo"), {"username": "colado", "first_name": "A", "last_name": "B", "email": "", "is_active": "on", "rol": "Consulta",
                                                             "area": "", "password": "Xy.Segura2026", "is_superuser": "on", "is_staff": "on"})
        self.assertEqual(r.status_code, 302)
        colado = User.objects.get(username="colado")
        self.assertFalse(colado.is_superuser or colado.is_staff)
        self.client.force_login(self.operador)
        self.client.post(reverse("correos:editar", args=[self.solicitud.pk]), {"trabajador": self.solicitud.trabajador_id, "tipo": self.solicitud.tipo, "solicitante": "x",
                                                                               "fecha_solicitud": timezone.localdate().isoformat(), "folio": "SOL-FALSO", "estado": "ATENDIDA"})
        self.solicitud.refresh_from_db()
        self.assertNotEqual(self.solicitud.folio, "SOL-FALSO")
        self.assertEqual(self.solicitud.estado, "PENDIENTE")

    def test_redirecciones_abiertas_variantes(self):
        for destino in ["//evil.test", "/\\evil.test", "https:/evil.test", "\\\\evil.test", "http://testserver@evil.test", "javascript:alert(1)", "%2F%2Fevil.test"]:
            c = self.client_class()
            r = c.post(reverse("core:login"), {"username": "consulta_a", "password": PASSWORD, "next": destino})
            with self.subTest(destino=destino):
                from urllib.parse import urljoin, urlsplit

                self.assertEqual(r.status_code, 302)
                final = urlsplit(urljoin("http://testserver/entrar/", r["Location"]))
                self.assertEqual(final.netloc, "testserver")  # el navegador se queda en el sistema
                self.assertIn(final.scheme, ("http", "https"))

    def test_cabecera_host_falsa(self):
        r = self.client.get(reverse("core:login"), HTTP_HOST="evil.test")
        self.assertEqual(r.status_code, 400)

    def test_ip_falsa_no_salta_el_bloqueo(self):
        """Cambiar X-Forwarded-For en cada intento no debe permitir probar contraseñas sin límite."""
        for i in range(8):
            self.client.post(reverse("core:login"), {"username": "operador_a", "password": f"mal{i}"}, HTTP_X_FORWARDED_FOR=f"10.0.0.{i}")
        r = self.client.post(reverse("core:login"), {"username": "operador_a", "password": PASSWORD}, HTTP_X_FORWARDED_FOR="10.9.9.9")
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertFalse(IntentoLogin.objects.filter(ip__startswith="10.").exists())  # la bitácora no registra IPs inventadas
        self.assertEqual(r.status_code, 200)

    def test_bloqueo_por_ip_contra_muchas_cuentas(self):
        """Un atacante que prueba una contraseña contra muchas cuentas queda bloqueado por IP."""
        for n in range(25):
            self.client.post(reverse("core:login"), {"username": f"usuario{n}", "password": "Password1"})
        r = self.client.post(reverse("core:login"), {"username": "consulta_a", "password": PASSWORD})
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(r.status_code, 200)


class SesionAvanzadaTest(BaseAtaque):
    def test_fijacion_de_sesion(self):
        """El identificador de sesión cambia al iniciar sesión (un atacante no puede plantar uno)."""
        self.client.get(reverse("core:login"))
        self.client.cookies["sessionid"] = "sesionplantadaporatacante123456"
        self.client.post(reverse("core:login"), {"username": "consulta_a", "password": PASSWORD})
        self.assertNotEqual(self.client.cookies["sessionid"].value, "sesionplantadaporatacante123456")

    def test_cambiar_contrasena_cierra_otras_sesiones(self):
        otra = self.client_class()
        otra.post(reverse("core:login"), {"username": "operador_a", "password": PASSWORD})
        self.assertEqual(otra.get(reverse("core:panel")).status_code, 200)
        self.client.post(reverse("core:login"), {"username": "operador_a", "password": PASSWORD})
        self.client.post(reverse("core:password_cambiar"), {"old_password": PASSWORD, "new_password1": "Nueva.Clave2027", "new_password2": "Nueva.Clave2027"})
        self.assertEqual(otra.get(reverse("core:panel")).status_code, 302)  # la sesión robada deja de servir

    def test_desactivar_usuario_lo_saca(self):
        c = self.client_class()
        c.post(reverse("core:login"), {"username": "consulta_a", "password": PASSWORD})
        self.consulta.is_active = False
        self.consulta.save()
        self.assertEqual(c.get(reverse("core:panel")).status_code, 302)
        self.consulta.is_active = True
        self.consulta.save()

    def test_contrasena_debil_rechazada(self):
        self.client.force_login(self.admin)
        for debil in ["12345678", "password", "admin_b", "corta", "qwertyuiop"]:
            r = self.client.post(reverse("core:usuario_nuevo"), {"username": "admin_b", "first_name": "A", "last_name": "B", "email": "", "is_active": "on",
                                                                 "rol": "Consulta", "area": "", "password": debil})
            with self.subTest(debil=debil):
                self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username="admin_b").exists())


class IntegridadTest(BaseAtaque):
    def test_bitacora_registra_acciones_sensibles(self):
        self.client.force_login(self.admin)
        antes = Bitacora.objects.count()
        self.client.get(reverse("personal:lista"), {"formato": "excel"})
        self.client.get(reverse("capacitacion:constancia_pdf", args=[Constancia.objects.first().pk]))
        self.client.post(reverse("capacitacion:cancelar_constancia", args=[Constancia.objects.first().pk]), {"motivo": "Prueba"})
        self.assertGreaterEqual(Bitacora.objects.count() - antes, 3)

    def test_no_se_borra_personal_con_historial(self):
        """Los datos con historial no se pueden eliminar (se protegen constancias y solicitudes)."""
        from django.db.models.deletion import ProtectedError

        t = Constancia.objects.first().inscripcion.trabajador
        with self.assertRaises(ProtectedError):
            t.delete()

    def test_textos_unicode_y_largos_en_pdf_y_excel(self):
        self.client.force_login(self.admin)
        Trabajador.objects.create(numero_empleado="U-1", nombre="Ñandú 😀 " + "x" * 80, primer_apellido="\u202eKCAH", genero="M", tipo_personal="DOCENTE", centro=self.centro)
        for formato in ["excel", "pdf"]:
            r = self.client.get(reverse("personal:lista"), {"q": "U-1", "formato": formato, "activo": ""})
            self.assertEqual(r.status_code, 200)

    def test_rango_aleatorio_de_cadenas(self):
        """Mil cadenas aleatorias en la búsqueda pública de verificación."""
        rnd = random.Random(3)
        alfabeto = string.printable + "ñáéíóú😀\u0000"
        for _ in range(300):
            folio = "".join(rnd.choice(alfabeto) for _ in range(rnd.randint(1, 60)))
            self.assertIn(self.client.get(reverse("verificar"), {"folio": folio}).status_code, (200, 400))
