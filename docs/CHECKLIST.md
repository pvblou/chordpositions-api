# Checklist de la evaluación y guion de defensa

Evaluación Sumativa N° 4 — 30 % de la nota — Programación Back End.

---

## 1. Cumplimiento de la rúbrica

### 1.1 API REST funcional

- [x] Proyecto Django ejecutable.
- [x] CRUD de posturas, colecciones y canciones.
- [x] Endpoints con nombres y verbos HTTP correctos.
- [x] Paginación, búsqueda, filtros y ordenamiento.
- [x] Respuestas JSON consistentes.
- [x] Manejo uniforme de errores.
- [x] Health check.
- [x] Dashboard web que consume la API.
- [x] Diagramas SVG generados en el servidor.

### 1.2 Django REST Framework

- [x] `ModelViewSet` y `APIView`.
- [x] Serializers con validaciones de dominio.
- [x] Permisos personalizados por rol y por objeto.
- [x] Paginación personalizada.
- [x] Throttling por ámbito.
- [x] Filtros con `django-filter`.
- [x] Documentación OpenAPI con `drf-spectacular`.
- [x] Tests de API con `APITestCase`.

### 1.3 Simple JWT

- [x] Login con access + refresh.
- [x] Refresh con rotación.
- [x] Verify.
- [x] Logout con blacklist.
- [x] Cambio de contraseña invalida tokens.
- [x] Claims personalizados (`email`, `nombre`, `rol`).
- [x] Permisos `IsAuthenticated` en recursos protegidos.
- [x] El dashboard renueva el access token automáticamente.

### 1.4 Django Guardian

- [x] Permisos por objeto en posturas.
- [x] Permisos por objeto en colecciones.
- [x] Permisos por objeto en canciones.
- [x] Compartir con `assign_perm`.
- [x] Revocar con `remove_perm`.
- [x] Listados “compartidos conmigo” con `get_objects_for_user`.
- [x] El propietario recibe `view`, `change` y `delete` al crear.
- [x] `GuardianObjectPermissionBackend` configurado.

### 1.5 Integración externa

- [x] Google OAuth con Google Identity Services.
- [x] Validación de ID token contra Google.
- [x] Verificación de audiencia, emisor, expiración y correo.
- [x] Vinculación con cuentas locales existentes.
- [x] Configuración mediante `GOOGLE_CLIENT_ID`.
- [x] Documentación de configuración de Google Cloud.

### 1.6 Despliegue

- [x] `requirements.txt` con versiones fijas.
- [x] `build.sh` con collectstatic y migrate; seed de demostración opcional.
- [x] `Procfile` con Gunicorn.
- [x] `render.yaml` con web service y PostgreSQL.
- [x] WhiteNoise para estáticos.
- [x] Variables de entorno documentadas.
- [x] Configuración de seguridad para producción.
- [ ] URL pública de Render (completar al desplegar).
- [ ] Repositorio GitHub (completar al publicar).

### 1.7 Documentación

- [x] README con descripción, arquitectura y ejecución.
- [x] Referencia de endpoints (`docs/API.md`).
- [x] Guía de despliegue (`docs/DESPLIEGUE.md`).
- [x] Guía de Google OAuth (`docs/PRUEBA_GOOGLE.md`).
- [x] Swagger y Redoc en línea.
- [x] Configuración de Google documentada.
- [x] Checklist y guion de defensa.

### 1.8 Calidad de código

- [x] Separación en apps (`usuarios`, `acordes`, `api`).
- [x] Modelos con validaciones y constraints.
- [x] Serializers delgados y vistas con lógica de permisos.
- [x] Nombres descriptivos en español consistentes.
- [x] Sin credenciales en el repositorio.
- [x] `.gitignore` completo.
- [x] Seed idempotente.
- [x] 83 tests automatizados.

---

## 2. Comandos de verificación

```powershell
# 1. Configuración
python manage.py check

# 2. Migraciones pendientes
python manage.py makemigrations --check --dry-run

# 3. Pruebas
python manage.py test

# 4. Esquema OpenAPI
python manage.py spectacular --file schema.yml

# 5. Estáticos de producción
python manage.py collectstatic --no-input

# 6. Servidor local
python manage.py runserver
```

Resultado esperado de `check`: `System check identified no issues (0 silenced).`

Resultado esperado de `test`: `Ran 83 tests ... OK`.

---

## 3. Recorrido de demostración (10–12 minutos)

### 3.1 Presentación (1 min)

- Nombre: **ChordPositions API**.
- Problema: un mismo acorde tiene múltiples digitaciones según el instrumento y el nivel.
- Solución: catálogo REST con diagramas, favoritos, colecciones compartidas y canciones.
- Tecnologías: DRF, Simple JWT, Guardian, Google OAuth, Render.

### 3.2 Arquitectura (1 min)

Mostrar el árbol del proyecto y explicar:

- `usuarios`: autenticación y Google.
- `acordes`: dominio y permisos por objeto.
- `api`: infraestructura transversal.
- `docs`: documentación.

### 3.3 Swagger (2 min)

1. Abrir `/api/docs/`.
2. Mostrar los tags: Autenticación, Google OAuth, Posturas, Colecciones, Canciones, Favoritos, Sistema.
3. Ejecutar `POST /api/auth/login/` con tu cuenta de profesor.
4. Presionar **Authorize** y pegar el access token.
5. Ejecutar `GET /api/posturas/` y mostrar la respuesta paginada.

### 3.4 Dashboard (3 min)

1. Abrir `/`.
2. Iniciar sesión con Google como profesor (rol asignado en el admin).
3. Explorar posturas y abrir el detalle de una con cejilla.
4. Crear una postura nueva y ver el diagrama generado.
5. Compartir una postura privada con otro usuario que también use Google.
6. Cerrar sesión e ingresar con ese usuario.
7. Ir a **Compartidos conmigo** y abrir la postura.
8. Agregar a favoritos y a una colección.
9. Crear una canción con progresión `C, G, Am, F`.

### 3.5 Guardian en vivo (2 min)

1. Como profesor, mostrar que la postura privada no aparece para otros.
2. Compartirla y demostrar que ahora sí aparece.
3. Revocar el permiso y demostrar que desaparece.
4. En el admin, abrir **Guardian Object Permissions** y mostrar el registro.

### 3.6 Google OAuth (1 min)

1. Cerrar sesión.
2. Presionar el botón oficial **Continuar con Google**.
3. Elegir tu cuenta de Google real.
4. Mostrar en el admin que el usuario tiene `proveedor_auth=google`.
5. Mencionar que el Client ID se configura con `GOOGLE_CLIENT_ID`.

### 3.7 Cierre (1 min)

- Tests: `python manage.py test` → 83 OK.
- Deploy: URL de Render y health check.
- Aprendizajes: permisos por objeto, JWT, integración externa y despliegue.

---

## 4. Preguntas probables del docente

| Pregunta | Respuesta breve |
| --- | --- |
| ¿Por qué Guardian y no solo roles? | Los roles definen capacidades generales; Guardian permite decidir qué usuario ve qué objeto concreto (postura o colección privada). |
| ¿Cómo se evita que un estudiante cree posturas? | Permiso `PuedeCrearPostura` + validación de rol en `perform_create`; la API responde 403. |
| ¿Qué pasa si el access token expira? | El dashboard usa el refresh token para obtener uno nuevo y reintenta la solicitud. |
| ¿Cómo se invalida una sesión? | Logout envía el refresh a la blacklist de Simple JWT; cambiar contraseña invalida todos los refresh del usuario. |
| ¿Cómo se valida el token de Google? | Se envía a `tokeninfo`, se verifica `aud`, `iss`, `email_verified` y `exp`, y se vincula por `sub` o correo. |
| ¿Cómo se configura Google? | Se crea un Client ID web en Google Cloud, se define `GOOGLE_CLIENT_ID` y se autoriza el origen del frontend. |
| ¿Dónde se generan los diagramas? | En `acordes/diagram.py`; se construye SVG con cuerdas, trastes, dedos, cejilla y nombre. |
| ¿Cómo se despliega? | Render ejecuta `build.sh`, migra PostgreSQL, recolecta estáticos y arranca Gunicorn con WhiteNoise. |
| ¿Qué pasa con los estáticos en producción? | WhiteNoise los sirve comprimidos desde `staticfiles/`, generado por `collectstatic`. |
| ¿Cómo se evita el abuso de la API? | Throttling por anónimo, usuario, login y Google; límites configurables por entorno. |
| ¿Qué pruebas existen? | 83 tests de modelos, autenticación, Google, permisos, CRUD, favoritos, colecciones, canciones y sistema. |
| ¿Cómo se protege la base de datos? | `DATABASE_URL` en variable de entorno, sin credenciales en el repositorio, SSL en PostgreSQL. |

---

## 5. Evidencias sugeridas

- Captura de `/api/docs/` con el token autorizado.
- Captura del dashboard en modo profesor y estudiante.
- Captura de una postura compartida y luego revocada.
- Captura de Guardian Object Permissions en el admin.
- Captura de la consola con `Ran 83 tests ... OK`.
- Captura de Render con estado **Live** y health check `ok`.
- Video corto de 3–5 minutos como respaldo.

---

## 6. Pendientes antes de entregar

- [ ] Crear repositorio en GitHub y subir el código.
- [ ] Desplegar en Render y copiar la URL.
- [ ] Reemplazar `<tu-servicio>` en la documentación si corresponde.
- [ ] Verificar el health check en la URL pública.
- [ ] Confirmar el login con Google y cargar el catálogo real en producción.
- [ ] Adjuntar URL y repositorio en la entrega del curso.
