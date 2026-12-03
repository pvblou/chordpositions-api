# Prueba de Google OAuth

ChordPositions soporta dos modos de Google OAuth. El modo **simulado** permite demostrar la integración sin credenciales; el modo **real** valida un ID token verdadero de Google.

---

## 1. Modo simulado (por defecto)

Configuración:

```text
GOOGLE_MODO=simulado
GOOGLE_DEMO_HABILITADO=True
```

### Desde el dashboard

1. Abrir `/`.
2. Presionar **Continuar con Google**.
3. Elegir **estudiante demo** o **profesor demo**.
4. El backend crea/reutiliza la cuenta y devuelve JWT reales.
5. El dashboard entra como usuario autenticado.

### Desde la API

```bash
curl -X POST http://127.0.0.1:8000/api/auth/google/demo/ \
  -H "Content-Type: application/json" \
  -d '{"tipo":"estudiante"}'
```

Respuesta:

```json
{
  "access": "...",
  "refresh": "...",
  "usuario": {
    "email": "google.estudiante@demo.chordpositions.cl",
    "rol": "estudiante",
    "proveedor_auth": "google",
    "puede_crear_posturas": false
  }
}
```

### Qué demuestra

- Flujo de autenticación externa simulado de extremo a extremo.
- Creación automática de cuentas sin contraseña local.
- Emisión de JWT propios.
- Separación entre `proveedor_auth=local` y `proveedor_auth=google`.

### Cuentas demo

| Tipo | Correo |
| --- | --- |
| Estudiante | `google.estudiante@demo.chordpositions.cl` |
| Profesor | `google.profesor@demo.chordpositions.cl` |

No tienen contraseña utilizable; solo se ingresan por el flujo Google demo.

---

## 2. Modo real

### 2.1 Crear credenciales en Google Cloud

1. Entrar a <https://console.cloud.google.com/>.
2. Crear un proyecto, por ejemplo `chordpositions-eval4`.
3. Ir a **APIs y servicios > Pantalla de consentimiento OAuth**.
   - Tipo: **Externo**.
   - Nombre de la app: `ChordPositions API`.
   - Correo de soporte.
   - Agregar usuarios de prueba (tu correo y el del docente).
4. Ir a **APIs y servicios > Credenciales > Crear credenciales > ID de cliente OAuth**.
   - Tipo: **Aplicación web**.
   - Nombre: `ChordPositions Web`.
   - **Orígenes JavaScript autorizados**:
     - `http://localhost:8000`
     - `http://127.0.0.1:8000`
     - `https://<tu-servicio>.onrender.com`
   - No se necesita URI de redirección para el flujo de ID token.
5. Copiar el **Client ID** (termina en `.apps.googleusercontent.com`).

### 2.2 Configurar el backend

En `.env` local:

```text
GOOGLE_MODO=real
GOOGLE_CLIENT_ID=123456789-abc.apps.googleusercontent.com
GOOGLE_DEMO_HABILITADO=False
```

En Render, agregar las mismas variables y redeploy.

### 2.3 Probar

1. Abrir `/`.
2. El dashboard consulta `/api/auth/google/config/`.
3. Como `modo=real`, carga el script `https://accounts.google.com/gsi/client` y renderiza el botón oficial.
4. Presionar **Continuar con Google** e iniciar sesión con una cuenta de prueba.
5. Google devuelve un `credential` (ID token).
6. El backend lo valida y responde con JWT.

### 2.4 Probar con curl

Obtener un ID token desde el navegador es lo más simple: en la consola de DevTools, luego de iniciar sesión con Google, inspeccionar la respuesta de Google Identity Services. También se puede usar el flujo de Google OAuth Playground.

```bash
curl -X POST http://127.0.0.1:8000/api/auth/google/ \
  -H "Content-Type: application/json" \
  -d '{"credential":"<ID_TOKEN>"}'
```

---

## 3. Validaciones del backend

Archivo: `usuarios/google.py`.

El backend verifica:

| Validación | Error esperado |
| --- | --- |
| `GOOGLE_CLIENT_ID` configurado | `Falta configurar GOOGLE_CLIENT_ID` |
| Respuesta exitosa de Google | `Google rechazó el token` |
| `aud` igual al Client ID | `El token no fue emitido para esta aplicación` |
| `iss` permitido | `El emisor del token no es válido` |
| `email_verified` | `El correo de Google no está verificado` |
| `exp` vigente | `El token de Google está vencido` |
| `sub` y `email` presentes | `El token no contiene la información mínima` |

Si la cuenta local ya existe con el mismo correo, se vincula `google_sub` y se conserva su rol. Si no existe, se crea como `estudiante`.

Nunca se guarda el ID token ni el Client Secret. Solo se persisten `google_sub`, `avatar_url` y `proveedor_auth`.

---

## 4. Solución de problemas

| Problema | Solución |
| --- | --- |
| El botón de Google no aparece | Revisar `GOOGLE_CLIENT_ID`, el origen autorizado y la consola del navegador |
| `origin_mismatch` | Agregar el origen exacto (con `https://` y sin ruta) en Google Cloud |
| `audience mismatch` | El Client ID del backend no coincide con el del frontend |
| `Token has expired` | El ID token dura ~1 hora; volver a iniciar sesión |
| `access_blocked` | Agregar la cuenta como usuario de prueba en la pantalla de consentimiento |
| El modo demo ya no funciona | Es intencional con `GOOGLE_MODO=real`; usar una cuenta Google real |
| Error CORS | El backend y el frontend están en el mismo origen; si se separan, configurar CORS |

---

## 5. Evidencia para la defensa

Se recomienda mostrar:

1. `GET /api/auth/google/config/` en modo simulado y real.
2. Login demo desde el dashboard.
3. Creación de la cuenta Google en el admin (`/admin/usuarios/usuario/`).
4. En modo real: botón oficial de Google y login exitoso.
5. En Swagger: `POST /api/auth/google/` con el esquema de seguridad.
6. Código de `usuarios/google.py` y las validaciones.
