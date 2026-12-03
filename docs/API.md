# Referencia de la API

Base local: `http://127.0.0.1:8000/api/`

Todas las respuestas son JSON, excepto el diagrama SVG. Las rutas protegidas requieren:

```http
Authorization: Bearer <access_token>
```

La paginación estándar devuelve:

```json
{
  "count": 30,
  "next": "http://127.0.0.1:8000/api/posturas/?page=2",
  "previous": null,
  "results": []
}
```

Parámetros comunes: `page`, `page_size` (máximo 100), `search`, `ordering`.

---

## Sistema

### `GET /api/`

Información general, autenticación y mapa de recursos. No requiere token.

### `GET /api/health/`

Verifica proceso y base de datos. No requiere token.

```json
{
  "status": "ok",
  "database": "ok",
  "servicio": "chordpositions-api",
  "version": "1.0.0",
  "timestamp": "2026-12-03T00:00:00-03:00"
}
```

Si la base falla responde `503` con `status: "degradado"`.

### `GET /api/resumen/`

Métricas del usuario autenticado para el dashboard:

- `instrumentos`, `acordes`, `posturas_publicas`
- `posturas_visibles`, `canciones`, `colecciones_visibles`
- `mis_posturas`, `mis_colecciones`, `mis_canciones`, `mis_favoritos`
- `compartidas_conmigo`
- `por_dificultad`, `por_instrumento`

---

## Autenticación

### `POST /api/auth/registro/`

```json
{
  "nombre": "Ana Pérez",
  "email": "ana@correo.cl",
  "rol": "estudiante",
  "password": "ClaveSegura123!",
  "password2": "ClaveSegura123!"
}
```

- Roles permitidos: `estudiante`, `profesor`. `admin` se rechaza.
- Respuesta `201` con mensaje y usuario.
- Errores `400` con detalle por campo.

### `POST /api/auth/login/`

```json
{ "email": "estudiante@chordpos.cl", "password": "Estudiante123!" }
```

Respuesta `200`:

```json
{
  "refresh": "...",
  "access": "...",
  "usuario": {
    "id": 3,
    "nombre": "Estudiante Tomás Herrera",
    "email": "estudiante@chordpos.cl",
    "rol": "estudiante",
    "proveedor_auth": "local",
    "puede_crear_posturas": false,
    "es_admin": false,
    "fecha_registro": "2026-12-01T12:00:00-03:00"
  }
}
```

Credenciales inválidas → `401`. Límite: 10 intentos por minuto.

### `POST /api/auth/refresh/`

```json
{ "refresh": "<refresh_token>" }
```

Devuelve un nuevo `access` y, por rotación, un nuevo `refresh`.

### `POST /api/auth/verify/`

```json
{ "token": "<access_token>" }
```

### `POST /api/auth/logout/`

Requiere access token. Body:

```json
{ "refresh": "<refresh_token>" }
```

Respuesta `205`. El refresh queda en blacklist y no puede reutilizarse.

### `GET /api/auth/me/`

Devuelve el perfil del usuario autenticado.

### `PATCH /api/auth/me/`

Permite actualizar `nombre` y `biografia`. El correo y el rol son de solo lectura.

### `POST /api/auth/cambiar-password/`

```json
{
  "password_actual": "Estudiante123!",
  "password_nuevo": "NuevaClave123!",
  "password_nuevo2": "NuevaClave123!"
}
```

Valida la contraseña actual, aplica los validadores de Django e invalida todos los refresh tokens del usuario.

---

## Google OAuth

### `GET /api/auth/google/config/`

```json
{
  "modo": "simulado",
  "client_id": "",
  "demo_habilitado": true,
  "script_url": "https://accounts.google.com/gsi/client",
  "autenticacion": "ID token de Google Identity Services"
}
```

- `modo=simulado`: el frontend muestra el flujo demo.
- `modo=real`: devuelve el Client ID para inicializar Google Identity Services.

### `POST /api/auth/google/`

```json
{ "credential": "<id_token_de_google>" }
```

El backend:

1. Envía el token a `https://oauth2.googleapis.com/tokeninfo`.
2. Verifica `aud == GOOGLE_CLIENT_ID`.
3. Verifica `iss` en `accounts.google.com` / `https://accounts.google.com`.
4. Verifica `email_verified`.
5. Verifica `exp`.
6. Crea la cuenta o vincula `google_sub` a una cuenta existente.
7. Devuelve JWT propios.

Errores `400` con `mensaje` explicativo. Límite: 20 solicitudes por minuto.

### `POST /api/auth/google/demo/`

Solo con `GOOGLE_MODO=simulado` y `GOOGLE_DEMO_HABILITADO=True`.

```json
{ "tipo": "estudiante" }
```

Valores: `estudiante`, `profesor`. Respuesta igual al login JWT. Si el modo demo está deshabilitado → `403`.

---

## Instrumentos

### `GET /api/instrumentos/`

Lista instrumentos activos. Filtros: `?search=`, `?ordering=`.

```json
{
  "id": 1,
  "nombre": "Guitarra acústica",
  "slug": "guitarra-acustica",
  "cuerdas": 6,
  "afinacion": ["E", "A", "D", "G", "B", "E"],
  "afinacion_texto": "E · A · D · G · B · E",
  "icono": "🎸",
  "activo": true,
  "orden": 1,
  "total_posturas": 20
}
```

### `GET /api/instrumentos/{id}/`

Detalle de un instrumento.

---

## Acordes

### `GET /api/acordes/`

Filtros: `?search=`, `?calidad=mayor|menor|septima|...`, `?ordering=`.

```json
{
  "id": 1,
  "nombre": "C",
  "slug": "c",
  "fundamental": "C",
  "calidad": "mayor",
  "calidad_display": "Mayor",
  "formula": "1 - 3 - 5",
  "descripcion": "Do mayor",
  "activo": true,
  "total_posturas": 3
}
```

### `GET /api/acordes/{id}/posturas/`

Posturas visibles del acorde. Acepta `?instrumento=<id>`.

---

## Posturas

### `GET /api/posturas/`

Devuelve solo posturas visibles para el usuario:

- públicas;
- propias;
- compartidas mediante Guardian;
- todas si es staff.

Filtros: `?search=`, `?instrumento=`, `?acorde=`, `?dificultad=`, `?ordering=`.

```json
{
  "id": 1,
  "acorde": 1,
  "acorde_nombre": "C",
  "acorde_slug": "c",
  "instrumento": 1,
  "instrumento_nombre": "Guitarra acústica",
  "instrumento_cuerdas": 6,
  "nombre": "Do mayor abierto",
  "descripcion": "La postura más común para empezar.",
  "dificultad": "principiante",
  "dificultad_display": "Principiante",
  "trastes": [-1, 3, 2, 0, 1, 0],
  "dedos": [0, 3, 2, 0, 1, 0],
  "cejilla": 0,
  "cejilla_desde": null,
  "cejilla_hasta": null,
  "posicion": 1,
  "es_publica": true,
  "propietario": 2,
  "propietario_nombre": "Profesora Camila Rojas",
  "diagrama_svg": "<svg ...>",
  "es_favorita": false,
  "puede_editar": false,
  "creado": "2026-12-01T12:00:00-03:00",
  "actualizado": "2026-12-01T12:00:00-03:00"
}
```

### `POST /api/posturas/`

Solo `profesor` y `admin`.

```json
{
  "acorde": 1,
  "instrumento": 1,
  "nombre": "Do mayor con cejilla en 3",
  "descripcion": "Forma de La mayor transportada.",
  "dificultad": "avanzado",
  "posicion": 3,
  "trastes": [-1, 3, 5, 5, 5, 3],
  "dedos": [0, 1, 3, 3, 3, 1],
  "cejilla": 3,
  "cejilla_desde": 2,
  "cejilla_hasta": 6,
  "es_publica": true
}
```

Validaciones:

- `len(trastes) == len(dedos) == instrumento.cuerdas`.
- Trastes entre `-1` y `24`; dedos entre `0` y `4`.
- No se permite una postura con todas las cuerdas apagadas.
- `posicion` no puede superar el menor traste pulsado.
- Si hay cejilla, `cejilla_desde < cejilla_hasta` y el traste de cejilla debe ser válido.
- No se permiten dos posturas con el mismo nombre para el mismo propietario, acorde e instrumento.

### `GET /api/posturas/{id}/`

Detalle. `404` si no es visible para el usuario.

### `PATCH /api/posturas/{id}/`

Solo propietario o staff. Se pueden actualizar los mismos campos que en la creación.

### `DELETE /api/posturas/{id}/`

Solo propietario o staff.

### `GET /api/posturas/mias/`

Posturas creadas por el usuario autenticado.

### `GET /api/posturas/compartidos-conmigo/`

Posturas privadas de otros usuarios con permiso Guardian `view_postura`.

### `GET /api/posturas/{id}/diagrama/`

Devuelve `image/svg+xml` con el diagrama. Útil para descargar o incrustar.

### `POST /api/posturas/{id}/compartir/`

Solo propietario o staff.

```json
{ "email": "estudiante2@chordpos.cl", "puede_editar": false }
```

- Siempre asigna `view_postura`.
- Con `puede_editar=true` asigna además `change_postura`.
- Respuesta `200` con mensaje.

### `POST /api/posturas/{id}/revocar/`

```json
{ "email": "estudiante2@chordpos.cl" }
```

Elimina los permisos Guardian concedidos a ese usuario sobre la postura.

---

## Canciones

### `GET /api/canciones/`

Canciones públicas, propias o compartidas. Filtros: `?search=`, `?tonalidad=`, `?ordering=`.

```json
{
  "id": 1,
  "titulo": "Ritmo I - V - vi - IV",
  "artista": "Ejercicio de clase",
  "genero": "Pop",
  "tonalidad": "C",
  "bpm": 85,
  "progresion": ["C", "G", "Am", "F"],
  "descripcion": "La progresión más usada en la música popular.",
  "es_publica": true,
  "propietario": 2,
  "propietario_nombre": "Profesora Camila Rojas",
  "puede_editar": true,
  "creado": "2026-12-01T12:00:00-03:00"
}
```

### `POST /api/canciones/`

```json
{
  "titulo": "Mi progresión",
  "artista": "Anónimo",
  "genero": "Pop",
  "tonalidad": "C",
  "bpm": 90,
  "progresion": ["C", "G", "Am", "F"],
  "descripcion": "Para practicar cambios.",
  "es_publica": true
}
```

Validaciones: al menos un acorde, máximo 64, BPM entre 30 y 300.

### `GET /api/canciones/mias/`

Canciones del usuario.

### `PATCH` / `DELETE /api/canciones/{id}/`

Solo propietario o staff.

---

## Colecciones

### `GET /api/colecciones/`

Colecciones públicas, propias o compartidas. Filtros: `?search=`, `?es_publica=`.

```json
{
  "id": 1,
  "nombre": "Rutina principiante",
  "descripcion": "Acordes abiertos para las primeras clases.",
  "es_publica": true,
  "propietario": 2,
  "propietario_nombre": "Profesora Camila Rojas",
  "posturas": [ ... ],
  "total_posturas": 6,
  "puede_editar": true,
  "creado": "2026-12-01T12:00:00-03:00"
}
```

### `POST /api/colecciones/`

Cualquier usuario autenticado puede crear colecciones propias.

```json
{ "nombre": "Clase de los martes", "descripcion": "Material semanal", "es_publica": false }
```

### `POST /api/colecciones/{id}/agregar-postura/`

Solo propietario o staff, y la postura debe ser visible para el usuario.

```json
{ "postura_id": 4 }
```

### `POST /api/colecciones/{id}/quitar-postura/`

```json
{ "postura_id": 4 }
```

### `POST /api/colecciones/{id}/compartir/`

Mismo formato que compartir postura. Asigna `view_coleccion` y opcionalmente `change_coleccion`.

### `POST /api/colecciones/{id}/revocar/`

Revoca los permisos Guardian del usuario indicado.

### `GET /api/colecciones/compartidas-conmigo/`

Colecciones privadas de otros usuarios con permiso `view_coleccion`.

---

## Favoritos

### `GET /api/favoritos/`

Solo los favoritos del usuario autenticado, con `postura_detalle` embebido.

### `POST /api/favoritos/`

```json
{ "postura": 4 }
```

`400` si la postura ya está en favoritos, no existe o no es visible.

### `POST /api/favoritos/alternar/`

```json
{ "postura_id": 4 }
```

- Si no existe, lo crea → `201` con `{ "favorito": true }`.
- Si existe, lo elimina → `200` con `{ "favorito": false }`.

### `DELETE /api/favoritos/{id}/`

Solo el propietario del favorito.

---

## Usuarios

### `GET /api/usuarios/`

- Staff: todos los usuarios, con filtros `?rol=`, `?activo=`, `?proveedor_auth=` y búsqueda por nombre/correo.
- Usuario normal: solo su propio registro.

### `GET /api/usuarios/{id}/`

Mismas reglas de visibilidad.

---

## Errores

Formato uniforme:

```json
{
  "error": true,
  "codigo": 404,
  "mensaje": "Descripción legible del problema.",
  "detalle": { "campo": ["Texto del error"] }
}
```

Códigos HTTP usados: `400`, `401`, `403`, `404`, `405`, `409`, `429`, `500`.

Límites de throttling por defecto:

| Ámbito | Límite |
| --- | --- |
| Anónimo | 60/min |
| Usuario | 600/min |
| Login/registro | 10/min |
| Google | 20/min |

Configurables con `THROTTLE_ANON`, `THROTTLE_USER`, `THROTTLE_LOGIN`, `THROTTLE_GOOGLE`.

---

## OpenAPI

- `/api/schema/` — YAML OpenAPI 3.
- `/api/docs/` — Swagger UI con autenticación Bearer persistente.
- `/api/redoc/` — Redoc.

Para exportar el esquema:

```powershell
python manage.py spectacular --file schema.yml
```
