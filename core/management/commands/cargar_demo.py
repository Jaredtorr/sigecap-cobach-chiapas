"""
Carga datos de DEMOSTRACIÓN para probar el sistema.

Todos los registros son ficticios: las claves empiezan con «DEMO» y los
números de empleado con «D-». Se pueden quitar con:  python manage.py cargar_demo --borrar
"""
import random
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from capacitacion.models import Asistencia, Constancia, Curso, Inscripcion
from correos.forms import sugerir_correo
from correos.models import SolicitudCorreo
from personal.models import CentroEducativo, CoordinacionZona, Trabajador

ZONAS = [("DEMO-Z1", "Zona Demo Centro", "Tuxtla Gutiérrez"), ("DEMO-Z2", "Zona Demo Altos", "San Cristóbal de las Casas"),
         ("DEMO-Z3", "Zona Demo Costa", "Tapachula"), ("DEMO-Z4", "Zona Demo Norte", "Pichucalco")]
CENTROS = [("DEMO-P01", "Plantel Demo 01", "PLANTEL", 0, "Tuxtla Gutiérrez"), ("DEMO-P02", "Plantel Demo 02", "PLANTEL", 0, "Chiapa de Corzo"),
           ("DEMO-C01", "CEMSaD Demo 01", "CEMSAD", 0, "Berriozábal"), ("DEMO-P03", "Plantel Demo 03", "PLANTEL", 1, "San Cristóbal de las Casas"),
           ("DEMO-C02", "CEMSaD Demo 02", "CEMSAD", 1, "Chamula"), ("DEMO-P04", "Plantel Demo 04", "PLANTEL", 2, "Tapachula"),
           ("DEMO-C03", "CEMSaD Demo 03", "CEMSAD", 2, "Huixtla"), ("DEMO-P05", "Plantel Demo 05", "PLANTEL", 3, "Pichucalco"),
           ("DEMO-OC", "Oficinas Centrales (demo)", "OFICINAS", 0, "Tuxtla Gutiérrez")]
NOMBRES_H = ["Luis", "Carlos", "Jorge", "Miguel", "José", "Andrés", "Raúl", "Fernando", "Ricardo", "Héctor", "Pablo", "Iván"]
NOMBRES_M = ["María", "Ana", "Laura", "Sofía", "Patricia", "Gabriela", "Elena", "Rosa", "Diana", "Claudia", "Adriana", "Karla"]
APELLIDOS = ["Pérez", "Gómez", "López", "Hernández", "Martínez", "Ruiz", "Díaz", "Morales", "Cruz", "Vázquez", "Castillo", "Ramos", "Aguilar", "Méndez", "Santiago", "Jiménez"]
CURSOS = [
    ("Uso de Google Workspace para la docencia", "MIXTA", 20, "TODOS"),
    ("Planeación didáctica por competencias", "PRESENCIAL", 30, "DOCENTE"),
    ("Seguridad de la información y contraseñas", "EN_LINEA", 10, "TODOS"),
    ("Atención al público y trámites digitales", "PRESENCIAL", 15, "ADMINISTRATIVO"),
]


class Command(BaseCommand):
    help = "Carga datos ficticios de demostración (o los elimina con --borrar)."

    def add_arguments(self, parser):
        parser.add_argument("--borrar", action="store_true", help="Elimina los datos de demostración.")
        parser.add_argument("--personal", type=int, default=60, help="Cuántos trabajadores ficticios crear.")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["borrar"]:
            return self.borrar()
        if CoordinacionZona.objects.filter(clave__startswith="DEMO").exists():
            self.stdout.write(self.style.WARNING("Ya hay datos de demostración. Usa --borrar primero si quieres regenerarlos."))
            return
        rnd = random.Random(2026)
        usuario = get_user_model().objects.filter(is_superuser=True).first()

        zonas = [CoordinacionZona.objects.create(clave=c, nombre=n, sede=s) for c, n, s in ZONAS]
        centros = [CentroEducativo.objects.create(clave=c, nombre=n, tipo=t, coordinacion=zonas[z], municipio=m) for c, n, t, z, m in CENTROS]

        trabajadores = []
        for i in range(1, opts["personal"] + 1):
            genero = rnd.choice("HM")
            centro = rnd.choice(centros)
            tipo = "ADMINISTRATIVO" if centro.tipo == "OFICINAS" or rnd.random() < 0.3 else "DOCENTE"
            t = Trabajador.objects.create(
                numero_empleado=f"D-{i:04d}", nombre=rnd.choice(NOMBRES_H if genero == "H" else NOMBRES_M),
                primer_apellido=rnd.choice(APELLIDOS), segundo_apellido=rnd.choice(APELLIDOS), genero=genero, tipo_personal=tipo,
                puesto="Docente" if tipo == "DOCENTE" else rnd.choice(["Secretaria(o)", "Auxiliar administrativo", "Jefe(a) de oficina"]), centro=centro,
            )
            trabajadores.append(t)

        # Solicitudes de correo con distintos estados
        hoy = timezone.localdate()
        for t in trabajadores[: int(len(trabajadores) * 0.75)]:
            s = SolicitudCorreo(trabajador=t, tipo="ALTA", correo_propuesto=sugerir_correo(t), solicitante=f"Dirección del {t.centro.nombre}",
                                fecha_solicitud=hoy - timedelta(days=rnd.randint(1, 40)), registrada_por=usuario)
            s.save()
            s.historial.create(estado_nuevo="PENDIENTE", comentario="Solicitud registrada (demo)", usuario=usuario)
            destino = rnd.choices(["ATENDIDA", "EN_PROCESO", "PENDIENTE", "CANCELADA"], weights=[6, 2, 2, 1])[0]
            if destino == "ATENDIDA":
                s.cambiar_estado("ATENDIDA", usuario, "Cuenta creada (demo)", s.correo_propuesto)
            elif destino != "PENDIENTE":
                s.cambiar_estado(destino, usuario, "Movimiento de demostración")

        # Cursos con sesiones, inscripciones y asistencia
        for n, (nombre, modalidad, horas, dirigido) in enumerate(CURSOS):
            inicio = hoy - timedelta(days=30 - n * 12)
            curso = Curso.objects.create(
                nombre=f"{nombre} (demo)", objetivo="Curso de demostración para probar el sistema.", modalidad=modalidad,
                fecha_inicio=inicio, fecha_fin=inicio + timedelta(days=11), horario="Lunes a viernes de 16:00 a 18:00 h", duracion_horas=horas,
                sede="Sala de capacitación (demo)" if modalidad != "EN_LINEA" else "Videollamada", responsable="Depto. de Tecnologías Educativas y Procesos Digitales",
                instructor=f"{rnd.choice(NOMBRES_M)} {rnd.choice(APELLIDOS)} (demo)", cupo=30, dirigido_a=dirigido, creado_por=usuario,
            )
            curso.generar_sesiones([0, 1, 2, 3, 4])
            elegibles = [t for t in trabajadores if dirigido == "TODOS" or t.tipo_personal == dirigido]
            for t in rnd.sample(elegibles, min(len(elegibles), rnd.randint(12, 24))):
                insc = Inscripcion.objects.create(curso=curso, trabajador=t, inscrito_por=usuario)
                constancia_ok = curso.fecha_fin < hoy
                for s in curso.sesiones.filter(fecha__lte=hoy):
                    Asistencia.objects.create(sesion=s, inscripcion=insc, presente=rnd.random() < 0.88, registrado_por=usuario)
                if constancia_ok and insc.acredita:
                    Constancia.emitir(insc, usuario)
            curso.estado = "CONCLUIDO" if curso.fecha_fin < hoy else ("EN_CURSO" if curso.fecha_inicio <= hoy else "PROGRAMADO")
            curso.save(update_fields=["estado"])

        self.stdout.write(self.style.SUCCESS(
            f"Datos de demostración cargados: {len(zonas)} zonas, {len(centros)} centros, {len(trabajadores)} trabajadores, "
            f"{SolicitudCorreo.objects.filter(trabajador__in=trabajadores).count()} solicitudes, {len(CURSOS)} cursos, "
            f"{Constancia.objects.filter(inscripcion__trabajador__in=trabajadores).count()} constancias."))

    def borrar(self):
        trabajadores = Trabajador.objects.filter(numero_empleado__startswith="D-")
        Constancia.objects.filter(inscripcion__trabajador__in=trabajadores).delete()
        Curso.objects.filter(nombre__endswith="(demo)").delete()
        Inscripcion.objects.filter(trabajador__in=trabajadores).delete()
        SolicitudCorreo.objects.filter(trabajador__in=trabajadores).delete()
        trabajadores.delete()
        CentroEducativo.objects.filter(clave__startswith="DEMO").delete()
        CoordinacionZona.objects.filter(clave__startswith="DEMO").delete()
        self.stdout.write(self.style.SUCCESS("Datos de demostración eliminados."))
