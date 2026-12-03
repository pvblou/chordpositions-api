from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from guardian.shortcuts import assign_perm, get_objects_for_user, remove_perm
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from api.permissions import (
    EsAdmin,
    EsPropietarioFavorito,
    PuedeCrearPostura,
    PuedeGestionarCancion,
    PuedeGestionarColeccion,
    PuedeVerPostura,
)
from usuarios.models import Usuario

from .models import Acorde, Cancion, Coleccion, Favorito, Instrumento, Postura
from .serializers import (
    AcordeSerializer,
    CancionSerializer,
    ColeccionPosturaSerializer,
    ColeccionSerializer,
    CompartirResponseSerializer,
    CompartirSerializer,
    FavoritoSerializer,
    FavoritoToggleSerializer,
    InstrumentoSerializer,
    PosturaSerializer,
)


def _permisos_propietario(usuario, obj, app_label: str):
    modelo = obj._meta.model_name
    for accion in ('view', 'change', 'delete'):
        assign_perm(f'{app_label}.{accion}_{modelo}', usuario, obj)


def posturas_visibles(usuario):
    """Posturas públicas, propias o compartidas explícitamente con el usuario."""
    if usuario.is_staff:
        return Postura.objects.all()
    compartidas = get_objects_for_user(
        usuario,
        ['acordes.view_postura'],
        klass=Postura,
        with_superuser=False,
    ).values_list('pk', flat=True)
    return Postura.objects.filter(
        Q(es_publica=True) | Q(propietario=usuario) | Q(pk__in=compartidas)
    ).distinct()


def colecciones_visibles(usuario):
    if usuario.is_staff:
        return Coleccion.objects.all()
    compartidas = get_objects_for_user(
        usuario,
        ['acordes.view_coleccion'],
        klass=Coleccion,
        with_superuser=False,
    ).values_list('pk', flat=True)
    return Coleccion.objects.filter(
        Q(es_publica=True) | Q(propietario=usuario) | Q(pk__in=compartidas)
    ).distinct()


def canciones_visibles(usuario):
    if usuario.is_staff:
        return Cancion.objects.all()
    compartidas = get_objects_for_user(
        usuario,
        ['acordes.view_cancion'],
        klass=Cancion,
        with_superuser=False,
    ).values_list('pk', flat=True)
    return Cancion.objects.filter(
        Q(es_publica=True) | Q(propietario=usuario) | Q(pk__in=compartidas)
    ).distinct()


class InstrumentoViewSet(viewsets.ModelViewSet):
    """Instrumentos de cuerdas disponibles."""

    queryset = Instrumento.objects.all()
    serializer_class = InstrumentoSerializer
    filterset_fields = ['activo', 'cuerdas']
    search_fields = ['nombre', 'descripcion']
    ordering_fields = ['nombre', 'orden', 'cuerdas']
    ordering = ['orden', 'nombre']

    def get_permissions(self):
        if self.action in ('create', 'update', 'partial_update', 'destroy'):
            return [EsAdmin()]
        return [IsAuthenticated()]


class AcordeViewSet(viewsets.ReadOnlyModelViewSet):
    """Catálogo de acordes y sus posturas."""

    queryset = Acorde.objects.filter(activo=True)
    serializer_class = AcordeSerializer
    filterset_fields = ['calidad', 'fundamental', 'activo']
    search_fields = ['nombre', 'fundamental', 'descripcion']
    ordering_fields = ['nombre', 'fundamental']
    ordering = ['nombre']

    @extend_schema(
        summary='Posturas de un acorde',
        description='Devuelve las posturas visibles del acorde, con filtros opcionales.',
        responses={200: PosturaSerializer(many=True)},
    )
    @action(detail=True, methods=['get'], url_path='posturas')
    def posturas(self, request, pk=None):
        acorde = self.get_object()
        queryset = posturas_visibles(request.user).filter(acorde=acorde)
        instrumento = request.query_params.get('instrumento')
        dificultad = request.query_params.get('dificultad')
        if instrumento:
            queryset = queryset.filter(instrumento_id=instrumento)
        if dificultad:
            queryset = queryset.filter(dificultad=dificultad)
        queryset = queryset.order_by('dificultad', 'nombre')
        pagina = self.paginate_queryset(queryset)
        contexto = {'request': request}
        if pagina is not None:
            serializer = PosturaSerializer(pagina, many=True, context=contexto)
            return self.get_paginated_response(serializer.data)
        return Response(PosturaSerializer(queryset, many=True, context=contexto).data)


class PosturaViewSet(viewsets.ModelViewSet):
    """CRUD de posturas, con visibilidad pública, privada y compartida."""

    serializer_class = PosturaSerializer
    filterset_fields = [
        'acorde', 'instrumento', 'dificultad', 'es_publica', 'propietario',
    ]
    search_fields = ['nombre', 'descripcion', 'acorde__nombre', 'instrumento__nombre']
    ordering_fields = ['creado', 'nombre', 'dificultad', 'acorde__nombre']
    ordering = ['acorde__nombre', 'dificultad', 'nombre']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Postura.objects.none()
        return posturas_visibles(self.request.user).select_related(
            'acorde', 'instrumento', 'propietario'
        )

    def get_permissions(self):
        if self.action == 'create':
            return [IsAuthenticated(), PuedeCrearPostura()]
        return [IsAuthenticated(), PuedeVerPostura()]

    def perform_create(self, serializer):
        postura = serializer.save(propietario=self.request.user)
        _permisos_propietario(self.request.user, postura, 'acordes')

    @extend_schema(
        summary='Compartir una postura',
        description='Concede permiso de lectura (y opcionalmente edición) a otro usuario.',
        request=CompartirSerializer,
        responses={200: CompartirResponseSerializer},
    )
    @action(detail=True, methods=['post'])
    def compartir(self, request, pk=None):
        postura = self.get_object()
        if not (request.user.is_staff or postura.propietario_id == request.user.id):
            raise PermissionDenied('Solo el propietario puede compartir esta postura.')
        serializer = CompartirSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        destino = get_object_or_404(
            Usuario, email__iexact=serializer.validated_data['email']
        )
        if destino.pk == request.user.pk:
            raise ValidationError({'email': 'No puedes compartir una postura contigo mismo.'})
        if not destino.activo:
            raise ValidationError({'email': 'La cuenta destino está inactiva.'})

        permisos = ['view_postura']
        assign_perm('acordes.view_postura', destino, postura)
        if serializer.validated_data.get('puede_editar'):
            assign_perm('acordes.change_postura', destino, postura)
            permisos.append('change_postura')
        return Response(
            {
                'mensaje': f'Postura compartida con {destino.nombre}.',
                'usuario': {
                    'id': destino.pk,
                    'nombre': destino.nombre,
                    'rol': destino.rol,
                },
                'permisos': permisos,
            }
        )

    @extend_schema(
        summary='Revocar acceso a una postura',
        request=CompartirSerializer,
    )
    @action(detail=True, methods=['post'])
    def revocar(self, request, pk=None):
        postura = self.get_object()
        if not (request.user.is_staff or postura.propietario_id == request.user.id):
            raise PermissionDenied('Solo el propietario puede revocar el acceso.')
        serializer = CompartirSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        destino = get_object_or_404(
            Usuario, email__iexact=serializer.validated_data['email']
        )
        remove_perm('acordes.view_postura', destino, postura)
        remove_perm('acordes.change_postura', destino, postura)
        return Response(
            {'mensaje': f'Acceso revocado a {destino.nombre}.'},
            status=status.HTTP_200_OK,
        )

    @extend_schema(summary='Mis posturas', responses={200: PosturaSerializer(many=True)})
    @action(detail=False, methods=['get'], url_path='mias')
    def mias(self, request):
        queryset = self.get_queryset().filter(propietario=request.user)
        pagina = self.paginate_queryset(queryset)
        contexto = {'request': request}
        if pagina is not None:
            return self.get_paginated_response(
                PosturaSerializer(pagina, many=True, context=contexto).data
            )
        return Response(PosturaSerializer(queryset, many=True, context=contexto).data)

    @extend_schema(
        summary='Posturas compartidas conmigo',
        responses={200: PosturaSerializer(many=True)},
    )
    @action(detail=False, methods=['get'], url_path='compartidos-conmigo')
    def compartidos_conmigo(self, request):
        ids = get_objects_for_user(
            request.user,
            ['acordes.view_postura'],
            klass=Postura,
            with_superuser=False,
        ).values_list('pk', flat=True)
        queryset = self.get_queryset().filter(pk__in=ids).exclude(
            propietario=request.user
        )
        pagina = self.paginate_queryset(queryset)
        contexto = {'request': request}
        if pagina is not None:
            return self.get_paginated_response(
                PosturaSerializer(pagina, many=True, context=contexto).data
            )
        return Response(PosturaSerializer(queryset, many=True, context=contexto).data)

    @extend_schema(
        summary='Diagrama SVG de una postura',
        description='Devuelve el diagrama como imagen SVG lista para mostrar.',
    )
    @action(detail=True, methods=['get'])
    def diagrama(self, request, pk=None):
        postura = self.get_object()
        return HttpResponse(postura.diagrama_svg, content_type='image/svg+xml')


class CancionViewSet(viewsets.ModelViewSet):
    """Canciones con progresiones de acordes."""

    serializer_class = CancionSerializer
    filterset_fields = ['genero', 'tonalidad', 'es_publica']
    search_fields = ['titulo', 'artista', 'genero', 'descripcion']
    ordering_fields = ['titulo', 'artista', 'creado']
    ordering = ['titulo']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Cancion.objects.none()
        return canciones_visibles(self.request.user).select_related('propietario')

    def get_permissions(self):
        if self.action == 'create':
            return [IsAuthenticated()]
        return [IsAuthenticated(), PuedeGestionarCancion()]

    def perform_create(self, serializer):
        cancion = serializer.save(propietario=self.request.user)
        _permisos_propietario(self.request.user, cancion, 'acordes')

    @extend_schema(summary='Mis canciones', responses={200: CancionSerializer(many=True)})
    @action(detail=False, methods=['get'], url_path='mias')
    def mias(self, request):
        queryset = self.get_queryset().filter(propietario=request.user)
        pagina = self.paginate_queryset(queryset)
        contexto = {'request': request}
        if pagina is not None:
            return self.get_paginated_response(
                CancionSerializer(pagina, many=True, context=contexto).data
            )
        return Response(CancionSerializer(queryset, many=True, context=contexto).data)


class ColeccionViewSet(viewsets.ModelViewSet):
    """Colecciones de posturas, públicas o compartidas con Guardian."""

    serializer_class = ColeccionSerializer
    filterset_fields = ['es_publica']
    search_fields = ['nombre', 'descripcion']
    ordering_fields = ['nombre', 'creada', 'actualizada']
    ordering = ['nombre']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Coleccion.objects.none()
        return colecciones_visibles(self.request.user).select_related(
            'propietario'
        ).prefetch_related('posturas__acorde', 'posturas__instrumento')

    def get_permissions(self):
        if self.action == 'create':
            return [IsAuthenticated()]
        return [IsAuthenticated(), PuedeGestionarColeccion()]

    def perform_create(self, serializer):
        coleccion = serializer.save(propietario=self.request.user)
        _permisos_propietario(self.request.user, coleccion, 'acordes')

    @extend_schema(
        summary='Compartir una colección',
        request=CompartirSerializer,
        responses={200: CompartirResponseSerializer},
    )
    @action(detail=True, methods=['post'])
    def compartir(self, request, pk=None):
        coleccion = self.get_object()
        if not (request.user.is_staff or coleccion.propietario_id == request.user.id):
            raise PermissionDenied('Solo el propietario puede compartir esta colección.')
        serializer = CompartirSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        destino = get_object_or_404(
            Usuario, email__iexact=serializer.validated_data['email']
        )
        if destino.pk == request.user.pk:
            raise ValidationError({'email': 'No puedes compartir una colección contigo mismo.'})
        assign_perm('acordes.view_coleccion', destino, coleccion)
        permisos = ['view_coleccion']
        if serializer.validated_data.get('puede_editar'):
            assign_perm('acordes.change_coleccion', destino, coleccion)
            permisos.append('change_coleccion')
        return Response(
            {
                'mensaje': f'Colección compartida con {destino.nombre}.',
                'usuario': {
                    'id': destino.pk,
                    'nombre': destino.nombre,
                    'rol': destino.rol,
                },
                'permisos': permisos,
            }
        )

    @extend_schema(
        summary='Revocar acceso a una colección',
        request=CompartirSerializer,
    )
    @action(detail=True, methods=['post'])
    def revocar(self, request, pk=None):
        coleccion = self.get_object()
        if not (request.user.is_staff or coleccion.propietario_id == request.user.id):
            raise PermissionDenied('Solo el propietario puede revocar el acceso.')
        serializer = CompartirSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        destino = get_object_or_404(
            Usuario, email__iexact=serializer.validated_data['email']
        )
        remove_perm('acordes.view_coleccion', destino, coleccion)
        remove_perm('acordes.change_coleccion', destino, coleccion)
        return Response({'mensaje': f'Acceso revocado a {destino.nombre}.'})

    @extend_schema(
        summary='Colecciones compartidas conmigo',
        responses={200: ColeccionSerializer(many=True)},
    )
    @action(detail=False, methods=['get'], url_path='compartidas-conmigo')
    def compartidas_conmigo(self, request):
        ids = get_objects_for_user(
            request.user,
            ['acordes.view_coleccion'],
            klass=Coleccion,
            with_superuser=False,
        ).values_list('pk', flat=True)
        queryset = self.get_queryset().filter(pk__in=ids).exclude(
            propietario=request.user
        )
        pagina = self.paginate_queryset(queryset)
        contexto = {'request': request}
        if pagina is not None:
            return self.get_paginated_response(
                ColeccionSerializer(pagina, many=True, context=contexto).data
            )
        return Response(ColeccionSerializer(queryset, many=True, context=contexto).data)

    @extend_schema(
        summary='Agregar una postura a la colección',
        request=ColeccionPosturaSerializer,
        responses={200: ColeccionSerializer},
    )
    @action(detail=True, methods=['post'], url_path='agregar-postura')
    def agregar_postura(self, request, pk=None):
        coleccion = self.get_object()
        serializer = ColeccionPosturaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        postura = get_object_or_404(
            posturas_visibles(request.user), pk=serializer.validated_data['postura_id']
        )
        coleccion.posturas.add(postura)
        return Response(
            ColeccionSerializer(coleccion, context={'request': request}).data
        )

    @extend_schema(
        summary='Quitar una postura de la colección',
        request=ColeccionPosturaSerializer,
        responses={200: ColeccionSerializer},
    )
    @action(detail=True, methods=['post'], url_path='quitar-postura')
    def quitar_postura(self, request, pk=None):
        coleccion = self.get_object()
        serializer = ColeccionPosturaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        coleccion.posturas.remove(serializer.validated_data['postura_id'])
        return Response(
            ColeccionSerializer(coleccion, context={'request': request}).data
        )


class FavoritoViewSet(viewsets.ModelViewSet):
    """Favoritos del usuario autenticado."""

    serializer_class = FavoritoSerializer
    permission_classes = [IsAuthenticated, EsPropietarioFavorito]
    filterset_fields = ['postura']
    ordering = ['-creado']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Favorito.objects.none()
        return Favorito.objects.filter(usuario=self.request.user).select_related(
            'postura__acorde', 'postura__instrumento'
        )

    def perform_create(self, serializer):
        serializer.save(usuario=self.request.user)

    @extend_schema(
        summary='Alternar favorito',
        description='Si la postura no está en favoritos la agrega; si ya está, la quita.',
        request=FavoritoToggleSerializer,
    )
    @action(detail=False, methods=['post'])
    def alternar(self, request):
        serializer = FavoritoToggleSerializer(
            data=request.data, context={'request': request}
        )
        serializer.is_valid(raise_exception=True)
        postura = Postura.objects.get(pk=serializer.validated_data['postura_id'])
        favorito, creado = Favorito.objects.get_or_create(
            usuario=request.user, postura=postura
        )
        if not creado:
            favorito.delete()
            return Response({'favorito': False, 'postura_id': postura.pk})
        return Response(
            {
                'favorito': True,
                'postura_id': postura.pk,
                'detalle': FavoritoSerializer(
                    favorito, context={'request': request}
                ).data,
            },
            status=status.HTTP_201_CREATED,
        )
