"""
Pruebas unitarias de reglas de negocio (modelos y utilidades).
"""
import threading
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, connections
from django.test import TestCase, TransactionTestCase, skipUnlessDBFeature
from django.utils import timezone

from capacitacion.models import Asistencia, Constancia, Curso, Inscripcion
from core.roles import ADMINISTRADOR, CONSULTA, OPERADOR, asignar_rol, puede, rol_de
from correos.forms import sugerir_correo
from correos.models import SolicitudCorreo
from personal.models import CentroEducativo, CoordinacionZona, Trabajador

User = get_user_model()


def catalogo():
    zona = CoordinacionZona.objects.create(clave="Z1", nombre="Zona 1")
    return CentroEducativo.objects.create(clave="P1", nombre="Plantel 1", coordinacion=zona)


def trabajador(centro, n=1, **extra):
    datos = {"numero_empleado": f"E-{n}", "nombre": "José Ángel", "primer_apellido": "Núñez", "genero": "H", "tipo_personal": "DOCENTE", "centro": centro}
    datos.update(extra)
    return Trabajador.objects.create(**datos)


def curso(**extra):
    hoy = timezone.localdate()
    datos = {"nombre": "Curso", "objetivo": "x", "fecha_inicio": hoy, "fecha_fin": hoy + timedelta(days=4), "horario": "9-11",
             "duracion_horas": 10, "responsable": "R", "instructor": "I"}
    datos.update(extra)
    return Curso.objects.create(**datos)


class PersonalTest(TestCase):
    def setUp(self):
        self.centro = catalogo()

    def test_normaliza_y_nombre_completo(self):
        t = trabajador(self.centro, primer_apellido="  pérez ", segundo_apellido="", correo_institucional="")
        self.assertIsNone(t.correo_institucional)  # vacío se guarda como NULL para no chocar con el índice único
        self.assertIn("José Ángel", t.nombre_completo)
        self.assertFalse(t.tiene_correo)

    def test_duplicado_por_nombre_en_mismo_centro(self):
        trabajador(self.centro)
        repetido = Trabajador(numero_empleado="E-2", nombre="josé ángel", primer_apellido="NÚÑEZ", genero="H", tipo_personal="DOCENTE", centro=self.centro)
        with self.assertRaises(ValidationError):
            repetido.full_clean()

    def test_numero_empleado_invalido(self):
        t = Trabajador(numero_empleado="12 34; DROP", nombre="A", primer_apellido="B", genero="M", tipo_personal="DOCENTE", centro=self.centro)
        with self.assertRaises(ValidationError):
            t.full_clean()


class CorreosTest(TestCase):
    def setUp(self):
        self.centro = catalogo()
        self.t = trabajador(self.centro)
        self.u = User.objects.create_user("op", password="x")

    def test_sugerencia_sin_acentos_y_unica(self):
        self.assertEqual(sugerir_correo(self.t), "jose.nunez@cobach.edu.mx")
        trabajador(self.centro, n=2, nombre="José", primer_apellido="Nuñez", segundo_apellido="B", correo_institucional="jose.nunez@cobach.edu.mx")
        self.assertEqual(sugerir_correo(self.t), "jose.nunez2@cobach.edu.mx")

    def test_folios_consecutivos(self):
        a = SolicitudCorreo.objects.create(trabajador=self.t, solicitante="x")
        b = SolicitudCorreo.objects.create(trabajador=self.t, tipo="RESTABLECER", solicitante="x")
        anio = date.today().year
        self.assertEqual(a.folio, f"SOL-{anio}-00001")
        self.assertEqual(b.folio, f"SOL-{anio}-00002")

    def test_transiciones_invalidas(self):
        s = SolicitudCorreo.objects.create(trabajador=self.t, solicitante="x", correo_propuesto="a@cobach.edu.mx")
        s.cambiar_estado("ATENDIDA", self.u)
        with self.assertRaises(ValidationError):
            s.cambiar_estado("PENDIENTE", self.u)  # una atendida ya no se mueve

    def test_correo_asignado_no_se_repite(self):
        trabajador(self.centro, n=2, nombre="Otro", primer_apellido="X", correo_institucional="ocupado@cobach.edu.mx")
        s = SolicitudCorreo.objects.create(trabajador=self.t, solicitante="x")
        with self.assertRaises(ValidationError):
            s.cambiar_estado("ATENDIDA", self.u, correo_asignado="ocupado@cobach.edu.mx")

    def test_baja_quita_correo(self):
        self.t.correo_institucional = "jose@cobach.edu.mx"
        self.t.save()
        s = SolicitudCorreo.objects.create(trabajador=self.t, tipo="BAJA", solicitante="x")
        s.cambiar_estado("ATENDIDA", self.u)
        self.t.refresh_from_db()
        self.assertIsNone(self.t.correo_institucional)

    def test_no_alta_si_ya_tiene_correo(self):
        self.t.correo_institucional = "jose@cobach.edu.mx"
        self.t.save()
        with self.assertRaises(ValidationError):
            SolicitudCorreo(trabajador=self.t, tipo="ALTA", solicitante="x").full_clean()


class CapacitacionTest(TestCase):
    def setUp(self):
        self.centro = catalogo()
        self.u = User.objects.create_user("op", password="x")

    def test_fechas_invertidas(self):
        hoy = timezone.localdate()
        c = Curso(nombre="X", objetivo="x", fecha_inicio=hoy, fecha_fin=hoy - timedelta(days=1), horario="x", duracion_horas=1, responsable="r", instructor="i")
        with self.assertRaises(ValidationError):
            c.full_clean()

    def test_sesiones_solo_dias_elegidos(self):
        c = curso(fecha_inicio=date(2026, 12, 7), fecha_fin=date(2026, 12, 20))  # lunes 7 a domingo 20
        self.assertEqual(c.generar_sesiones([0, 2]), 4)  # lunes y miércoles de dos semanas
        self.assertEqual(c.generar_sesiones([0, 2]), 0)  # no duplica

    def test_acreditacion_por_porcentaje(self):
        c = curso(asistencia_minima=80)
        c.generar_sesiones([0, 1, 2, 3, 4, 5, 6])
        i = Inscripcion.objects.create(curso=c, trabajador=trabajador(self.centro))
        sesiones = list(c.sesiones.all())
        for s in sesiones[:3]:
            Asistencia.objects.create(sesion=s, inscripcion=i, presente=True)
        self.assertFalse(i.acredita)  # 3/5 = 60 %
        Asistencia.objects.create(sesion=sesiones[3], inscripcion=i, presente=True)
        self.assertTrue(Inscripcion.objects.get(pk=i.pk).acredita)  # 4/5 = 80 %

    def test_baja_no_acredita_ni_sin_sesiones(self):
        c = curso()
        i = Inscripcion.objects.create(curso=c, trabajador=trabajador(self.centro))
        self.assertFalse(i.acredita)  # sin sesiones
        c.generar_sesiones([0, 1, 2, 3, 4, 5, 6])
        for s in c.sesiones.all():
            Asistencia.objects.create(sesion=s, inscripcion=i, presente=True)
        i.estado = Inscripcion.Estado.BAJA
        i.save()
        self.assertFalse(i.acredita)

    def test_constancia_conserva_datos_aunque_cambie_el_curso(self):
        c = curso(nombre="Original")
        c.generar_sesiones([0, 1, 2, 3, 4, 5, 6])
        i = Inscripcion.objects.create(curso=c, trabajador=trabajador(self.centro))
        for s in c.sesiones.all():
            Asistencia.objects.create(sesion=s, inscripcion=i, presente=True)
        k = Constancia.emitir(i, self.u)
        c.nombre = "Cambiado"
        c.save()
        k.refresh_from_db()
        self.assertEqual(k.nombre_curso, "Original")
        self.assertEqual(Constancia.emitir(i, self.u), k)  # no se emite dos veces

    def test_cupo(self):
        c = curso(cupo=1)
        Inscripcion.objects.create(curso=c, trabajador=trabajador(self.centro))
        self.assertEqual(c.lugares_disponibles, 0)


class RolesTest(TestCase):
    def test_matriz_de_permisos(self):
        esperado = {ADMINISTRADOR: (True, True, True, True), OPERADOR: (True, True, True, False), CONSULTA: (True, True, False, False)}
        for rol, permisos in esperado.items():
            u = User.objects.create_user(rol.lower(), password="x")
            asignar_rol(u, rol)
            self.assertEqual(rol_de(u), rol)
            self.assertEqual(tuple(puede(u, a) for a in ("ver", "exportar", "editar", "administrar")), permisos)

    def test_sin_rol_no_puede_nada(self):
        u = User.objects.create_user("nadie", password="x")
        self.assertFalse(any(puede(u, a) for a in ("ver", "exportar", "editar", "administrar")))


class TransaccionesRealesTest(TransactionTestCase):
    """Sin la transacción envolvente de TestCase: así se comporta el sistema en uso real."""

    def setUp(self):
        self.centro = catalogo()
        self.u = User.objects.create_user("op", password="x")
        self.c = curso()
        self.c.generar_sesiones([0, 1, 2, 3, 4, 5, 6])

    def _inscripcion_acreditada(self, n):
        i = Inscripcion.objects.create(curso=self.c, trabajador=trabajador(self.centro, n=n, nombre=f"N{n}"))
        for s in self.c.sesiones.all():
            Asistencia.objects.create(sesion=s, inscripcion=i, presente=True)
        return i

    def test_emitir_fuera_de_transaccion(self):
        self.assertTrue(connection.get_autocommit())
        k = Constancia.emitir(self._inscripcion_acreditada(1), self.u)
        self.assertTrue(k.folio.endswith("-00001"))

    @skipUnlessDBFeature("has_select_for_update")
    def test_emisiones_simultaneas_no_repiten_folio(self):
        if connection.vendor == "sqlite":
            self.skipTest("SQLite no admite escrituras concurrentes")
        inscripciones = [self._inscripcion_acreditada(n) for n in range(1, 21)]
        errores = []

        def emitir(insc):
            try:
                Constancia.emitir(insc, None)
            except Exception as e:  # noqa: BLE001
                errores.append(repr(e))
            finally:
                connections.close_all()

        hilos = [threading.Thread(target=emitir, args=(i,)) for i in inscripciones]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        self.assertEqual(errores, [])
        folios = list(Constancia.objects.values_list("folio", flat=True))
        self.assertEqual(len(folios), 20)
        self.assertEqual(len(set(folios)), 20)

    def test_solicitudes_simultaneas_no_repiten_folio(self):
        if connection.vendor == "sqlite":
            self.skipTest("SQLite no admite escrituras concurrentes")
        personas = [trabajador(self.centro, n=100 + n, nombre=f"S{n}") for n in range(15)]
        errores = []

        def crear(t):
            try:
                SolicitudCorreo.objects.create(trabajador=t, solicitante="x")
            except Exception as e:  # noqa: BLE001
                errores.append(repr(e))
            finally:
                connections.close_all()

        hilos = [threading.Thread(target=crear, args=(t,)) for t in personas]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        self.assertEqual(errores, [])
        self.assertEqual(SolicitudCorreo.objects.values("folio").distinct().count(), 15)

    def test_misma_constancia_desde_varios_usuarios(self):
        if connection.vendor == "sqlite":
            self.skipTest("SQLite no admite escrituras concurrentes")
        insc = self._inscripcion_acreditada(1)
        errores = []

        def emitir():
            try:
                Constancia.emitir(Inscripcion.objects.get(pk=insc.pk), None)
            except Exception as e:  # noqa: BLE001
                errores.append(repr(e))
            finally:
                connections.close_all()

        hilos = [threading.Thread(target=emitir) for _ in range(10)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        self.assertEqual(errores, [])
        self.assertEqual(Constancia.objects.filter(inscripcion=insc).count(), 1)
