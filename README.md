# ChordPositions API

**Evaluación Sumativa N° 4 — Programación Back End**

API REST para consultar las distintas **posturas de un acorde** en instrumentos de cuerdas (guitarra, ukelele y bajo). Cada postura incluye su digitación, dificultad, diagrama SVG generado en el servidor y reglas de visibilidad por objeto.

El proyecto implementa las tres tecnologías obligatorias de la evaluación:

| Requisito | Implementación |
| --- | --- |
| Django REST Framework | ViewSets, serializers, paginación, filtros, throttling y documentación OpenAPI |
| Simple JWT | Login, refresh, verify, logout con blacklist y cambio de contraseña |
| Django Guardian | Permisos por objeto para posturas, colecciones y canciones |
| Integración externa | Google OAuth con Google Identity Services |
| Despliegue | Render + PostgreSQL + Gunicorn + WhiteNoise |

---

## 1. Dominio

Una **postura** relaciona un **acorde** con un **instrumento** y describe cómo digitarlo:

- `trastes`: traste por cada cuerda (`-1` = apagada, `0` = al aire).
- `dedos`: dedo por cada cuerda (`0` = sin dedo, `1` índice … `4` meñique).
- `cejilla`, `cejilla_desde`, `cejilla_hasta`: cejilla opcional.
- `posicion`: traste base del diagrama.
- `dificultad`: principiante, intermedio o avanzado.
- `es_publica` y `propietario`: control de acceso.

Además:

- **Instrumentos**: guitarra acústica, guitarra eléctrica, ukelele y bajo.
- **Acordes**: 26 acordes mayores, menores y séptimas.
- **Canciones**: progresiones de acordes con BPM y tonalidad.
- **Colecciones**: agrupaciones de posturas que se pueden compartir.
- **Favoritos**: relación única usuario–postura.

Los diagramas SVG se generan en `acordes/diagram.py`, sin dependencias externas.

---

## 2. Arquitectura

```text
Evaluacion4_ChordPositions/
├── chordpositions/        # Configuración Django, settings, URLs, WSGI/ASGI
├── usuarios/              # Usuario custom, JWT, Google OAuth, perfil
├── acordes/               # Dominio musical, ViewSets, SVG, catálogo de ejemplo, tests
├── api/                   # Paginación, throttling, permisos, errores, resumen
├── docs/                  # Documentación funcional y de despliegue
├── build.sh               # Build de Render
├── render.yaml            # Infraestructura como código para Render
├── Procfile               # Alternativa de arranque con Gunicorn
└── requirements.txt
```

### Roles

| Rol | Permisos |
| --- | --- |
| `estudiante` | Explorar posturas públicas, favoritos, colecciones y canciones; crear sus propias colecciones y canciones |
| `profesor` | Todo lo anterior + crear/editar/eliminar posturas y compartirlas con Guardian |
| `admin` | Acceso total, administración Django y visibilidad de todos los objetos |

Un estudiante **no puede** crear posturas (respuesta `403`). Los permisos finos se asignan con `assign_perm` al crear cada objeto y se consultan con `has_perm` / `get_objects_for_user`.

---

## 3. Autenticación

### 3.1 JWT con Simple JWT

```http
POST /api/auth/login/
Content-Type: application/json

{
  "email": "usuario@ejemplo.cl",
  "password": "TuClave123!"
}
```

Respuesta:

```json
{
  "refresh": "eyJ0eXAiOiJKV1Qi...",
  "access": "eyJ0eXAiOiJKV1Qi...",
  "usuario": {
    "id": 3,
    "email": "usuario@ejemplo.cl",
    "nombre": "Usuario de Ejemplo",
    "rol": "estudiante",
    "proveedor_auth": "local",
    "puede_crear_posturas": false
  }
}
```

En cada solicitud protegida:

```http
Authorization: Bearer <access_token>
```

- Access token: 30 minutos (configurable).
- Refresh token: 1 día, rotación y blacklist activas.
- `POST /api/auth/logout/` invalida el refresh.
- `POST /api/auth/cambiar-password/` invalida todos los refresh emitidos.

### 3.2 Google OAuth

El frontend carga Google Identity Services y envía el **ID token** (`credential`) a:

```http
POST /api/auth/google/
Content-Type: application/json

{ "credential": "<id_token_de_google>" }
```

El backend valida el token contra `https://oauth2.googleapis.com/tokeninfo`, comprueba `aud`, `iss`, `email_verified` y expiración, y luego crea o vincula la cuenta local.

Para habilitarlo se configura `GOOGLE_CLIENT_ID` con un Client ID de tipo **Web application** de Google Cloud. La primera vez, la cuenta se crea con rol **estudiante**; el rol se puede cambiar desde `/admin/`.

El estado de la configuración se consulta en `GET /api/auth/google/config/`. Si no hay Client ID, el dashboard indica que Google no está configurado.

Más detalles en [`docs/PRUEBA_GOOGLE.md`](docs/PRUEBA_GOOGLE.md).

---

## 4. Endpoints principales

La documentación interactiva está en:

- Swagger UI: `/api/docs/`
- Redoc: `/api/redoc/`
- Esquema OpenAPI: `/api/schema/`

| Método | Ruta | Descripción |
| --- | --- | --- |
| GET | `/api/` | Información y mapa de la API |
| GET | `/api/health/` | Health check (sin auth) |
| GET | `/api/resumen/` | Métricas del dashboard |
| POST | `/api/auth/registro/` | Registrar estudiante o profesor |
| POST | `/api/auth/login/` | Login JWT |
| POST | `/api/auth/refresh/` | Renovar access token |
| POST | `/api/auth/verify/` | Verificar token |
| POST | `/api/auth/logout/` | Cerrar sesión (blacklist) |
| GET/PATCH | `/api/auth/me/` | Perfil |
| POST | `/api/auth/cambiar-password/` | Cambiar contraseña |
| GET | `/api/auth/google/config/` | Configuración pública de Google |
| POST | `/api/auth/google/` | Login con ID token de Google |
| GET | `/api/instrumentos/` | Instrumentos |
| GET | `/api/acordes/` | Acordes (búsqueda y filtros) |
| GET | `/api/acordes/{id}/posturas/` | Posturas visibles de un acorde |
| GET | `/api/posturas/` | Posturas visibles |
| POST | `/api/posturas/` | Crear postura (profesor/admin) |
| GET | `/api/posturas/mias/` | Mis posturas |
| GET | `/api/posturas/compartidos-conmigo/` | Posturas compartidas vía Guardian |
| GET | `/api/posturas/{id}/diagrama/` | Diagrama SVG |
| POST | `/api/posturas/{id}/compartir/` | Compartir postura |
| POST | `/api/posturas/{id}/revocar/` | Revocar acceso |
| GET/POST | `/api/canciones/` | Canciones y progresiones |
| GET | `/api/canciones/mias/` | Mis canciones |
| GET/POST | `/api/colecciones/` | Colecciones |
| GET | `/api/colecciones/compartidas-conmigo/` | Colecciones compartidas |
| POST | `/api/colecciones/{id}/agregar-postura/` | Agregar postura |
| POST | `/api/colecciones/{id}/quitar-postura/` | Quitar postura |
| POST | `/api/colecciones/{id}/compartir/` | Compartir colección |
| POST | `/api/colecciones/{id}/revocar/` | Revocar acceso |
| GET/POST | `/api/favoritos/` | Favoritos del usuario |
| POST | `/api/favoritos/alternar/` | Agregar o quitar favorito |
| GET | `/api/usuarios/` | Staff ve todos; el resto solo su perfil |

La referencia completa con parámetros y ejemplos está en [`docs/API.md`](docs/API.md).

### Filtros y paginación

- `?page=`, `?page_size=` (máximo 100).
- Posturas: `?search=`, `?instrumento=`, `?acorde=`, `?dificultad=`, `?ordering=`.
- Acordes: `?search=`, `?calidad=`.
- Canciones: `?search=`, `?tonalidad=`.
- Colecciones: `?search=`, `?es_publica=`.

---

## 5. Dashboard web

La raíz `/` sirve un dashboard estático que consume la misma API:

- Login con correo/contraseña, registro y botón de Google.
- Explorador de posturas con diagramas SVG y filtros.
- Favoritos con corazón persistente.
- Colecciones con detalle y edición de posturas.
- Canciones con progresiones visuales.
- Sección “Compartidos conmigo”.
- Formulario de creación de posturas para profesores.
- Perfil y cambio de contraseña.

El frontend usa `fetch`, guarda los JWT en `localStorage` y renueva el access token automáticamente con el refresh.

---

## 6. Ejecución local

Requisitos: Python 3.12.

```powershell
cd Evaluacion4_ChordPositions
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env

python manage.py migrate
python manage.py seed_demo --email tu@correo.cl
python manage.py runserver
```

Abrir <http://127.0.0.1:8000/>.

### Cuenta de acceso

No hay cuentas predefinidas. Puedes entrar de dos formas:

1. **Con Google**: configura `GOOGLE_CLIENT_ID` en `.env` y usa el botón **Continuar con Google**. La cuenta se crea automáticamente con rol estudiante.
2. **Con correo y contraseña**: usa el formulario de registro del dashboard o crea un superusuario:

```powershell
python manage.py createsuperuser
```

El catálogo de ejemplo se carga con `seed_demo --email tu@correo.cl`. Si el correo no existe, el comando crea una cuenta de administrador sin contraseña local para que puedas entrar con Google usando ese mismo correo. También puedes usar `SEED_OWNER_EMAIL` en lugar de `--email`.

Para probar el flujo de compartir de Guardian puedes registrar una segunda cuenta desde el dashboard o con Google. El admin de Django está en `/admin/`.

---

## 7. Pruebas

```powershell
python manage.py test
```

La suite cubre 82 casos:

- Modelo de usuario, roles, normalización de correo y superusuario.
- Registro, login, refresh, verify, logout y cambio de contraseña.
- Google OAuth (token inválido, audiencia, expiración, email no verificado, vinculación de cuentas) con `requests` mockeado.
- Validaciones de posturas (cuerdas, trastes, cejilla, posición) y canciones.
- Visibilidad pública/privada, permisos Guardian, compartir y revocar.
- Favoritos, colecciones, canciones y resumen.
- Health check, información, OpenAPI y dashboard.

También se puede verificar la configuración y el esquema:

```powershell
python manage.py check
python manage.py spectacular --file schema.yml
```

---

## 8. Despliegue en Render

El repositorio incluye `render.yaml`, `build.sh` y `Procfile`.

Resumen:

1. Subir el proyecto a GitHub.
2. En Render, **New > Blueprint** y seleccionar el repositorio (o crear un Web Service manual).
3. Render crea el Web Service y la base PostgreSQL.
4. `build.sh` instala dependencias, ejecuta `collectstatic`, `migrate` y, si `SEED_OWNER_EMAIL` está definido, `seed_demo --email`.
5. Configurar `DJANGO_CSRF_TRUSTED_ORIGINS` con la URL pública.
6. Configurar `GOOGLE_CLIENT_ID` y `SEED_OWNER_EMAIL`.
7. Verificar `/api/health/` y `/api/docs/`.

El procedimiento detallado está en [`docs/DESPLIEGUE.md`](docs/DESPLIEGUE.md).

---

## 9. Seguridad

- Contraseñas con validadores de Django (mínimo 8 caracteres, no numéricas, no comunes).
- JWT firmados con `SECRET_KEY`; blacklist de refresh.
- Throttling separado para anónimos, usuarios, login y Google.
- Permisos por rol + permisos por objeto con Guardian.
- En producción: HTTPS obligatorio, HSTS, cookies seguras, `X-Frame-Options: DENY`, `SECURE_CONTENT_TYPE_NOSNIFF`.
- Errores uniformes sin filtrar trazas.
- Variables sensibles fuera del repositorio (`.env` ignorado).

---

## 10. Documentación

| Documento | Contenido |
| --- | --- |
| [`docs/API.md`](docs/API.md) | Referencia de endpoints, parámetros y ejemplos |
| [`docs/DESPLIEGUE.md`](docs/DESPLIEGUE.md) | Guía paso a paso para Render |
| [`docs/PRUEBA_GOOGLE.md`](docs/PRUEBA_GOOGLE.md) | Configuración de Google Cloud y prueba real |
| [`docs/CHECKLIST.md`](docs/CHECKLIST.md) | Checklist de la rúbrica y guion de defensa |

---

## 11. Créditos

Proyecto desarrollado para la **Evaluación Sumativa N° 4** de Programación Back End.

- Django 5.2.8
- Django REST Framework 3.16.1
- Simple JWT 5.5.1
- Django Guardian 3.2.0
- drf-spectacular 0.28.0
- PostgreSQL / SQLite
- Render / Gunicorn / WhiteNoise
