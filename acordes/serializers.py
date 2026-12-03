from django.db import IntegrityError
from rest_framework import serializers

from usuarios.models import Usuario
from usuarios.serializers import UsuarioPublicoSerializer

from .models import Acorde, Cancion, Coleccion, Favorito, Instrumento, Postura


class InstrumentoSerializer(serializers.ModelSerializer):
    afinacion_texto = serializers.CharField(read_only=True)
    total_posturas = serializers.SerializerMethodField()

    class Meta:
        model = Instrumento
        fields = [
            'id', 'nombre', 'slug', 'descripcion', 'cuerdas', 'afinacion',
            'afinacion_texto', 'icono', 'activo', 'orden', 'total_posturas',
        ]
        read_only_fields = ['id', 'slug', 'afinacion_texto', 'total_posturas']

    def get_total_posturas(self, obj) -> int:
        return obj.posturas.count()


class AcordeSerializer(serializers.ModelSerializer):
    total_posturas = serializers.SerializerMethodField()
    calidad_display = serializers.CharField(
        source='get_calidad_display', read_only=True
    )

    class Meta:
        model = Acorde
        fields = [
            'id', 'nombre', 'slug', 'fundamental', 'calidad',
            'calidad_display', 'formula', 'descripcion', 'activo',
            'total_posturas',
        ]
        read_only_fields = ['id', 'slug', 'calidad_display', 'total_posturas']

    def get_total_posturas(self, obj) -> int:
        return obj.posturas.count()


class PosturaSerializer(serializers.ModelSerializer):
    acorde_nombre = serializers.CharField(source='acorde.nombre', read_only=True)
    acorde_slug = serializers.CharField(source='acorde.slug', read_only=True)
    instrumento_nombre = serializers.CharField(
        source='instrumento.nombre', read_only=True
    )
    instrumento_cuerdas = serializers.IntegerField(
        source='instrumento.cuerdas', read_only=True
    )
    dificultad_display = serializers.CharField(
        source='get_dificultad_display', read_only=True
    )
    propietario_nombre = serializers.CharField(
        source='propietario.nombre', read_only=True
    )
    diagrama_svg = serializers.CharField(read_only=True)
    es_favorita = serializers.SerializerMethodField()
    puede_editar = serializers.SerializerMethodField()

    class Meta:
        model = Postura
        fields = [
            'id', 'acorde', 'acorde_nombre', 'acorde_slug', 'instrumento',
            'instrumento_nombre', 'instrumento_cuerdas', 'nombre',
            'descripcion', 'dificultad', 'dificultad_display', 'trastes',
            'dedos', 'cejilla', 'cejilla_desde', 'cejilla_hasta', 'posicion',
            'es_publica', 'propietario', 'propietario_nombre', 'diagrama_svg',
            'es_favorita', 'puede_editar', 'creado', 'actualizado',
        ]
        read_only_fields = [
            'id', 'propietario', 'propietario_nombre', 'diagrama_svg',
            'es_favorita', 'puede_editar', 'creado', 'actualizado',
            'acorde_nombre', 'acorde_slug', 'instrumento_nombre',
            'instrumento_cuerdas', 'dificultad_display',
        ]

    def validate_trastes(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError('Debe ser una lista de números.')
        return value

    def validate_dedos(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError('Debe ser una lista de números.')
        return value

    def validate(self, attrs):
        acorde = attrs.get('acorde') or getattr(self.instance, 'acorde', None)
        instrumento = attrs.get('instrumento') or getattr(
            self.instance, 'instrumento', None
        )
        trastes = attrs.get('trastes', getattr(self.instance, 'trastes', []))
        dedos = attrs.get('dedos', getattr(self.instance, 'dedos', []))

        if instrumento:
            cuerdas = instrumento.cuerdas
            if len(trastes) != cuerdas:
                raise serializers.ValidationError(
                    {'trastes': f'Debes indicar {cuerdas} valores, uno por cuerda.'}
                )
            if len(dedos) != cuerdas:
                raise serializers.ValidationError(
                    {'dedos': f'Debes indicar {cuerdas} valores, uno por cuerda.'}
                )
        if not acorde:
            raise serializers.ValidationError({'acorde': 'El acorde es obligatorio.'})
        if not instrumento:
            raise serializers.ValidationError(
                {'instrumento': 'El instrumento es obligatorio.'}
            )
        return attrs

    def get_es_favorita(self, obj) -> bool:
        request = self.context.get('request')
        if not request or not request.user or not request.user.is_authenticated:
            return False
        return obj.favoritos.filter(usuario=request.user).exists()

    def get_puede_editar(self, obj) -> bool:
        request = self.context.get('request')
        if not request or not request.user or not request.user.is_authenticated:
            return False
        return bool(request.user.is_staff or obj.propietario_id == request.user.id)


class PosturaResumenSerializer(serializers.ModelSerializer):
    acorde_nombre = serializers.CharField(source='acorde.nombre', read_only=True)
    instrumento_nombre = serializers.CharField(
        source='instrumento.nombre', read_only=True
    )
    dificultad_display = serializers.CharField(
        source='get_dificultad_display', read_only=True
    )
    propietario_nombre = serializers.CharField(
        source='propietario.nombre', read_only=True
    )
    diagrama_svg = serializers.CharField(read_only=True)

    class Meta:
        model = Postura
        fields = [
            'id', 'acorde', 'acorde_nombre', 'instrumento', 'instrumento_nombre',
            'nombre', 'dificultad', 'dificultad_display', 'es_publica',
            'propietario_nombre', 'diagrama_svg',
        ]


class CancionSerializer(serializers.ModelSerializer):
    propietario_nombre = serializers.CharField(
        source='propietario.nombre', read_only=True
    )
    puede_editar = serializers.SerializerMethodField()

    class Meta:
        model = Cancion
        fields = [
            'id', 'titulo', 'artista', 'genero', 'tonalidad', 'bpm',
            'progresion', 'descripcion', 'es_publica', 'propietario',
            'propietario_nombre', 'puede_editar', 'creado', 'actualizado',
        ]
        read_only_fields = [
            'id', 'propietario', 'propietario_nombre', 'puede_editar',
            'creado', 'actualizado',
        ]

    def get_puede_editar(self, obj) -> bool:
        request = self.context.get('request')
        if not request or not request.user or not request.user.is_authenticated:
            return False
        return bool(request.user.is_staff or obj.propietario_id == request.user.id)


class ColeccionSerializer(serializers.ModelSerializer):
    propietario_nombre = serializers.CharField(
        source='propietario.nombre', read_only=True
    )
    posturas = PosturaResumenSerializer(many=True, read_only=True)
    total_posturas = serializers.IntegerField(read_only=True)
    puede_editar = serializers.SerializerMethodField()

    class Meta:
        model = Coleccion
        fields = [
            'id', 'nombre', 'descripcion', 'propietario', 'propietario_nombre',
            'es_publica', 'posturas', 'total_posturas', 'puede_editar',
            'creada', 'actualizada',
        ]
        read_only_fields = [
            'id', 'propietario', 'propietario_nombre', 'posturas',
            'total_posturas', 'puede_editar', 'creada', 'actualizada',
        ]

    def get_puede_editar(self, obj) -> bool:
        request = self.context.get('request')
        if not request or not request.user or not request.user.is_authenticated:
            return False
        return bool(request.user.is_staff or obj.propietario_id == request.user.id)

    def validate_nombre(self, value):
        request = self.context.get('request')
        if not request or not request.user:
            return value
        queryset = Coleccion.objects.filter(
            propietario=request.user, nombre__iexact=value
        )
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError(
                'Ya tienes una colección con ese nombre.'
            )
        return value


class FavoritoSerializer(serializers.ModelSerializer):
    postura_detalle = PosturaResumenSerializer(source='postura', read_only=True)
    usuario = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Favorito
        fields = ['id', 'usuario', 'postura', 'postura_detalle', 'creado']
        read_only_fields = ['id', 'usuario', 'postura_detalle', 'creado']

    def validate_postura(self, value):
        request = self.context.get('request')
        usuario = request.user if request else None
        if usuario and not (
            value.es_publica
            or value.propietario_id == usuario.id
            or usuario.has_perm('acordes.view_postura', value)
        ):
            raise serializers.ValidationError(
                'No tienes acceso a esa postura.'
            )
        return value

    def create(self, validated_data):
        try:
            return Favorito.objects.create(**validated_data)
        except IntegrityError as error:
            raise serializers.ValidationError(
                {'postura': 'Esta postura ya está en tus favoritos.'}
            ) from error


class CompartirSerializer(serializers.Serializer):
    email = serializers.EmailField(help_text='Correo del usuario destino.')
    puede_editar = serializers.BooleanField(
        default=False,
        help_text='También concede permiso de edición (solo el propietario).',
    )

    def validate_email(self, value):
        if not Usuario.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                'No existe un usuario con ese correo.'
            )
        return value.lower()


class ColeccionPosturaSerializer(serializers.Serializer):
    postura_id = serializers.IntegerField(min_value=1)

    def validate_postura_id(self, value):
        if not Postura.objects.filter(pk=value).exists():
            raise serializers.ValidationError('La postura no existe.')
        return value


class FavoritoToggleSerializer(serializers.Serializer):
    postura_id = serializers.IntegerField(min_value=1)

    def validate_postura_id(self, value):
        postura = Postura.objects.filter(pk=value).first()
        if postura is None:
            raise serializers.ValidationError('La postura no existe.')
        request = self.context.get('request')
        usuario = request.user if request else None
        if usuario and not (
            postura.es_publica
            or postura.propietario_id == usuario.id
            or usuario.has_perm('acordes.view_postura', postura)
        ):
            raise serializers.ValidationError('No tienes acceso a esa postura.')
        return value


class CompartirResponseSerializer(serializers.Serializer):
    mensaje = serializers.CharField()
    usuario = UsuarioPublicoSerializer()
    permisos = serializers.ListField(child=serializers.CharField())
