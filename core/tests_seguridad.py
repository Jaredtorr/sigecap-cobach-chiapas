"""
Pruebas de seguridad: XSS, inyección SQL, inyección de fórmulas en Excel, CSRF,
control de acceso por rol, redirecciones abiertas, archivos maliciosos,
cabeceras, sesión y privacidad de la verificación pública.
"""
from datetime import timedelta
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from capacitacion.models import Constancia, Curso
from core.roles import ADMINISTRADOR, CONSULTA, OPERADOR, asignar_rol
from correos.models import SolicitudCorreo
from personal.models import CentroEducativo, Trabajador

User = get_user_model()
PASSWORD = "Clave.Segura2026"
XSS = '<script>alert("xss")</script>'
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def usuario(nombre, rol):
    u = User.objects.create_user(nombre, password=PASSWORD)
    asignar_rol(u, rol)
    u.perfil.debe_cambiar_password = False
    u.perfil.save()
    return u


class BaseSeguridad(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_demo", personal=20, verbosity=0)
        cls.admin = usuario("admin_s", ADMINISTRADOR)
        cls.operador = usuario("operador_s", OPERADOR)
        cls.consulta = usuario("consulta_s", CONSULTA)
        cls.centro = CentroEducativo.objects.first()
        cls.malicioso = Trabajador.objects.create(
            numero_empleado="X-1", nombre=XSS, primer_apellido="=HYPERLINK(\"http://evil.test\",\"clic\")", segundo_apellido="+1+1",
            genero="H", tipo_personal="DOCENTE", centro=cls.centro, puesto="@SUM(1)",
        )
        cls.constancia = Constancia.objects.first()


class InyeccionTest(BaseSeguridad):
    def test_xss_se_escapa_en_pantallas(self):
        self.client.force_login(self.admin)
        for url in [reverse("personal:lista") + "?q=X-1", reverse("personal:detalle", args=[self.malicioso.pk])]:
            r = self.client.get(url)
            self.assertNotContains(r, XSS)
            self.assertContains(r, "&lt;script&gt;")

    def test_xss_en_busqueda_reflejada(self):
        self.client.force_login(self.admin)
        r = self.client.get(reverse("core:bitacora") + "?q=" + XSS)
        self.assertNotContains(r, XSS)

    def test_inyeccion_sql_en_busquedas(self):
        self.client.force_login(self.admin)
        total = Trabajador.objects.filter(activo=True).count()
        for carga in ["' OR '1'='1", "1; DROP TABLE personal_trabajador; --", "\" OR 1=1 --", "%' UNION SELECT username FROM auth_user --"]:
            for url in [reverse("personal:lista"), reverse("correos:lista"), reverse("capacitacion:lista"), reverse("capacitacion:constancias"), reverse("core:bitacora")]:
                with self.subTest(url=url, carga=carga):
                    r = self.client.get(url, {"q": carga})
                    self.assertEqual(r.status_code, 200)
        self.assertEqual(Trabajador.objects.filter(activo=True).count(), total)  # la tabla sigue intacta
        r = self.client.get(reverse("verificar"), {"folio": "' OR '1'='1"})
        self.assertContains(r, "No se encontró")

    def test_parametros_invalidos_no_causan_error(self):
        self.client.force_login(self.admin)
        for url, params in [(reverse("personal:lista"), {"coordinacion": "abc", "centro": "-1"}), (reverse("reportes:panel"), {"anio": "dos mil"}),
                            (reverse("correos:lista"), {"desde": "no-es-fecha"}), (reverse("personal:lista"), {"page": "9999"}),
                            (reverse("capacitacion:lista"), {"anio": "1e99"})]:
            with self.subTest(url=url, params=params):
                self.assertIn(self.client.get(url, params).status_code, (200, 404))

    def test_inyeccion_de_formulas_en_excel(self):
        """Un nombre que empieza con =, +, - o @ no debe ejecutarse como fórmula al abrir el Excel."""
        self.client.force_login(self.consulta)
        r = self.client.get(reverse("personal:lista"), {"activo": "", "formato": "excel"})
        ws = load_workbook(BytesIO(r.content)).active
        valores = [c.value for fila in ws.iter_rows(min_row=6) for c in fila]
        self.assertTrue(any(str(v).startswith("=HYPERLINK") or "=HYPERLINK" in str(v) for v in valores), "la fila maliciosa debe estar en el Excel")
        for fila in ws.iter_rows(min_row=6):
            for celda in fila:
                with self.subTest(celda=celda.coordinate, valor=celda.value):
                    self.assertNotEqual(celda.data_type, "f")


class AccesoTest(BaseSeguridad):
    def test_csrf_obligatorio(self):
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.admin)
        r = c.post(reverse("personal:nuevo"), {"numero_empleado": "CSRF-1"})
        self.assertEqual(r.status_code, 403)
        r = c.post(reverse("core:login"), {"username": "admin_s", "password": PASSWORD})
        self.assertEqual(r.status_code, 403)

    def test_consulta_no_modifica_por_post_directo(self):
        self.client.force_login(self.consulta)
        curso = Curso.objects.first()
        s = SolicitudCorreo.objects.filter(estado="PENDIENTE").first()
        acciones = [
            (reverse("personal:editar", args=[self.malicioso.pk]), {"nombre": "Hackeado"}),
            (reverse("capacitacion:emitir_constancias", args=[curso.pk]), {}),
            (reverse("capacitacion:inscribir", args=[curso.pk]), {"trabajadores": [self.malicioso.pk]}),
            (reverse("capacitacion:sesiones", args=[curso.pk]), {"accion": "eliminar", "sesion": curso.sesiones.first().pk}),
            (reverse("core:usuario_nuevo"), {"username": "intruso", "rol": "Administrador", "password": "Xx.123456789"}),
            (reverse("core:respaldos"), {}),
            (reverse("capacitacion:cancelar_constancia", args=[self.constancia.pk]), {"motivo": "x"}),
        ]
        for url, datos in acciones:
            with self.subTest(url=url):
                self.assertEqual(self.client.post(url, datos).status_code, 403)
        # Asistencia y cambio de estado responden con redirección + mensaje, pero no cambian nada
        self.client.post(reverse("capacitacion:asistencia", args=[curso.pk]), {"asistio": []})
        self.client.post(reverse("correos:detalle", args=[s.pk]), {"estado": "CANCELADA"})
        s.refresh_from_db()
        self.malicioso.refresh_from_db()
        self.assertEqual(s.estado, "PENDIENTE")
        self.assertNotEqual(self.malicioso.nombre, "Hackeado")
        self.assertFalse(User.objects.filter(username="intruso").exists())
        self.assertTrue(Constancia.objects.get(pk=self.constancia.pk).vigente)

    def test_operador_no_escala_a_administrador(self):
        self.client.force_login(self.operador)
        r = self.client.post(reverse("core:usuario_editar", args=[self.operador.pk]),
                             {"username": "operador_s", "rol": "Administrador", "is_active": "on"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.client.get("/admin-tecnico/").status_code, 302)  # el admin técnico pide superusuario

    def test_usuario_inactivo_no_entra(self):
        u = usuario("inactivo", CONSULTA)
        u.is_active = False
        u.save()
        r = self.client.post(reverse("core:login"), {"username": "inactivo", "password": PASSWORD})
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(r.status_code, 200)

    def test_redireccion_abierta_en_login(self):
        r = self.client.post(reverse("core:login") + "?next=https://evil.test/", {"username": "consulta_s", "password": PASSWORD, "next": "https://evil.test/"})
        self.assertEqual(r.status_code, 302)
        self.assertFalse(r["Location"].startswith("http"))

    def test_mismo_mensaje_para_usuario_inexistente(self):
        """No revela si un usuario existe (evita enumeración de cuentas)."""
        r1 = self.client.post(reverse("core:login"), {"username": "consulta_s", "password": "mal"})
        r2 = self.client.post(reverse("core:login"), {"username": "no_existe_xyz", "password": "mal"})
        e1 = [e for e in r1.context["form"].non_field_errors() if "intento" not in e]
        e2 = [e for e in r2.context["form"].non_field_errors() if "intento" not in e]
        self.assertEqual(e1, e2)

    def test_cambio_de_contrasena_no_se_puede_saltar(self):
        u = usuario("nuevo", OPERADOR)
        u.perfil.debe_cambiar_password = True
        u.perfil.save()
        self.client.force_login(u)
        for url in [reverse("personal:lista"), reverse("reportes:exportar", args=["general"]) + "?formato=excel", reverse("capacitacion:constancia_pdf", args=[self.constancia.pk])]:
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), reverse("core:password_cambiar"), fetch_redirect_response=False)


class ArchivosTest(BaseSeguridad):
    def subir(self, nombre, contenido, tipo=XLSX):
        self.client.force_login(self.operador)
        return self.client.post(reverse("personal:importar"), {"archivo": SimpleUploadedFile(nombre, contenido, content_type=tipo)})

    def test_rechaza_extension_no_permitida(self):
        r = self.subir("virus.exe", b"MZ\x90\x00", "application/octet-stream")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.context["form"].errors)

    def test_xlsx_corrupto_no_rompe(self):
        r = self.subir("padron.xlsx", b"esto no es un excel")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.context["form"].errors or r.context.get("resultado"))

    def test_rechaza_archivo_grande(self):
        r = self.subir("padron.xlsx", b"0" * (6 * 1024 * 1024))
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.context["form"].errors)

    def test_path_traversal_en_respaldos(self):
        self.client.force_login(self.admin)
        for nombre in ["../config/settings.py", "..%2F..%2Fmanage.py", "/etc/passwd", "....//manage.py"]:
            with self.subTest(nombre=nombre):
                self.assertIn(self.client.get(f"/respaldos/{nombre}/").status_code, (404, 301))


class CabecerasYSesionTest(BaseSeguridad):
    def test_cabeceras_de_seguridad(self):
        self.client.force_login(self.consulta)
        r = self.client.get(reverse("core:panel"))
        self.assertEqual(r["X-Frame-Options"], "DENY")
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        self.assertIn("Referrer-Policy", r)

    def test_cookie_de_sesion_httponly(self):
        r = self.client.post(reverse("core:login"), {"username": "consulta_s", "password": PASSWORD})
        cookie = r.cookies["sessionid"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")

    def test_sesion_expira_por_inactividad(self):
        self.client.force_login(self.consulta)
        sesion = self.client.session
        sesion["ultima_actividad"] = (timezone.now() - timedelta(hours=2)).timestamp()
        sesion.save()
        r = self.client.get(reverse("core:panel"))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("core:login"), r["Location"])

    def test_logout_solo_por_post(self):
        self.client.force_login(self.consulta)
        self.assertEqual(self.client.get(reverse("core:logout")).status_code, 405)

    @override_settings(DEBUG=False)
    def test_errores_no_muestran_detalles(self):
        r = self.client.get("/no-existe-esta-ruta/")
        self.assertEqual(r.status_code, 404)
        self.assertNotContains(r, "Traceback", status_code=404)
        self.assertNotContains(r, "settings", status_code=404)

    def test_contrasena_no_queda_en_bitacora(self):
        from core.models import Bitacora

        self.client.post(reverse("core:login"), {"username": "consulta_s", "password": PASSWORD})
        self.assertFalse(Bitacora.objects.filter(descripcion__contains=PASSWORD).exists())


class VerificacionPublicaTest(BaseSeguridad):
    def test_por_folio_no_expone_nombre_completo(self):
        """Los folios son consecutivos: buscar por folio no debe permitir sacar la lista de nombres del personal."""
        r = self.client.get(reverse("verificar"), {"folio": self.constancia.folio})
        self.assertContains(r, "Constancia válida")
        self.assertNotContains(r, self.constancia.nombre_participante)

    def test_por_qr_muestra_datos_completos(self):
        r = self.client.get(reverse("verificar_codigo", args=[self.constancia.codigo_verificacion]))
        self.assertContains(r, self.constancia.nombre_participante)

    def test_no_permite_indexar(self):
        r = self.client.get(reverse("verificar"))
        self.assertContains(r, 'name="robots" content="noindex"')


class BuscadorTrabajadorTest(BaseSeguridad):
    def test_formulario_no_carga_a_todo_el_personal(self):
        self.client.force_login(self.operador)
        r = self.client.get(reverse("correos:nueva"))
        self.assertNotContains(r, "<option value=\"%d\"" % self.malicioso.pk)
        self.assertLess(len(r.content), 60_000)

    def test_busqueda_y_permisos(self):
        self.client.force_login(self.operador)
        r = self.client.get(reverse("correos:buscar_trabajador"), {"q": "X-1"})
        self.assertEqual([x["id"] for x in r.json()["resultados"]], [self.malicioso.pk])
        self.assertEqual(r.json()["resultados"][0]["texto"].count("<script>"), 1)  # JSON: el navegador lo inserta como texto
        self.assertEqual(self.client.get(reverse("correos:buscar_trabajador"), {"q": "a"}).json()["resultados"], [])
        self.assertLessEqual(len(self.client.get(reverse("correos:buscar_trabajador"), {"q": "ra"}).json()["resultados"]), 15)
        self.client.force_login(self.consulta)
        self.assertEqual(self.client.get(reverse("correos:buscar_trabajador"), {"q": "X-1"}).status_code, 403)

    def test_trabajador_inexistente_o_inactivo(self):
        self.client.force_login(self.operador)
        inactivo = Trabajador.objects.exclude(pk=self.malicioso.pk).first()
        inactivo.activo = False
        inactivo.save()
        for valor in ["999999", "abc", str(inactivo.pk)]:
            r = self.client.post(reverse("correos:nueva"), {"trabajador": valor, "tipo": "RESTABLECER", "solicitante": "x", "fecha_solicitud": timezone.localdate().isoformat()})
            self.assertEqual(r.status_code, 200)
            self.assertIn("trabajador", r.context["form"].errors)
