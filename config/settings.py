"""
Configuración de SIGECAP-COBACH.

Los valores sensibles se leen de variables de entorno. Los valores por defecto
sirven para desarrollo con XAMPP en la misma computadora (MySQL, usuario root
sin contraseña). En el servidor institucional deben definirse las variables
SIGECAP_SECRET_KEY, SIGECAP_DEBUG=0, SIGECAP_ALLOWED_HOSTS y las de la base de datos.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    return default if value is None else value.strip().lower() in {"1", "true", "si", "sí", "yes"}


# --------------------------------------------------------------------------- #
#  Seguridad básica
# --------------------------------------------------------------------------- #
DEBUG = env_bool("SIGECAP_DEBUG", True)
SECRET_KEY = env("SIGECAP_SECRET_KEY", "solo-para-desarrollo-cambiar-en-servidor-sigecap-cobach-2026")
if not DEBUG and SECRET_KEY.startswith("solo-para-desarrollo"):
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured("En el servidor define SIGECAP_SECRET_KEY con una clave propia y secreta.")
ALLOWED_HOSTS = [h.strip() for h in env("SIGECAP_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in env("SIGECAP_CSRF_ORIGINS", "").split(",") if o.strip()]

# --------------------------------------------------------------------------- #
#  Aplicaciones
# --------------------------------------------------------------------------- #
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # Módulos del sistema
    "core",
    "personal",
    "correos",
    "capacitacion",
    "reportes",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "core.middleware.InactividadMiddleware",  # después de mensajes: avisa al cerrar la sesión por inactividad
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.sistema",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# --------------------------------------------------------------------------- #
#  Base de datos: MySQL (XAMPP) por defecto. PostgreSQL o SQLite opcionales.
# --------------------------------------------------------------------------- #
DB_ENGINE = env("SIGECAP_DB_ENGINE", "mysql")

if DB_ENGINE == "sqlite":
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "sigecap.sqlite3"}}
elif DB_ENGINE == "postgresql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("SIGECAP_DB_NAME", "sigecap"),
            "USER": env("SIGECAP_DB_USER", "postgres"),
            "PASSWORD": env("SIGECAP_DB_PASSWORD", ""),
            "HOST": env("SIGECAP_DB_HOST", "127.0.0.1"),
            "PORT": env("SIGECAP_DB_PORT", "5432"),
        }
    }
else:
    # PyMySQL se registra como MySQLdb (ver config/__init__.py): no requiere compilar nada.
    DATABASES = {
        "default": {
            "ENGINE": "core.db.mysql",  # motor oficial de Django + soporte para MariaDB 10.4 de XAMPP
            "NAME": env("SIGECAP_DB_NAME", "sigecap"),
            "USER": env("SIGECAP_DB_USER", "root"),
            "PASSWORD": env("SIGECAP_DB_PASSWORD", ""),
            "HOST": env("SIGECAP_DB_HOST", "127.0.0.1"),
            "PORT": env("SIGECAP_DB_PORT", "3306"),
            "OPTIONS": {"charset": "utf8mb4", "init_command": "SET sql_mode='STRICT_TRANS_TABLES'"},
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --------------------------------------------------------------------------- #
#  Contraseñas y sesiones
# --------------------------------------------------------------------------- #
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "core:login"
LOGIN_REDIRECT_URL = "core:panel"
LOGOUT_REDIRECT_URL = "core:login"

# La cookie de sesión es HttpOnly (JavaScript no puede leerla) y SameSite=Lax.
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 12 * 60 * 60          # duración máxima: 12 horas
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SIGECAP_INACTIVIDAD_MINUTOS = int(env("SIGECAP_INACTIVIDAD_MINUTOS", "60"))  # se cierra tras 1 h sin uso
CSRF_COOKIE_SAMESITE = "Lax"

# Bloqueo de inicio de sesión tras intentos fallidos.
SIGECAP_LOGIN_MAX_INTENTOS = 5
SIGECAP_LOGIN_BLOQUEO_MINUTOS = 15

# Encabezados de seguridad.
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"

if not DEBUG:
    # En el servidor institucional con HTTPS.
    SESSION_COOKIE_SECURE = env_bool("SIGECAP_HTTPS", True)
    CSRF_COOKIE_SECURE = env_bool("SIGECAP_HTTPS", True)
    SECURE_HSTS_SECONDS = 31536000 if env_bool("SIGECAP_HTTPS", True) else 0
    # Redirige http → https y reconoce el HTTPS que termina en Nginx (proxy inverso).
    SECURE_SSL_REDIRECT = env_bool("SIGECAP_HTTPS", True)
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# --------------------------------------------------------------------------- #
#  Idioma, zona horaria y archivos
# --------------------------------------------------------------------------- #
LANGUAGE_CODE = "es-mx"
TIME_ZONE = "America/Mexico_City"
USE_I18N = True
USE_TZ = True
USE_THOUSAND_SEPARATOR = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

# Carpeta de respaldos de la base de datos (comando: python manage.py respaldar).
SIGECAP_RESPALDOS_DIR = Path(env("SIGECAP_RESPALDOS_DIR", str(BASE_DIR / "respaldos")))

# Dirección pública del sistema, usada en el código QR de las constancias.
SIGECAP_URL_PUBLICA = env("SIGECAP_URL_PUBLICA", "http://127.0.0.1:8000")

MESSAGE_TAGS = {10: "secondary", 20: "info", 25: "success", 30: "warning", 40: "danger"}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"sigecap": {"handlers": ["console"], "level": "INFO"}},
}
SIGECAP_DOMINIO_CORREO = env("SIGECAP_DOMINIO_CORREO", "cobach.edu.mx")
