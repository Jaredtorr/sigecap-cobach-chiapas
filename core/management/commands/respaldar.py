"""Genera un respaldo de la base de datos. Pensado para programarse (cron / Programador de tareas)."""
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from core.respaldo import crear_respaldo


class Command(BaseCommand):
    help = "Genera un respaldo comprimido de la base de datos en la carpeta de respaldos."

    def add_arguments(self, parser):
        parser.add_argument("--conservar", type=int, default=30, help="Cuántos respaldos JSON conservar (los más antiguos se eliminan). 0 = todos.")

    def handle(self, *args, **opts):
        ruta = crear_respaldo()
        self.stdout.write(self.style.SUCCESS(f"Respaldo generado: {ruta}"))
        conservar = opts["conservar"]
        if conservar:
            carpeta = settings.SIGECAP_RESPALDOS_DIR
            for patron in ("sigecap_*.json.gz", "sigecap_*.sql.gz"):
                archivos = sorted(carpeta.glob(patron), key=lambda p: p.stat().st_mtime, reverse=True)
                for viejo in archivos[conservar:]:
                    viejo.unlink()
                    self.stdout.write(f"  Eliminado por antigüedad: {viejo.name}")
        self.stdout.write(f"Terminado {timezone.localtime():%d/%m/%Y %H:%M}")
