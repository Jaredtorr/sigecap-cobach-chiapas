# Manual de administración · SIGECAP-COBACH

Dirigido al personal técnico que instala, configura y mantiene el sistema.

## 1. Arquitectura

- **Aplicación:** Python + Django 5, patrón MVT (modelo-vista-plantilla). Apps: `core`, `personal`, `correos`, `capacitacion`, `reportes`.
- **Interfaz:** plantillas HTML5 con Bootstrap 5 local (`static/vendor`) y JavaScript mínimo.
- **Base de datos:** MySQL 8 / MariaDB 10.4+ (recomendado), PostgreSQL o SQLite (solo pruebas). Se elige con `SIGECAP_DB_ENGINE`.
- **Documentos:** ReportLab para constancias y reportes PDF; Pandas + OpenPyXL para Excel.
- **Conector MySQL:** PyMySQL (no requiere compilar). El backend `core.db.mysql` permite usar MariaDB 10.4 (la de XAMPP).

## 2. Instalación en el servidor Linux (producción)

Ejemplo con Ubuntu Server, MySQL, Gunicorn y Nginx.

```bash
sudo apt update && sudo apt install -y python3 python3-venv mysql-server nginx
sudo mysql -e "CREATE DATABASE sigecap CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
               CREATE USER 'sigecap'@'localhost' IDENTIFIED BY 'CAMBIAR_CONTRASEÑA';
               GRANT ALL ON sigecap.* TO 'sigecap'@'localhost';"

sudo mkdir -p /opt/sigecap && sudo chown $USER /opt/sigecap
# copiar el proyecto a /opt/sigecap (git clone o scp)
cd /opt/sigecap
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt gunicorn
```

Crea `/etc/sigecap.env` (permisos `600`, propietario el usuario del servicio) con:

```
SIGECAP_DEBUG=0
SIGECAP_SECRET_KEY=<cadena aleatoria larga: python -c "import secrets;print(secrets.token_urlsafe(50))">
SIGECAP_ALLOWED_HOSTS=sigecap.cobach.edu.mx
SIGECAP_CSRF_ORIGINS=https://sigecap.cobach.edu.mx
SIGECAP_URL_PUBLICA=https://sigecap.cobach.edu.mx
SIGECAP_DB_USER=sigecap
SIGECAP_DB_PASSWORD=CAMBIAR_CONTRASEÑA
SIGECAP_RESPALDOS_DIR=/var/backups/sigecap
```

Con `SIGECAP_DEBUG=0` el sistema se niega a arrancar si no hay `SIGECAP_SECRET_KEY` propia, y activa cookies seguras y HSTS (requiere HTTPS).

```bash
set -a; source /etc/sigecap.env; set +a
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py inicializar --usuario admin
```

Servicio `/etc/systemd/system/sigecap.service`:

```ini
[Unit]
Description=SIGECAP-COBACH
After=network.target mysql.service

[Service]
User=www-data
WorkingDirectory=/opt/sigecap
EnvironmentFile=/etc/sigecap.env
ExecStart=/opt/sigecap/.venv/bin/gunicorn config.wsgi:application --bind 127.0.0.1:8001 --workers 3
Restart=always

[Install]
WantedBy=multi-user.target
```

Nginx (`/etc/nginx/sites-available/sigecap`), con certificado HTTPS (por ejemplo con certbot):

```nginx
server {
    server_name sigecap.cobach.edu.mx;
    client_max_body_size 6M;
    location /static/ { alias /opt/sigecap/staticfiles/; }
    location / {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
sudo systemctl daemon-reload && sudo systemctl enable --now sigecap
sudo ln -s /etc/nginx/sites-available/sigecap /etc/nginx/sites-enabled/ && sudo systemctl reload nginx
```

Con `SIGECAP_DEBUG=0` el sistema redirige todo a HTTPS y reconoce el encabezado `X-Forwarded-Proto` que envía Nginx (por eso la configuración de Nginx de arriba lo incluye). Si temporalmente el servidor no tiene certificado, define `SIGECAP_HTTPS=0`.

## 3. Usuarios y roles

Menú **Usuarios del sistema** (solo Administrador).

| Rol | Permisos |
|---|---|
| Administrador | Todo: usuarios, catálogos, bitácora, respaldos, cancelación de constancias |
| Operador | Registrar y editar personal, solicitudes, cursos, inscripciones, asistencia; emitir constancias; exportar |
| Consulta | Ver y exportar |

- Los roles son grupos de Django (`inicializar` los crea).
- Al crear un usuario o asignarle contraseña nueva, el sistema le obliga a cambiarla en su siguiente acceso.
- Protecciones: nadie puede cambiar su propio rol ni desactivarse; siempre debe quedar al menos un Administrador activo.
- Para dar de baja a alguien, **desactívalo** (no se borra, así se conserva su rastro en la bitácora).

La administración técnica de Django está en `/admin-tecnico/` (solo superusuarios). Úsala solo para correcciones puntuales: la bitácora es de solo lectura y las constancias no se pueden editar.

## 4. Seguridad

- Contraseñas con hash PBKDF2 de Django y validadores (mínimo 8 caracteres, no comunes, no numéricas, distintas del usuario).
- Bloqueo de inicio de sesión: 5 intentos fallidos por usuario o 20 por IP en 15 minutos (`SIGECAP_LOGIN_MAX_INTENTOS`, `SIGECAP_LOGIN_BLOQUEO_MINUTOS` en settings).
- Sesión: cookie HttpOnly y SameSite=Lax; expira al cerrar el navegador, a las 12 h, o tras 60 min sin uso (`SIGECAP_INACTIVIDAD_MINUTOS`).
- CSRF en todos los formularios; `X-Frame-Options: DENY`; `nosniff`; en producción cookies `Secure` y HSTS.
- **Bitácora** (menú *Bitácora*): inicios de sesión, altas, cambios de estado, emisiones, cancelaciones, exportaciones, descargas y respaldos, con usuario, fecha e IP.
- Datos personales: el sistema solo guarda los datos necesarios para el trámite. Restringe el acceso al servidor y a los respaldos.

## 5. Respaldos

- **Manual:** menú *Respaldos* → *Generar respaldo ahora*, o `python manage.py respaldar`.
- Se generan en `SIGECAP_RESPALDOS_DIR`:
  - `sigecap_AAAAMMDD_HHMMSS.json.gz`: respaldo lógico de Django (funciona con cualquier motor).
  - `sigecap_AAAAMMDD_HHMMSS.sql.gz`: volcado de `mysqldump`, si está instalado (también el de XAMPP).
- `respaldar --conservar 30` (valor por defecto) elimina los más antiguos y deja 30 de cada tipo.

**Automático (Linux, cron diario a las 23:30):**

```cron
30 23 * * * set -a; . /etc/sigecap.env; set +a; cd /opt/sigecap && .venv/bin/python manage.py respaldar >> /var/log/sigecap-respaldo.log 2>&1
```

Copia periódicamente la carpeta de respaldos a otro equipo o almacenamiento.

**Restaurar:**

```bash
# Desde SQL (base vacía)
gunzip -c sigecap_20261218_233000.sql.gz | mysql -u sigecap -p sigecap

# Desde JSON (base recién migrada)
python manage.py migrate
python manage.py loaddata sigecap_20261218_233000.json.gz
```

## 6. Catálogos

Menú **Centros y zonas**: coordinaciones de zona y centros educativos (plantel, CEMSaD, coordinación u oficinas). Un registro con personal o centros asociados no se puede eliminar: desactívalo. Carga inicial: captúralos a mano o con la importación del padrón después de crearlos.

## 7. Mantenimiento

| Tarea | Comando |
|---|---|
| Actualizar el código | copiar los archivos nuevos → `pip install -r requirements.txt` → `python manage.py migrate` → `python manage.py collectstatic --noinput` → `sudo systemctl restart sigecap` |
| Pruebas automáticas | `python manage.py test` |
| Revisar configuración de producción | `python manage.py check --deploy` |
| Regenerar diccionario de datos | `python manage.py diccionario_datos` |
| Limpiar sesiones vencidas | `python manage.py clearsessions` (puede ir en cron semanal) |
| Datos de prueba | `python manage.py cargar_demo` / `cargar_demo --borrar` (no usar en producción) |

## 8. Solución de problemas

| Síntoma | Causa probable |
|---|---|
| `Access denied for user` | Usuario o contraseña de la base incorrectos (`SIGECAP_DB_*`) |
| `Can't connect to MySQL server` | MySQL apagado (en XAMPP: *Start*), o el puerto 3306 lo ocupa otro MySQL |
| `Unknown database 'sigecap'` | Falta crear la base (paso 2 de la instalación) |
| Página sin estilos en producción | Falta `collectstatic` o el `alias` de Nginx |
| Error 400 *Bad Request* | El dominio no está en `SIGECAP_ALLOWED_HOSTS` |
| Error CSRF al enviar formularios | Falta el dominio con `https://` en `SIGECAP_CSRF_ORIGINS` |
| El QR de la constancia abre `127.0.0.1` | Define `SIGECAP_URL_PUBLICA` con la dirección real del servidor |
