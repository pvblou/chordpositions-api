"""Manejo uniforme de errores para toda la API.

Formato:

    {
      "error": true,
      "codigo": 400,
      "mensaje": "Descripción legible",
      "detalle": {...}
    }
"""
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import ProtectedError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import exception_handler


def _primer_mensaje(detalle) -> str:
    if isinstance(detalle, str):
        return detalle
    if isinstance(detalle, dict):
        for clave, valor in detalle.items():
            mensaje = _primer_mensaje(valor)
            if mensaje:
                if clave in ('detail', 'non_field_errors', 'error'):
                    return mensaje
                return f'{clave}: {mensaje}'
    if isinstance(detalle, (list, tuple)) and detalle:
        return _primer_mensaje(detalle[0])
    return 'La solicitud no pudo procesarse.'


def manejar_excepciones(exc, context):
    if isinstance(exc, DjangoValidationError):
        detalle = getattr(exc, 'message_dict', None) or list(exc.messages)
        return Response(
            {
                'error': True,
                'codigo': status.HTTP_400_BAD_REQUEST,
                'mensaje': _primer_mensaje(detalle),
                'detalle': detalle,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    if isinstance(exc, Http404):
        return Response(
            {
                'error': True,
                'codigo': status.HTTP_404_NOT_FOUND,
                'mensaje': 'El recurso solicitado no existe.',
                'detalle': None,
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    if isinstance(exc, ProtectedError):
        return Response(
            {
                'error': True,
                'codigo': status.HTTP_409_CONFLICT,
                'mensaje': (
                    'No se puede eliminar el recurso porque tiene elementos '
                    'relacionados.'
                ),
                'detalle': None,
            },
            status=status.HTTP_409_CONFLICT,
        )

    respuesta = exception_handler(exc, context)
    if respuesta is None:
        return None

    if isinstance(exc, PermissionDenied):
        mensaje = 'No tienes permisos para realizar esta acción.'
    else:
        mensaje = _primer_mensaje(respuesta.data)

    respuesta.data = {
        'error': True,
        'codigo': respuesta.status_code,
        'mensaje': mensaje,
        'detalle': respuesta.data,
    }
    return respuesta
