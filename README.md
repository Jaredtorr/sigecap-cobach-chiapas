# SIGECAP-COBACH

**Sistema Integral de Gestión de Cuentas Institucionales y Capacitación del Personal**
Colegio de Bachilleres de Chiapas · Dirección de Tecnologías e Innovación Educativa · Departamento de Tecnologías Educativas y Procesos Digitales.

## Qué hace

| Módulo del proyecto | Dónde está en el sistema |
|---|---|
| 1. Gestión de cuentas de correo institucional | **Solicitudes de correo** (alta, reactivación, restablecimiento y baja, con estados *pendiente, en proceso, atendida, cancelada* e historial) y **Padrón de personal** (importación desde Excel) |
| 2. Administración de cursos | **Cursos y asistencia** → nuevo curso (modalidad, fechas, horario, responsable, instructor, cupo) |
| 3. Participantes y asistencia | Pestañas *Inscribir participantes* y *Sesiones y asistencia* del curso; acreditación automática por % de asistencia |
| 4. Constancias | Botón *Emitir constancias* del curso; PDF con ReportLab, folio único y **código QR** de verificación; página pública `/verificar/` |
| 5. Reportes y estadísticas | **Reportes y estadísticas**: por centro educativo, coordinación de zona, género, tipo de personal, solicitudes y participación en cursos; exportación a **Excel y PDF** |
| 6. Documentación | `docs/manual_usuario.md`, `docs/manual_administracion.md`, `docs/diccionario_datos.md` |

Roles: **Administrador** (todo, incluidos usuarios, catálogos, bitácora y respaldos), **Operador** (registra y edita, sin administrar) y **Consulta** (solo ve y exporta).

Seguridad: contraseñas con hash de Django, cambio obligatorio en el primer acceso, bloqueo tras 5 intentos fallidos durante 15 min, cierre de sesión tras 60 min sin uso, protección CSRF, bitácora de operaciones y respaldos.

## Tecnologías

Python 3.11+ · Django 5 · HTML5/CSS3 · Bootstrap 5 (incluido en `static/vendor`, funciona sin internet) · JavaScript · MySQL/MariaDB (o PostgreSQL) · ReportLab · Pandas + OpenPyXL.

## Instalación en Mac con XAMPP (desarrollo)

1. **Enciende MySQL** en XAMPP (*Manage Servers → MySQL Database → Start*).
2. **Crea la base de datos.** Abre <http://localhost/phpmyadmin>, pestaña *SQL*, y ejecuta:
   ```sql
   CREATE DATABASE sigecap CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```
3. **Abre la Terminal en esta carpeta** y crea el entorno de Python (solo la primera vez):
   ```bash
   cd "/Users/jaredtm/Downloads/estancia /estancia2/sigecap"
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
4. **Crea las tablas, los roles y tu administrador:**
   ```bash
   python manage.py migrate
   python manage.py inicializar          # te pide la contraseña del usuario «admin»
   python manage.py cargar_demo          # opcional: datos ficticios para probar
   ```
5. **Arranca el sistema:**
   ```bash
   python manage.py runserver
   ```
   Abre <http://127.0.0.1:8000>, entra con `admin` y la contraseña que pusiste. Te pedirá cambiarla.

Cada vez que vuelvas a trabajar: enciende MySQL en XAMPP y en la Terminal ejecuta `source .venv/bin/activate` y `python manage.py runserver`.

Para quitar los datos de demostración: `python manage.py cargar_demo --borrar`.

> Si la Terminal dice que `python3` no existe, instálalo desde <https://www.python.org/downloads/macos/>.
> Si MySQL de Homebrew ocupa el puerto 3306, detenlo con `brew services stop mysql`.

## Comandos útiles

| Comando | Para qué |
|---|---|
| `python manage.py test` | Ejecuta las pruebas automáticas |
| `python manage.py respaldar` | Genera un respaldo en `respaldos/` |
| `python manage.py diccionario_datos` | Regenera `docs/diccionario_datos.md` |
| `python manage.py createsuperuser` | Crea otra cuenta de administrador técnico |

## Configuración (variables de entorno)

Valores por defecto pensados para XAMPP. En el servidor se definen como variables de entorno:

| Variable | Por defecto | Uso |
|---|---|---|
| `SIGECAP_DEBUG` | `1` | Ponla en `0` en el servidor |
| `SIGECAP_SECRET_KEY` | clave de desarrollo | **Obligatoria** en el servidor |
| `SIGECAP_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Dominio del servidor |
| `SIGECAP_DB_ENGINE` | `mysql` | `mysql`, `postgresql` o `sqlite` |
| `SIGECAP_DB_NAME` / `_USER` / `_PASSWORD` / `_HOST` / `_PORT` | `sigecap` / `root` / vacío / `127.0.0.1` / `3306` | Conexión a la base |
| `SIGECAP_URL_PUBLICA` | `http://127.0.0.1:8000` | Dirección que va dentro del QR de las constancias |
| `SIGECAP_DOMINIO_CORREO` | `cobach.edu.mx` | Dominio para sugerir correos |
| `SIGECAP_RESPALDOS_DIR` | `respaldos/` | Carpeta de respaldos |

El despliegue en el servidor Linux se explica en `docs/manual_administracion.md`.

## Estructura

```
config/        configuración de Django (settings, urls)
core/          acceso, roles, usuarios, bitácora, respaldos, panel principal, comandos
personal/      padrón de personal, centros educativos y coordinaciones de zona
correos/       solicitudes de correo institucional y su historial
capacitacion/  cursos, sesiones, inscripciones, asistencia y constancias (PDF + QR)
reportes/      estadísticas y exportación a Excel/PDF
templates/     pantallas (Bootstrap 5)
static/        estilos, logotipos y Bootstrap local
docs/          manuales y diccionario de datos
```

Fuera del alcance de esta primera versión (fase 2 del proyecto): integración directa con Google Workspace y carga masiva del histórico con validación avanzada.
