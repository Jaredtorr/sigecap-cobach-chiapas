"""
Respaldo de la base de datos (punto 12.6 del proyecto).

Genera un archivo JSON con toda la información del sistema (sirve con MySQL,
PostgreSQL o SQLite). Si está disponible mysqldump (por ejemplo el de XAMPP),
también genera un respaldo .sql completo.
"""
import gzip
import os
import shutil
import subprocess
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.utils import timezone

RUTAS_MYSQLDUMP = [
    "/Applications/XAMPP/xamppfiles/bin/mysqldump",
    "C:/xampp/mysql/bin/mysqldump.exe",
    "/opt/lampp/bin/mysqldump",
]


def crear_respaldo() -> Path:
    carpeta: Path = settings.SIGECAP_RESPALDOS_DIR
    carpeta.mkdir(parents=True, exist_ok=True)
    marca = timezone.localtime().strftime("%Y%m%d_%H%M%S")

    # 1) Respaldo lógico con Django (restaurable con: python manage.py loaddata archivo.json.gz)
    buffer = StringIO()
    call_command(
        "dumpdata", natural_foreign=True, natural_primary=True, indent=1, stdout=buffer,
        exclude=["contenttypes", "auth.permission", "sessions", "admin.logentry", "core.intentologin"],
    )
    ruta_json = carpeta / f"sigecap_{marca}.json.gz"
    with gzip.open(ruta_json, "wt", encoding="utf-8") as f:
        f.write(buffer.getvalue())

    # 2) Respaldo SQL con mysqldump, si existe.
    db = settings.DATABASES["default"]
    if "mysql" in db["ENGINE"]:
        mysqldump = shutil.which("mysqldump") or next((r for r in RUTAS_MYSQLDUMP if Path(r).exists()), None)
        if mysqldump:
            ruta_sql = carpeta / f"sigecap_{marca}.sql.gz"
            cmd = [mysqldump, "-h", db["HOST"], "-P", str(db["PORT"]), "-u", db["USER"], "--single-transaction", "--routines", db["NAME"]]
            # La contraseña va por variable de entorno para que no aparezca en la lista de procesos.
            entorno = {**os.environ, "MYSQL_PWD": db["PASSWORD"]} if db["PASSWORD"] else None
            try:
                resultado = subprocess.run(cmd, capture_output=True, timeout=300, check=True, env=entorno)
                with gzip.open(ruta_sql, "wb") as f:
                    f.write(resultado.stdout)
            except (subprocess.SubprocessError, OSError):
                pass
    return ruta_json
