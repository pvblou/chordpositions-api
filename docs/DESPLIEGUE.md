# Despliegue en Render

Guía para publicar ChordPositions API en Render con PostgreSQL.

> El repositorio ya incluye `render.yaml`, `build.sh` y `Procfile`. Si usas el Blueprint, Render crea el servicio web y la base de datos automáticamente.

---

## 1. Preparar el repositorio en GitHub

Desde la carpeta del proyecto:

```powershell
git init
git add .
git commit -m "Evaluación N° 4: ChordPositions API"
git branch -M main
git remote add origin https://github.com/<tu-usuario>/chordpositions-api.git
git push -u origin main
```

Antes de subir, verifica que **no** se incluya:

- `.env` (solo se versiona `.env.example`)
- `db.sqlite3`
- `staticfiles/`
- `schema.yml` generado
- `__pycache__/`

El `.gitignore` ya los excluye.

### Permiso del build script

En Linux/macOS:

```bash
chmod +x build.sh
git add build.sh
git commit -m "chmod build.sh"
git push
```

En Windows, Git suele conservar el permiso si se ejecuta `git update-index --chmod=+x build.sh`. Si Render indica `Permission denied`, cambia el Build Command a:

```bash
bash build.sh
```

---

## 2. Despliegue con Blueprint (recomendado)

1. Ingresa a <https://dashboard.render.com/>.
2. **New > Blueprint**.
3. Conecta GitHub y selecciona el repositorio.
4. Render detecta `render.yaml` y muestra:
   - Web Service `chordpositions-api`.
   - PostgreSQL `chordpositions-db`.
5. Presiona **Apply**.
6. Espera el build. El script ejecuta:
   - `pip install -r requirements.txt`
   - `python manage.py collectstatic --no-input`
   - `python manage.py migrate --no-input`
   - `python manage.py seed_demo --email <SEED_OWNER_EMAIL>` (por `SEED_DEMO=True`)
7. Cuando el estado sea **Live**, abre la URL `https://<servicio>.onrender.com/`.

### Variables generadas

`render.yaml` configura:

| Variable | Valor |
| --- | --- |
| `PYTHON_VERSION` | `3.12.8` |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_SECRET_KEY` | Generada por Render |
| `DJANGO_ALLOWED_HOSTS` | `.onrender.com` |
| `SEED_DEMO` | `True` |
| `SEED_OWNER_EMAIL` | Se define en Render (correo dueño del catálogo) |
| `GOOGLE_CLIENT_ID` | Se define en Render |
| `DATABASE_URL` | Conexión a PostgreSQL |

---

## 3. Despliegue manual (alternativa)

Si prefieres no usar Blueprint:

### 3.1 Crear PostgreSQL

1. **New > PostgreSQL**.
2. Nombre: `chordpositions-db`.
3. Plan: Free.
4. Copia la **Internal Database URL**.

### 3.2 Crear Web Service

1. **New > Web Service**.
2. Conecta el repositorio.
3. Configuración:

| Campo | Valor |
| --- | --- |
| Runtime | Python 3 |
| Build Command | `bash build.sh` |
| Start Command | `gunicorn chordpositions.wsgi:application` |
| Health Check Path | `/api/health/` |

### 3.3 Variables de entorno

En **Environment** agrega:

```text
PYTHON_VERSION=3.12.8
DJANGO_DEBUG=False
DJANGO_SECRET_KEY=<valor largo y aleatorio>
DJANGO_ALLOWED_HOSTS=.onrender.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://<tu-servicio>.onrender.com
DATABASE_URL=<Internal Database URL>
SEED_DEMO=True
SEED_OWNER_EMAIL=tu@correo.cl
GOOGLE_CLIENT_ID=<client-id>.apps.googleusercontent.com
```

Genera una clave segura:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

> `DJANGO_CSRF_TRUSTED_ORIGINS` debe incluir el esquema `https://`. Si usas un dominio propio, agrégalo también.

---

## 4. Verificación posterior al deploy

### Health check

```bash
curl https://<tu-servicio>.onrender.com/api/health/
```

Esperado:

```json
{ "status": "ok", "database": "ok", "servicio": "chordpositions-api", "version": "1.0.0" }
```

### Documentación

- <https://<tu-servicio>.onrender.com/api/docs/>
- <https://<tu-servicio>.onrender.com/api/redoc/>

### Login JWT

Con una cuenta registrada en el dashboard:

```bash
curl -X POST https://<tu-servicio>.onrender.com/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email":"usuario@ejemplo.cl","password":"TuClave123!"}'
```

También puedes entrar con Google si configuraste `GOOGLE_CLIENT_ID`.

### Catálogo de ejemplo

Si `SEED_DEMO=True` y `SEED_OWNER_EMAIL` está definido, el build deja cargados:

- 4 instrumentos
- 26 acordes
- 30 posturas
- 5 canciones
- 3 colecciones
- Permisos Guardian de ejemplo

Si decides no sembrar en producción, usa `SEED_DEMO=False` y crea el superusuario manualmente desde la Shell de Render:

```bash
python manage.py createsuperuser
```

---

## 5. Google OAuth en producción

1. Crear un proyecto en <https://console.cloud.google.com/>.
2. Configurar la pantalla de consentimiento (tipo externo, usuarios de prueba).
3. Crear credenciales **OAuth Client ID > Aplicación web**.
4. En **Authorized JavaScript origins** agregar:

```text
http://localhost:8000
https://<tu-servicio>.onrender.com
```

5. En variables de Render:

```text
GOOGLE_CLIENT_ID=<client-id>.apps.googleusercontent.com
```

6. Redeploy.

El backend valida el ID token contra Google, por lo que no se necesita Client Secret. La primera cuenta que ingrese se crea con rol estudiante; puedes cambiar el rol desde `/admin/`. Instrucciones detalladas en [`PRUEBA_GOOGLE.md`](PRUEBA_GOOGLE.md).

---

## 6. Problemas frecuentes

| Síntoma | Causa probable | Solución |
| --- | --- | --- |
| `DisallowedHost` | Host no permitido | Agregar dominio a `DJANGO_ALLOWED_HOSTS` |
| `CSRF verification failed` en admin | Origen no confiable | Agregar URL a `DJANGO_CSRF_TRUSTED_ORIGINS` |
| `collectstatic` falla por manifiesto | Archivo estático faltante | Ejecutar `collectstatic` local y revisar rutas |
| `Permission denied: ./build.sh` | Falta permiso de ejecución | Build Command `bash build.sh` o `chmod +x` |
| `connection refused` a PostgreSQL | `DATABASE_URL` incorrecta | Usar la Internal Database URL |
| Error SSL con PostgreSQL | Configuración antigua | `psycopg[binary]` ya incluye SSL |
| `no such table` | Migraciones no ejecutadas | Verificar que `build.sh` corra `migrate` |
| 429 en login | Throttling | Esperar un minuto o ajustar `THROTTLE_LOGIN` |
| Google responde `audience mismatch` | Client ID distinto | Revisar `GOOGLE_CLIENT_ID` y el origen autorizado |
| El admin no carga estilos | `DEBUG=False` y sin `collectstatic` | Ejecutar `collectstatic` en build |

### Ver logs

Render Dashboard > servicio > **Logs**. Allí aparecen migraciones, errores de Gunicorn y peticiones.

### Reiniciar

**Manual Deploy > Deploy latest commit** o **Restart Service**.

---

## 7. Actualizaciones

Cada `git push` a `main` dispara un nuevo deploy (si está activado **Auto-Deploy**).

```powershell
git add .
git commit -m "Mejora: ..."
git push
```

Si agregas campos o modelos:

```bash
python manage.py makemigrations
python manage.py migrate
```

El build de Render ejecutará las migraciones automáticamente.

---

## 8. Checklist de entrega

- [ ] Repositorio público o accesible para el docente.
- [ ] URL de Render operativa.
- [ ] `/api/health/` responde `ok`.
- [ ] `/api/docs/` carga Swagger.
- [ ] Login con correo/contraseña funciona.
- [ ] Catálogo de ejemplo visible en el dashboard.
- [ ] Login con Google funciona.
- [ ] README y documentación actualizados.
- [ ] Variables sensibles fuera del repositorio.
- [ ] Capturas o video de respaldo (opcional).
