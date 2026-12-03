from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from api.throttling import GoogleRateThrottle, LoginRateThrottle

from .google import (
    GoogleTokenError,
    crear_o_actualizar_usuario_google,
    crear_usuario_demo,
    verificar_credential,
)
from .models import Usuario
from .serializers import (
    CambiarPasswordSerializer,
    GoogleConfigSerializer,
    GoogleDemoSerializer,
    GoogleLoginSerializer,
    LoginResponseSerializer,
    LoginSerializer,
    LogoutSerializer,
    MensajeSerializer,
    RegistroResponseSerializer,
    RegistroSerializer,
    UsuarioSerializer,
)


def tokens_para_usuario(usuario: Usuario) -> dict:
    """Genera access + refresh + datos del usuario para cualquier login."""
    refresh = RefreshToken.for_user(usuario)
    refresh['email'] = usuario.email
    refresh['nombre'] = usuario.nombre
    refresh['rol'] = usuario.rol
    refresh['proveedor_auth'] = usuario.proveedor_auth
    return {
        'access': str(refresh.access_token),
        'refresh': str(refresh),
        'usuario': UsuarioSerializer(usuario).data,
    }


@extend_schema(
    summary='Iniciar sesión',
    description='Devuelve un access token (30 min) y un refresh token (1 día).',
    request=LoginSerializer,
    responses={200: LoginResponseSerializer},
    tags=['Autenticación'],
)
class LoginView(TokenObtainPairView):
    """POST /api/auth/login/ -> access + refresh + datos del usuario."""

    permission_classes = [AllowAny]
    serializer_class = LoginSerializer
    throttle_classes = [LoginRateThrottle]


class RegistroView(APIView):
    """POST /api/auth/registro/ -> crea una cuenta de estudiante o profesor."""

    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]

    @extend_schema(
        summary='Registrar usuario',
        description='Crea una cuenta con rol estudiante o profesor.',
        request=RegistroSerializer,
        responses={201: RegistroResponseSerializer},
        tags=['Autenticación'],
    )
    def post(self, request):
        serializer = RegistroSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        usuario = serializer.save()
        return Response(
            {
                'mensaje': 'Cuenta creada correctamente. Ya puedes iniciar sesión.',
                'usuario': UsuarioSerializer(usuario).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LogoutView(APIView):
    """POST /api/auth/logout/ -> invalida el refresh token (blacklist)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary='Cerrar sesión',
        description='Invalida el refresh token enviado (blacklist de Simple JWT).',
        request=LogoutSerializer,
        responses={205: MensajeSerializer},
        tags=['Autenticación'],
    )
    def post(self, request):
        token = request.data.get('refresh')
        if not token:
            return Response(
                {'error': True, 'mensaje': 'Debes enviar el refresh token.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            RefreshToken(token).blacklist()
        except TokenError:
            return Response(
                {'error': True, 'mensaje': 'El token es inválido o ya fue utilizado.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {'mensaje': 'Sesión cerrada correctamente.'},
            status=status.HTTP_205_RESET_CONTENT,
        )


class MeView(APIView):
    """GET/PATCH /api/auth/me/ -> perfil del usuario autenticado."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary='Consultar perfil',
        responses={200: UsuarioSerializer},
        tags=['Autenticación'],
    )
    def get(self, request):
        return Response(UsuarioSerializer(request.user).data)

    @extend_schema(
        summary='Actualizar perfil',
        request=UsuarioSerializer,
        responses={200: UsuarioSerializer},
        tags=['Autenticación'],
    )
    def patch(self, request):
        serializer = UsuarioSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class CambiarPasswordView(APIView):
    """POST /api/auth/cambiar-password/ -> cambia la clave y cierra sesiones."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary='Cambiar contraseña',
        description='Actualiza la contraseña e invalida todos los refresh tokens.',
        request=CambiarPasswordSerializer,
        responses={200: MensajeSerializer},
        tags=['Autenticación'],
    )
    def post(self, request):
        serializer = CambiarPasswordSerializer(
            data=request.data, context={'request': request}
        )
        serializer.is_valid(raise_exception=True)
        usuario = serializer.save()

        for token in OutstandingToken.objects.filter(user=usuario):
            BlacklistedToken.objects.get_or_create(token=token)

        return Response(
            {'mensaje': 'Contraseña actualizada. Vuelve a iniciar sesión.'},
            status=status.HTTP_200_OK,
        )


class GoogleConfigView(APIView):
    """GET /api/auth/google/config/ -> configuración pública para el frontend."""

    permission_classes = [AllowAny]

    @extend_schema(
        summary='Configuración de Google OAuth',
        description=(
            'Indica si el frontend debe cargar Google Identity Services o si '
            'debe mostrar los botones demo del modo simulado.'
        ),
        responses={200: GoogleConfigSerializer},
        tags=['Google OAuth'],
    )
    def get(self, request):
        return Response(
            {
                'modo': settings.GOOGLE_MODO,
                'client_id': settings.GOOGLE_CLIENT_ID if settings.GOOGLE_MODO == 'real' else '',
                'demo_habilitado': bool(
                    settings.GOOGLE_DEMO_HABILITADO
                    and settings.GOOGLE_MODO == 'simulado'
                ),
                'script_url': settings.GOOGLE_SCRIPT_URL,
                'autenticacion': 'ID token de Google Identity Services',
            }
        )


class GoogleLoginView(APIView):
    """POST /api/auth/google/ -> valida un ID token real de Google y emite JWT."""

    permission_classes = [AllowAny]
    throttle_classes = [GoogleRateThrottle]

    @extend_schema(
        summary='Iniciar sesión con Google',
        description=(
            'Recibe el `credential` (ID token) que entrega Google Identity '
            'Services, lo valida contra Google y devuelve los tokens JWT.'
        ),
        request=GoogleLoginSerializer,
        responses={200: LoginResponseSerializer},
        tags=['Google OAuth'],
    )
    def post(self, request):
        serializer = GoogleLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            datos = verificar_credential(serializer.validated_data['credential'])
        except GoogleTokenError as error:
            return Response(
                {
                    'error': True,
                    'mensaje': str(error),
                    'detalle': {'google': str(error)},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        usuario = crear_o_actualizar_usuario_google(datos)
        return Response(tokens_para_usuario(usuario), status=status.HTTP_200_OK)


class GoogleDemoView(APIView):
    """POST /api/auth/google/demo/ -> cuentas demo para el modo simulado."""

    permission_classes = [AllowAny]
    throttle_classes = [GoogleRateThrottle]

    @extend_schema(
        summary='Iniciar sesión con Google (modo demo)',
        description=(
            'Disponible solo con `GOOGLE_MODO=simulado` y '
            '`GOOGLE_DEMO_HABILITADO=True`. Crea o reutiliza una cuenta demo '
            'de estudiante o profesor. No permite administradores.'
        ),
        request=GoogleDemoSerializer,
        responses={200: LoginResponseSerializer},
        tags=['Google OAuth'],
    )
    def post(self, request):
        if not settings.GOOGLE_DEMO_HABILITADO or settings.GOOGLE_MODO != 'simulado':
            return Response(
                {
                    'error': True,
                    'mensaje': 'El modo demo de Google está deshabilitado.',
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = GoogleDemoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        usuario = crear_usuario_demo(serializer.validated_data['tipo'])
        return Response(tokens_para_usuario(usuario), status=status.HTTP_200_OK)


class UsuarioViewSet(viewsets.ReadOnlyModelViewSet):
    """Listado de usuarios: el staff ve todos, el resto solo su perfil."""

    serializer_class = UsuarioSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['rol', 'activo', 'proveedor_auth']
    search_fields = ['nombre', 'email']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Usuario.objects.none()
        usuario = self.request.user
        if usuario.is_staff:
            return Usuario.objects.all().order_by('nombre')
        return Usuario.objects.filter(pk=usuario.pk)
