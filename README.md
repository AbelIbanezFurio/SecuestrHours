# SecuestrHours

**Plataforma Web Multiplataforma para el Seguimiento Detallado de Horas y Logros de Videojuegos en Comunidad**  
Desarrollado por **Avangard Interactive** (Abel Ibáñez Furió · Proyecto Intermodular 2º DAW).

Repositorio oficial: `https://github.com/AbelIbanezFurio/SecuestrHours.git`

---

## Descripción

**SecuestrHours** centraliza el historial real de horas jugadas y logros/trofeos obtenidos en videojuegos a lo largo de múltiples ecosistemas (**PC/Steam, PlayStation, Xbox y Nintendo**):

- **Desglose granular de horas y platino 100%:** Asocia múltiples plataformas a un mismo título, divide el tiempo en tramos/conceptos (campaña, online, rejugadas, ediciones) y organízalos mediante contenedores *drag & drop*.
- **Catálogo enriquecido y caché global (`CatalogoJuego`):** Portadas, metadatos, galerías 16:9 y catálogo de trofeos obtenidos desde **IGDB**, **Steam Store & Web API** y **RAWG.io** con almacenamiento en caché compartida.
- **Sincronización multiplataforma segura:** Vinculación de cuentas de **Steam**, **PlayStation Network (NPSSO)** y **Xbox Live (OAuth)** con cifrado simétrico **Fernet (AES-CBC + HMAC)** en reposo.
- **Perfiles personalizables y red social:** Avatar procedural pixel-art (con historial de 5 versiones), subida/recorte de avatar y banner, expositores, amigos por `@nickname` y estado en línea.
- **Seguridad OWASP & HTTPS:** Sesiones con cookies `HttpOnly / SameSite=Lax / Secure`, contraseñas con **PBKDF2-SHA256**, cabeceras CSP/HSTS/X-Frame-Options/nosniff, *rate limiting* y servidor HTTPS local (`cheroot`).

---

## Estructura del Repositorio

```text
SecuestrHours/
├── backend/                          # Backend Python 3 + Django REST Framework
│   ├── certs/                        # Certificados SSL locales (no subir key.pem a Git)
│   ├── config/                       # Configuración principal (settings.py, urls.py, wsgi.py)
│   ├── tracker/                      # App principal (modelos, serializers, vistas, servicios)
│   │   ├── models.py                 # 13 modelos propios en 3FN (+ auth_user)
│   │   ├── serializers.py            # Validación y serialización REST
│   │   ├── views.py                  # ViewSets y endpoints de autenticación/perfil/sync
│   │   ├── urls.py                   # Rutas de la API REST (/api/...)
│   │   ├── crypto_service.py         # Cifrado Fernet para tokens externos
│   │   ├── catalog_service.py        # Caché global CatalogoJuego
│   │   ├── igdb_service.py           # Integración IGDB API v4
│   │   ├── steam_service.py          # Integración Steam Web & Store API
│   │   ├── psn_service.py            # Integración PlayStation Network (psnawp)
│   │   ├── xbox_service.py           # Integración Xbox Live / Microsoft OAuth
│   │   ├── avatar_service.py         # Generación de avatares procedurales
│   │   ├── security.py               # Cabeceras de seguridad y rate limiting
│   │   └── tests.py                  # Batería de 7 suites de pruebas automatizadas
│   ├── manage.py
│   └── run_https.py                  # Servidor HTTPS local (cheroot) en puerto 8443
├── frontend/                         # Aplicación SPA (Angular + HTML5/CSS3/ES6+)
├── database/                         # Scripts SQL de referencia
│   ├── schema.sql                    # Estructura DDL MySQL (InnoDB, utf8mb4)
│   └── seed_data.sql                 # Datos iniciales de plataformas y consolas
├── scripts/
│   └── import_ods.py                 # Utilidad de importación inicial desde .ods
├── requirements.txt                  # Dependencias Python exactas
├── iniciar_servidor.bat              # Arranque rápido HTTP en Windows
├── iniciar_servidor_https.bat        # Arranque rápido HTTPS en Windows
└── README.md
```

---

## Requisitos Previos

- **Python** 3.11+ (probado con Django 5+)
- **Node.js** 20+ y **Angular CLI** (para compilar o desarrollar `/frontend`)
- **MySQL 8.0** (opcional para producción; en local funciona de forma inmediata con **SQLite en modo WAL**)

---

## Instalación y Puesta en Marcha Local

### 1. Clonar el repositorio

```bash
git clone https://github.com/AbelIbanezFurio/SecuestrHours.git
cd SecuestrHours
```

### 2. Configurar el entorno virtual e instalar dependencias

```bash
cd backend
python -m venv venv
# En Windows:
venv\Scripts\activate
# En Linux/macOS:
# source venv/bin/activate

pip install -r ../requirements.txt
```

### 3. Variables de entorno (`.env`)

Crea un archivo `.env` dentro de `backend/` (nunca lo subas al repositorio) con las claves necesarias:

```env
SECRET_KEY=tu_clave_secreta_django
DEBUG=True
FERNET_KEY=tu_clave_fernet_base64
IGDB_CLIENT_ID=tu_client_id_twitch_igdb
IGDB_CLIENT_SECRET=tu_client_secret_twitch_igdb
STEAM_API_KEY=tu_steam_api_key
RAWG_API_KEY=tu_rawg_api_key
XBOX_CLIENT_ID=tu_azure_client_id
XBOX_CLIENT_SECRET=tu_azure_client_secret
```

### 4. Aplicar migraciones y ejecutar pruebas

```bash
python manage.py migrate
python manage.py test tracker -v 2
```

### 5. Arrancar el servidor HTTPS local

```bash
python run_https.py
```

La aplicación quedará accesible en:
- **Aplicación Web (HTTPS):** `https://127.0.0.1:8443/`
- **API REST:** `https://127.0.0.1:8443/api/`
- **Panel de Administración Django:** `https://127.0.0.1:8443/admin/`

> También puedes usar `iniciar_servidor_https.bat` en Windows para automatizar el arranque.

---

## Principales Endpoints de la API (`/api/`)

| Módulo | Método | Endpoint | Descripción |
| :--- | :--- | :--- | :--- |
| **Auth** | `POST` | `/api/registro/`, `/api/login/`, `/api/logout/` | Registro, inicio y cierre de sesión con cookies `HttpOnly` |
| **Auth** | `GET` | `/api/auth/status/`, `/api/check-nickname/` | Comprobación de sesión y disponibilidad de `@nickname` |
| **Recuperación** | `POST` | `/api/password-reset/solicitar/`, `/api/password-reset/confirmar/` | Flujo de recuperación de contraseña por código |
| **Perfil** | `GET/PATCH` | `/api/perfil/`, `/api/perfil/reroll/`, `/api/perfil/restaurar/`, `/api/perfil/media/` | Edición de perfil, avatar procedural, historial y banner |
| **Cuentas** | `GET/POST` | `/api/perfil/cuentas/`, `/api/xbox/auth/`, `/api/xbox/callback/` | Vinculación cifrada de Steam, PSN (NPSSO) y Xbox OAuth |
| **Juegos** | `CRUD` | `/api/juegos/`, `/api/plataformas/`, `/api/igdb/buscar/` | Biblioteca, plataformas y autocompletado IGDB/Steam/RAWG |
| **Horas** | `CRUD` | `/api/juegos-plataformas/`, `/api/desgloses/`, `/api/grupos-desglose/` | Tramos por plataforma, desgloses y grupos *drag & drop* |
| **Estadísticas** | `GET` | `/api/estadisticas/` | Resumen global de horas y métricas del jugador |
| **Social** | `GET/POST` | `/api/amigos/`, `/api/amigos/solicitar/`, `/api/amigos/responder/`, `/api/amigos/<id>/perfil/` | Solicitudes de amistad, estado en línea y visita de perfiles |

---

## Seguridad y Buenas Prácticas

- **No subir archivos sensibles a GitHub:** Asegúrate de incluir en `.gitignore`:
  `backend/venv/`, `backend/db.sqlite3*`, `backend/*.env`, `backend/certs/key.pem`, `frontend/node_modules/` y `__pycache__/`.
- **Protección frente a OWASP Top 10:** Consultas parametrizadas vía ORM (SQLi), escape HTML + `Content-Security-Policy` (XSS), cookies `HttpOnly/SameSite=Lax/Secure` + token CSRF, control de acceso por perfil propietario y *rate limiting* en endpoints críticos.

---

## Licencia y Autoría

Proyecto académico y de portfolio desarrollado por **Abel Ibáñez Furió** (*Avangard Interactive* · 2º DAW).
