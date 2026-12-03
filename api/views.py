from django.conf import settings
from django.db import connection
from django.db.models import Count
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from guardian.shortcuts import get_objects_for_user
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from acordes.models import Acorde, Cancion, Coleccion, Favorito, Instrumento, Postura
from acordes.views import (
    canciones_visibles,
    colecciones_visibles,
    posturas_visibles,
)


class ApiInfoView(APIView):
    """GET /api/ -> información general y mapa de endpoints."""

    permission_classes = [AllowAny]

    @extend_schema(
        summary='Información de la API',
        tags=['Sistema'],
        responses={200: dict},
    )
    def get(self, request):
        return Response(
            {
                'nombre': 'ChordPositions API',
                'version': '1.0.0',
                'descripcion': (
                    'API REST para consultar posturas de acordes en guitarra, '
                    'ukelele y bajo. Incluye JWT, Guardian y Google OAuth.'
                ),
                'autenticacion': {
                    'jwt': 'POST /api/auth/login/ y Authorization: Bearer <token>',
                    'google': 'POST /api/auth/google/ con el credential de Google',
                    'demo_google': 'POST /api/auth/google/demo/ (modo simulado)',
                },
                'recursos': {
                    'autenticacion': '/api/auth/',
                    'instrumentos': '/api/instrumentos/',
                    'acordes': '/api/acordes/',
                    'posturas': '/api/posturas/',
                    'canciones': '/api/canciones/',
                    'colecciones': '/api/colecciones/',
                    'favoritos': '/api/favoritos/',
                    'resumen': '/api/resumen/',
                    'salud': '/api/health/',
                    'documentacion': '/api/docs/',
                },
                'google_modo': settings.GOOGLE_MODO,
            }
        )


class HealthView(APIView):
    """GET /api/health/ -> verificación de vida y base de datos."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary='Health check',
        tags=['Sistema'],
        responses={200: dict},
    )
    def get(self, request):
        try:
            connection.ensure_connection()
            base_datos = 'ok'
            estado = 'ok'
            codigo = status.HTTP_200_OK
        except Exception:  # noqa: BLE001 - health check operativo
            base_datos = 'error'
            estado = 'degradado'
            codigo = status.HTTP_503_SERVICE_UNAVAILABLE

        return Response(
            {
                'status': estado,
                'database': base_datos,
                'servicio': 'chordpositions-api',
                'version': '1.0.0',
                'timestamp': timezone.now().isoformat(),
            },
            status=codigo,
        )


class ResumenView(APIView):
    """GET /api/resumen/ -> métricas para el dashboard."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary='Resumen del dashboard',
        tags=['Sistema'],
        responses={200: dict},
    )
    def get(self, request):
        usuario = request.user
        visibles = posturas_visibles(usuario)
        compartidas = get_objects_for_user(
            usuario,
            ['acordes.view_postura'],
            klass=Postura,
            with_superuser=False,
        ).exclude(propietario=usuario)

        por_dificultad = list(
            visibles.values('dificultad').annotate(total=Count('id')).order_by('dificultad')
        )
        por_instrumento = list(
            visibles.values('instrumento__nombre')
            .annotate(total=Count('id'))
            .order_by('instrumento__nombre')
        )

        return Response(
            {
                'instrumentos': Instrumento.objects.filter(activo=True).count(),
                'acordes': Acorde.objects.filter(activo=True).count(),
                'posturas_publicas': Postura.objects.filter(es_publica=True).count(),
                'posturas_visibles': visibles.count(),
                'canciones': canciones_visibles(usuario).count(),
                'colecciones_visibles': colecciones_visibles(usuario).count(),
                'mis_posturas': Postura.objects.filter(propietario=usuario).count(),
                'mis_colecciones': Coleccion.objects.filter(propietario=usuario).count(),
                'mis_canciones': Cancion.objects.filter(propietario=usuario).count(),
                'mis_favoritos': Favorito.objects.filter(usuario=usuario).count(),
                'compartidas_conmigo': compartidas.count(),
                'por_dificultad': por_dificultad,
                'por_instrumento': por_instrumento,
            }
        )
