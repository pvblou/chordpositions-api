# Prueba de Google OAuth

ChordPositions usa **Google Identity Services** con un ID token. El frontend obtiene el token y el backend lo valida contra Google antes de emitir los JWT propios.

---

## 1. Crear credenciales en Google Cloud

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

---

## 2. Configurar el backend

En `.env` local:

```text
GOOGLE_CLIENT_ID=123456789-abc.apps.googleusercontent.com
```

En Render, agregar la misma variable y redeploy.

Para comprobar que el backend la leyó:

```bash
curl http://127.0.0.1:8000/api/auth/google/config/
```

Respuesta esperada:

```json
{
  "habilitado": true,
  "client_id": "123456789-abc.apps.googleusercontent.com",
  "script_url": "https://accounts.google.com/gsi/client",
  "autenticacion": "ID token de Google Identity Services"
}
```

Si `habilitado` es `false`, falta `GOOGLE_CLIENT_ID` o el servidor no se reinició.

---

## 3. Probar desde el dashboard

1. Abrir `/`.
2. El dashboard consulta `/api/auth/google/config/`.
3. Si Google está configurado, carga el script `https://accounts.google.com/gsi/client` y renderiza el botón oficial.
4. Presionar **Continuar con Google** e iniciar sesión con una cuenta de prueba.
5. Google devuelve un `credential` (ID token).
6. El backend lo valida y responde con JWT.

La primera vez, la cuenta se crea con rol **estudiante**. Si necesitas que sea profesor o administrador, cambia el rol desde `/admin/usuarios/usuario/` o con:

```powershell
python manage.py shell -c "from usuarios.models import Usuario; u=Usuario.objects.get(email='tu@gmail.com'); u.rol='profesor'; u.save()"
```

Si la cuenta local ya existía con ese correo, Google se vincula y **conserva el rol**.

---

## 4. Probar con curl

Obtener un ID token desde el navegador es lo más simple: en la consola de DevTools, luego de iniciar sesión con Google, inspeccionar la respuesta de Google Identity Services. También se puede usar el flujo de Google OAuth Playground.

```bash
curl -X POST http://127.0.0.1:8000/api/auth/google/ \
  -H "Content-Type: application/json" \
  -d '{"credential":"<ID_TOKEN>"}'
```

---

## 5. Validaciones del backend

Archivo: `usuarios/google.py`.

El backend verifica:

| Validación | Error esperado |
| --- | --- |
| `GOOGLE_CLIENT_ID` configurado | `Falta GOOGLE_CLIENT_ID` |
| Respuesta exitosa de Google | `Google rechazó el token` |
| `aud` igual al Client ID | `El token no fue emitido para esta aplicación` |
| `iss` permitido | `El emisor del token no es Google` |
| `email_verified` | `El correo de Google no está verificado` |
| `exp` vigente | `El token de Google está vencido` |
| `sub` y `email` presentes | `El token no contiene correo o identificador` |

Si la cuenta local ya existe con el mismo correo, se vincula `google_sub` y se conserva su rol. Si no existe, se crea como `estudiante`.

Nunca se guarda el ID token ni el Client Secret. Solo se persisten `google_sub`, `avatar_url` y `proveedor_auth`.

---

## 6. Solución de problemas

| Problema | Solución |
| --- | --- |
| El botón de Google no aparece | Revisar `GOOGLE_CLIENT_ID`, el origen autorizado y la consola del navegador |
| La ventana de Google queda en blanco | El servidor debe responder `Cross-Origin-Opener-Policy: same-origin-allow-popups` |
| `origin_mismatch` | Agregar el origen exacto (con `https://` y sin ruta) en Google Cloud |
| `audience mismatch` | El Client ID del backend no coincide con el del frontend |
| `Token has expired` | El ID token dura ~1 hora; volver a iniciar sesión |
| `access_blocked` | Agregar la cuenta como usuario de prueba en la pantalla de consentimiento |
| Error CORS | El backend y el frontend están en el mismo origen; si se separan, configurar CORS |

---

## 7. Evidencia para la defensa

Se recomienda mostrar:

1. `GET /api/auth/google/config/` con `habilitado: true`.
2. Botón oficial de Google en el dashboard.
3. Login exitoso con una cuenta Google real.
4. Creación de la cuenta Google en el admin (`/admin/usuarios/usuario/`).
5. En Swagger: `POST /api/auth/google/` con el esquema de seguridad.
6. Código de `usuarios/google.py` y las validaciones.
