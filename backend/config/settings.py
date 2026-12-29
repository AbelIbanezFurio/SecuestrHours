from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR.parent / 'frontend' / 'media'
ANGULAR_DIST_DIR = BASE_DIR.parent / 'frontend' / 'dist' / 'frontend_angular' / 'browser'


def _load_env_setting(key, default=''):
    val = os.environ.get(key, '').strip()
    if val:
        return val
    for fname in ('clientIDyclientSecret.env', '.env'):
        fpath = BASE_DIR / fname
        if fpath.is_file():
            try:
                for line in fpath.read_text(encoding='utf-8').splitlines():
                    line = line.strip()
                    if not line or line.startswith('#') or '=' not in line:
                        continue
                    k, v = line.split('=', 1)
                    if k.strip() == key:
                        return v.strip().strip('"').strip("'")
            except OSError:
                pass
    return default


SECRET_KEY = _load_env_setting(
    'DJANGO_SECRET_KEY',
    'django-insecure-daw-game-tracker-key-change-in-production'
)
ENCRYPTION_KEY = _load_env_setting('ENCRYPTION_KEY', SECRET_KEY)

DEBUG = _load_env_setting('DJANGO_DEBUG', 'True').lower() in ('1', 'true', 'yes')

ALLOWED_HOSTS = ['*']

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Terceros
    'corsheaders',
    'rest_framework',
    # App local
    'tracker',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'tracker.security.SecurityHeadersMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [ANGULAR_DIST_DIR],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# -------------------------------------------------------------
# BASE DE DATOS
# Por defecto se utiliza SQLite para funcionar inmediatamente sin
# configuraciones previas. Para conectar con tu servidor MySQL
# (MySQL Workbench), descomenta el bloque 'mysql' y comenta 'sqlite3'.
# -------------------------------------------------------------
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
        'OPTIONS': {
            'timeout': 20,
        },
    }
    # CONFIGURACIÓN PARA MYSQL (Descomentar cuando tu servidor MySQL esté activo):
    # 'default': {
    #     'ENGINE': 'django.db.backends.mysql',
    #     'NAME': 'tracker_videojuegos',
    #     'USER': 'root',
    #     'PASSWORD': 'tu_password',
    #     'HOST': 'localhost',
    #     'PORT': '3306',
    #     'OPTIONS': {
    #         'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
    #         'charset': 'utf8mb4',
    #     }
    # }
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'es-es'
TIME_ZONE = 'Europe/Madrid'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [ANGULAR_DIST_DIR, FRONTEND_DIR] if ANGULAR_DIST_DIR.is_dir() else [FRONTEND_DIR]

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Solo permitir peticiones del mismo origen (CORS cerrado a orígenes externos)
CORS_ALLOW_ALL_ORIGINS = False

# Endurecimiento de cookies, cabeceras y transporte HTTPS
IS_HTTPS = os.environ.get('SECUESTRHOURS_HTTPS', '0') == '1'
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_SECURE = IS_HTTPS
CSRF_COOKIE_SECURE = IS_HTTPS
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'tracker.authentication.CsrfExemptSessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ] + (['rest_framework.renderers.BrowsableAPIRenderer'] if DEBUG else [])
}

# Configuración de Envío de Correos Electrónicos (Remitente oficial de la web)
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', 'secuestrhours@gmail.com')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', 'rhsmbuccxeiwooom')
DEFAULT_FROM_EMAIL = 'SecuestrHours <secuestrhours@gmail.com>'

