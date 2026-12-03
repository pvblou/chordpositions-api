"""Integración con Google OAuth mediante Google Identity Services.

El frontend obtiene un **ID token** con el botón oficial de Google y lo envía
al backend. El backend lo valida contra el endpoint `tokeninfo` de Google,
comprueba la audiencia (Client ID), el emisor, la vigencia y el correo
verificado. Luego crea o vincula la cuenta local y emite un JWT propio.

No se usa el flujo de código de autorización porque el ID token es suficiente
para autenticar al usuario y evita almacenar un client secret en el frontend.
"""
from datetime import datetime, timezone as dt_timezone

import requests
from django.conf import settings
from django.utils import timezone

from .models import Usuario


class GoogleTokenError(Exception):
    """El token de Google no es válido o no corresponde a este proyecto."""


def verificar_credential(credential: str) -> dict:
    """Valida un ID token de Google y devuelve sus datos principales."""
    if settings.GOOGLE_MODO != 'real':
        raise GoogleTokenError(
            'El modo de Google está en "simulado". Configura GOOGLE_MODO=real '
            'para validar credenciales de Google.'
        )
    if not settings.GOOGLE_CLIENT_ID:
        raise GoogleTokenError(
            'Falta GOOGLE_CLIENT_ID. Configúralo en las variables de entorno.'
        )
    if not credential:
        raise GoogleTokenError('Debes enviar el credential de Google.')

    try:
        respuesta = requests.get(
            settings.GOOGLE_TOKENINFO_URL,
            params={'id_token': credential},
            timeout=10,
        )
    except requests.RequestException as error:
        raise GoogleTokenError(
            'No fue posible contactar a Google. Intenta nuevamente.'
        ) from error

    if respuesta.status_code != 200:
        raise GoogleTokenError('Google rechazó el token entregado.')

    try:
        datos = respuesta.json()
    except ValueError as error:
        raise GoogleTokenError('Google devolvió una respuesta inválida.') from error

    if datos.get('aud') != settings.GOOGLE_CLIENT_ID:
        raise GoogleTokenError('El token no fue emitido para esta aplicación.')
    if datos.get('iss') not in settings.GOOGLE_ISSUERS:
        raise GoogleTokenError('El emisor del token no es Google.')
    if str(datos.get('email_verified', '')).lower() not in ('true', '1'):
        raise GoogleTokenError('El correo de Google no está verificado.')
    if not datos.get('email') or not datos.get('sub'):
        raise GoogleTokenError('El token no contiene correo o identificador.')

    exp = datos.get('exp')
    if exp:
        try:
            vence = datetime.fromtimestamp(int(exp), tz=dt_timezone.utc)
        except (TypeError, ValueError, OSError) as error:
            raise GoogleTokenError('El token tiene una vigencia inválida.') from error
        if vence <= timezone.now():
            raise GoogleTokenError('El token de Google está vencido.')

    return {
        'sub': datos['sub'],
        'email': datos['email'].lower(),
        'nombre': datos.get('name') or datos['email'].split('@')[0],
        'avatar_url': datos.get('picture', ''),
        'email_verificado': True,
    }


def crear_o_actualizar_usuario_google(datos: dict) -> Usuario:
    """Crea o vincula una cuenta local a partir de los datos de Google."""
    usuario = Usuario.objects.filter(google_sub=datos['sub']).first()
    if usuario is None:
        usuario = Usuario.objects.filter(email__iexact=datos['email']).first()

    if usuario is None:
        usuario = Usuario(
            email=datos['email'],
            nombre=datos['nombre'],
            rol=Usuario.Rol.ESTUDIANTE,
            proveedor_auth=Usuario.Proveedor.GOOGLE,
            google_sub=datos['sub'],
            avatar_url=datos.get('avatar_url', ''),
        )
        usuario.set_unusable_password()
        usuario.save()
    else:
        usuario.google_sub = datos['sub']
        usuario.proveedor_auth = Usuario.Proveedor.GOOGLE
        usuario.avatar_url = datos.get('avatar_url') or usuario.avatar_url
        if not usuario.nombre and datos.get('nombre'):
            usuario.nombre = datos['nombre']
        usuario.save(
            update_fields=[
                'google_sub', 'proveedor_auth', 'avatar_url', 'nombre',
            ]
        )

    usuario.ultimo_acceso = timezone.now()
    usuario.save(update_fields=['ultimo_acceso'])
    return usuario


def crear_usuario_demo(tipo: str) -> Usuario:
    """Cuentas fijas para demostrar el flujo de Google sin Client ID.

    Solo se habilitan cuando `GOOGLE_MODO=simulado` y
    `GOOGLE_DEMO_HABILITADO=True`. Nunca crean administradores.
    """
    if tipo == Usuario.Rol.PROFESOR:
        email = 'google.profesor@demo.chordpositions.cl'
        nombre = 'Profesor Google Demo'
        rol = Usuario.Rol.PROFESOR
        sub = 'demo-google-profesor'
    else:
        email = 'google.estudiante@demo.chordpositions.cl'
        nombre = 'Estudiante Google Demo'
        rol = Usuario.Rol.ESTUDIANTE
        sub = 'demo-google-estudiante'

    usuario, creado = Usuario.objects.get_or_create(
        email=email,
        defaults={
            'nombre': nombre,
            'rol': rol,
            'proveedor_auth': Usuario.Proveedor.GOOGLE,
            'google_sub': sub,
        },
    )
    if creado:
        usuario.set_unusable_password()
    cambios = []
    if usuario.rol != rol:
        usuario.rol = rol
        cambios.append('rol')
    if usuario.proveedor_auth != Usuario.Proveedor.GOOGLE:
        usuario.proveedor_auth = Usuario.Proveedor.GOOGLE
        cambios.append('proveedor_auth')
    if usuario.google_sub != sub:
        usuario.google_sub = sub
        cambios.append('google_sub')
    if cambios:
        usuario.save(update_fields=cambios)

    usuario.ultimo_acceso = timezone.now()
    usuario.save(update_fields=['ultimo_acceso'])
    return usuario
