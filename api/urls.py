from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView, TokenVerifyView

from acordes.views import (
    AcordeViewSet,
    CancionViewSet,
    ColeccionViewSet,
    FavoritoViewSet,
    InstrumentoViewSet,
    PosturaViewSet,
)
from usuarios.views import (
    CambiarPasswordView,
    GoogleConfigView,
    GoogleDemoView,
    GoogleLoginView,
    LoginView,
    LogoutView,
    MeView,
    RegistroView,
    UsuarioViewSet,
)

from .views import ApiInfoView, HealthView, ResumenView

router = DefaultRouter()
router.register('instrumentos', InstrumentoViewSet, basename='instrumento')
router.register('acordes', AcordeViewSet, basename='acorde')
router.register('posturas', PosturaViewSet, basename='postura')
router.register('canciones', CancionViewSet, basename='cancion')
router.register('colecciones', ColeccionViewSet, basename='coleccion')
router.register('favoritos', FavoritoViewSet, basename='favorito')
router.register('usuarios', UsuarioViewSet, basename='usuario')

urlpatterns = [
    path('', ApiInfoView.as_view(), name='api-info'),
    # Autenticación JWT
    path('auth/registro/', RegistroView.as_view(), name='registro'),
    path('auth/login/', LoginView.as_view(), name='login'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('auth/verify/', TokenVerifyView.as_view(), name='token-verify'),
    path('auth/logout/', LogoutView.as_view(), name='logout'),
    path('auth/me/', MeView.as_view(), name='me'),
    path('auth/cambiar-password/', CambiarPasswordView.as_view(), name='cambiar-password'),
    # Google OAuth
    path('auth/google/config/', GoogleConfigView.as_view(), name='google-config'),
    path('auth/google/', GoogleLoginView.as_view(), name='google-login'),
    path('auth/google/demo/', GoogleDemoView.as_view(), name='google-demo'),
    # Reportes y salud
    path('resumen/', ResumenView.as_view(), name='resumen'),
    path('health/', HealthView.as_view(), name='health'),
    # Documentación OpenAPI
    path('schema/', SpectacularAPIView.as_view(), name='schema'),
    path('docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='docs'),
    path('redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
    # Recursos
    path('', include(router.urls)),
]
