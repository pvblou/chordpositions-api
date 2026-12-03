from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import Usuario


class UsuarioSerializer(serializers.ModelSerializer):
    """Datos públicos del usuario autenticado."""

    es_admin = serializers.BooleanField(read_only=True)
    es_profesor = serializers.BooleanField(read_only=True)
    es_estudiante = serializers.BooleanField(read_only=True)
    puede_crear_posturas = serializers.BooleanField(read_only=True)

    class Meta:
        model = Usuario
        fields = [
            'id', 'email', 'nombre', 'telefono', 'avatar_url', 'rol',
            'proveedor_auth', 'es_admin', 'es_profesor', 'es_estudiante',
            'puede_crear_posturas', 'fecha_registro', 'ultimo_acceso',
        ]
        read_only_fields = [
            'id', 'email', 'rol', 'proveedor_auth', 'es_admin', 'es_profesor',
            'es_estudiante', 'puede_crear_posturas', 'fecha_registro',
            'ultimo_acceso',
        ]


class UsuarioPublicoSerializer(serializers.ModelSerializer):
    """Datos mínimos para mostrar quién comparte una postura o colección."""

    class Meta:
        model = Usuario
        fields = ['id', 'nombre', 'rol']


class RegistroSerializer(serializers.ModelSerializer):
    """Registro público. No permite crear administradores ni staff."""

    password = serializers.CharField(
        write_only=True, min_length=8, style={'input_type': 'password'}
    )
    password2 = serializers.CharField(
        write_only=True, style={'input_type': 'password'}
    )

    class Meta:
        model = Usuario
        fields = ['email', 'nombre', 'telefono', 'rol', 'password', 'password2']

    def validate_email(self, value):
        if Usuario.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('Ya existe una cuenta con este correo.')
        return value.lower()

    def validate_rol(self, value):
        if value not in (Usuario.Rol.ESTUDIANTE, Usuario.Rol.PROFESOR):
            raise serializers.ValidationError(
                'El rol debe ser "estudiante" o "profesor".'
            )
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs.pop('password2'):
            raise serializers.ValidationError(
                {'password2': 'Las contraseñas no coinciden.'}
            )
        candidato = Usuario(email=attrs['email'], nombre=attrs['nombre'])
        try:
            validate_password(attrs['password'], user=candidato)
        except DjangoValidationError as error:
            raise serializers.ValidationError({'password': list(error.messages)})
        return attrs

    def create(self, validated_data):
        return Usuario.objects.create_user(**validated_data)


class LoginSerializer(TokenObtainPairSerializer):
    """Login por email que agrega datos del usuario y claims al JWT."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['email'] = user.email
        token['nombre'] = user.nombre
        token['rol'] = user.rol
        token['proveedor_auth'] = user.proveedor_auth
        return token

    def validate(self, attrs):
        datos = super().validate(attrs)
        self.user.ultimo_acceso = timezone.now()
        self.user.save(update_fields=['ultimo_acceso'])
        datos['usuario'] = UsuarioSerializer(self.user).data
        return datos


class LoginResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    usuario = UsuarioSerializer()


class MensajeSerializer(serializers.Serializer):
    mensaje = serializers.CharField()


class RegistroResponseSerializer(serializers.Serializer):
    mensaje = serializers.CharField()
    usuario = UsuarioSerializer()


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(help_text='Refresh token a invalidar.')


class CambiarPasswordSerializer(serializers.Serializer):
    password_actual = serializers.CharField(write_only=True)
    password_nuevo = serializers.CharField(write_only=True, min_length=8)
    password_nuevo2 = serializers.CharField(write_only=True)

    def validate_password_actual(self, value):
        if not self.context['request'].user.check_password(value):
            raise serializers.ValidationError('La contraseña actual no es correcta.')
        return value

    def validate(self, attrs):
        if attrs['password_nuevo'] != attrs['password_nuevo2']:
            raise serializers.ValidationError(
                {'password_nuevo2': 'Las contraseñas nuevas no coinciden.'}
            )
        if attrs['password_actual'] == attrs['password_nuevo']:
            raise serializers.ValidationError(
                {'password_nuevo': 'La nueva contraseña debe ser diferente a la actual.'}
            )
        try:
            validate_password(
                attrs['password_nuevo'], user=self.context['request'].user
            )
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                {'password_nuevo': list(error.messages)}
            )
        return attrs

    def save(self, **kwargs):
        usuario = self.context['request'].user
        usuario.set_password(self.validated_data['password_nuevo'])
        usuario.save(update_fields=['password'])
        return usuario


class GoogleConfigSerializer(serializers.Serializer):
    modo = serializers.CharField()
    client_id = serializers.CharField(allow_blank=True)
    demo_habilitado = serializers.BooleanField()
    script_url = serializers.URLField()
    autenticacion = serializers.CharField()


class GoogleLoginSerializer(serializers.Serializer):
    credential = serializers.CharField(
        help_text='ID token entregado por Google Identity Services.'
    )


class GoogleDemoSerializer(serializers.Serializer):
    tipo = serializers.ChoiceField(
        choices=[
            (Usuario.Rol.ESTUDIANTE, 'Estudiante demo'),
            (Usuario.Rol.PROFESOR, 'Profesor demo'),
        ],
        default=Usuario.Rol.ESTUDIANTE,
    )
