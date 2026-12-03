import time
from unittest.mock import patch

from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from .models import Usuario


class UsuarioModelTests(APITestCase):
    def test_crear_usuario_normaliza_email(self):
        usuario = Usuario.objects.create_user(
            email='Profe@Ejemplo.CL', nombre='Profe', password='Clave12345!'
        )
        self.assertEqual(usuario.email, 'profe@ejemplo.cl')
        self.assertTrue(usuario.check_password('Clave12345!'))

    def test_crear_superusuario_asigna_admin_y_staff(self):
        usuario = Usuario.objects.create_superuser(
            email='root@ejemplo.cl', nombre='Root', password='Clave12345!'
        )
        self.assertEqual(usuario.rol, Usuario.Rol.ADMIN)
        self.assertTrue(usuario.is_staff)
        self.assertTrue(usuario.is_superuser)
        self.assertTrue(usuario.es_admin)

    def test_propiedades_de_rol(self):
        estudiante = Usuario.objects.create_user(
            email='e@ejemplo.cl', nombre='E', password='Clave12345!'
        )
        profesor = Usuario.objects.create_user(
            email='p@ejemplo.cl', nombre='P', password='Clave12345!',
            rol=Usuario.Rol.PROFESOR,
        )
        self.assertTrue(estudiante.es_estudiante)
        self.assertFalse(estudiante.puede_crear_posturas)
        self.assertTrue(profesor.es_profesor)
        self.assertTrue(profesor.puede_crear_posturas)

    def test_is_active_refleja_activo(self):
        usuario = Usuario.objects.create_user(
            email='i@ejemplo.cl', nombre='I', password='Clave12345!',
            activo=False,
        )
        self.assertFalse(usuario.is_active)


class AuthApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.estudiante = Usuario.objects.create_user(
            email='estudiante@test.cl', nombre='Estudiante Test',
            password='Estudiante123!',
        )
        self.profesor = Usuario.objects.create_user(
            email='profesor@test.cl', nombre='Profesor Test',
            password='Profesor123!', rol=Usuario.Rol.PROFESOR,
        )
        self.admin = Usuario.objects.create_superuser(
            email='admin@test.cl', nombre='Admin Test',
            password='Admin12345!',
        )
        self.client = APIClient()

    def _login(self, email='estudiante@test.cl', password='Estudiante123!'):
        return self.client.post(
            '/api/auth/login/', {'email': email, 'password': password},
            format='json',
        )

    def test_login_ok_devuelve_tokens_y_usuario(self):
        respuesta = self._login()
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertIn('access', respuesta.data)
        self.assertIn('refresh', respuesta.data)
        self.assertEqual(respuesta.data['usuario']['email'], 'estudiante@test.cl')
        self.assertEqual(respuesta.data['usuario']['rol'], 'estudiante')

    def test_login_con_password_incorrecta(self):
        respuesta = self._login(password='incorrecta')
        self.assertEqual(respuesta.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_registro_crea_estudiante(self):
        respuesta = self.client.post(
            '/api/auth/registro/',
            {
                'email': 'nuevo@test.cl',
                'nombre': 'Nuevo Usuario',
                'rol': 'estudiante',
                'password': 'NuevaClave123!',
                'password2': 'NuevaClave123!',
            },
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Usuario.objects.filter(email='nuevo@test.cl').exists())

    def test_registro_rechaza_rol_admin(self):
        respuesta = self.client.post(
            '/api/auth/registro/',
            {
                'email': 'admin2@test.cl',
                'nombre': 'Admin Falso',
                'rol': 'admin',
                'password': 'NuevaClave123!',
                'password2': 'NuevaClave123!',
            },
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_registro_rechaza_passwords_distintas(self):
        respuesta = self.client.post(
            '/api/auth/registro/',
            {
                'email': 'nuevo2@test.cl',
                'nombre': 'Nuevo Dos',
                'rol': 'estudiante',
                'password': 'NuevaClave123!',
                'password2': 'OtraClave123!',
            },
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_me_requiere_autenticacion(self):
        respuesta = self.client.get('/api/auth/me/')
        self.assertEqual(respuesta.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_devuelve_perfil(self):
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.get('/api/auth/me/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['email'], 'estudiante@test.cl')

    def test_patch_perfil_actualiza_nombre(self):
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.patch(
            '/api/auth/me/', {'nombre': 'Nombre Actualizado'}, format='json'
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.estudiante.refresh_from_db()
        self.assertEqual(self.estudiante.nombre, 'Nombre Actualizado')

    def test_logout_invalida_refresh(self):
        login = self._login()
        refresh = login.data['refresh']
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        respuesta = self.client.post(
            '/api/auth/logout/', {'refresh': refresh}, format='json'
        )
        self.assertEqual(respuesta.status_code, status.HTTP_205_RESET_CONTENT)
        self.client.credentials()
        refresh_response = self.client.post(
            '/api/auth/refresh/', {'refresh': refresh}, format='json'
        )
        self.assertEqual(refresh_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refresh_entrega_nuevo_access(self):
        login = self._login()
        respuesta = self.client.post(
            '/api/auth/refresh/', {'refresh': login.data['refresh']}, format='json'
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertIn('access', respuesta.data)

    def test_verify_token(self):
        login = self._login()
        respuesta = self.client.post(
            '/api/auth/verify/', {'token': login.data['access']}, format='json'
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)

    def test_cambiar_password_invalida_tokens_y_clave_anterior(self):
        login = self._login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        respuesta = self.client.post(
            '/api/auth/cambiar-password/',
            {
                'password_actual': 'Estudiante123!',
                'password_nuevo': 'NuevaClave123!',
                'password_nuevo2': 'NuevaClave123!',
            },
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.client.credentials()
        self.assertEqual(
            self._login(password='Estudiante123!').status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self._login(password='NuevaClave123!').status_code,
            status.HTTP_200_OK,
        )

    def test_usuarios_admin_ve_todos(self):
        self.client.force_authenticate(self.admin)
        respuesta = self.client.get('/api/usuarios/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(respuesta.data['count'], 3)

    def test_usuarios_estudiante_solo_se_ve_a_si_mismo(self):
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.get('/api/usuarios/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['count'], 1)
        self.assertEqual(respuesta.data['results'][0]['id'], self.estudiante.id)


class GoogleOAuthTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def _token_data(self, **overrides):
        datos = {
            'aud': 'cliente-test.apps.googleusercontent.com',
            'iss': 'https://accounts.google.com',
            'email_verified': 'true',
            'email': 'google.user@test.cl',
            'sub': 'sub-123456',
            'name': 'Google User',
            'picture': 'https://example.com/avatar.png',
            'exp': str(int(time.time()) + 3600),
        }
        datos.update(overrides)
        return datos

    @override_settings(GOOGLE_MODO='simulado', GOOGLE_DEMO_HABILITADO=True)
    def test_config_demo(self):
        respuesta = self.client.get('/api/auth/google/config/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['modo'], 'simulado')
        self.assertTrue(respuesta.data['demo_habilitado'])
        self.assertEqual(respuesta.data['client_id'], '')

    @override_settings(GOOGLE_MODO='simulado', GOOGLE_DEMO_HABILITADO=True)
    def test_demo_estudiante(self):
        respuesta = self.client.post(
            '/api/auth/google/demo/', {'tipo': 'estudiante'}, format='json'
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertIn('access', respuesta.data)
        self.assertEqual(respuesta.data['usuario']['rol'], 'estudiante')
        self.assertEqual(respuesta.data['usuario']['proveedor_auth'], 'google')
        self.assertEqual(
            Usuario.objects.get(email='google.estudiante@demo.chordpositions.cl').rol,
            Usuario.Rol.ESTUDIANTE,
        )

    @override_settings(GOOGLE_MODO='simulado', GOOGLE_DEMO_HABILITADO=True)
    def test_demo_profesor(self):
        respuesta = self.client.post(
            '/api/auth/google/demo/', {'tipo': 'profesor'}, format='json'
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['usuario']['rol'], 'profesor')

    @override_settings(GOOGLE_MODO='simulado', GOOGLE_DEMO_HABILITADO=False)
    def test_demo_deshabilitado(self):
        respuesta = self.client.post(
            '/api/auth/google/demo/', {'tipo': 'estudiante'}, format='json'
        )
        self.assertEqual(respuesta.status_code, status.HTTP_403_FORBIDDEN)

    @override_settings(GOOGLE_MODO='real', GOOGLE_CLIENT_ID='')
    def test_real_sin_client_id(self):
        respuesta = self.client.post(
            '/api/auth/google/', {'credential': 'token'}, format='json'
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('GOOGLE_CLIENT_ID', respuesta.data['mensaje'])

    @override_settings(
        GOOGLE_MODO='real',
        GOOGLE_CLIENT_ID='cliente-test.apps.googleusercontent.com',
    )
    @patch('usuarios.google.requests.get')
    def test_real_token_invalido(self, mock_get):
        mock_get.return_value.status_code = 400
        mock_get.return_value.json.return_value = {'error': 'invalid_token'}
        respuesta = self.client.post(
            '/api/auth/google/', {'credential': 'token-invalido'}, format='json'
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('rechazó', respuesta.data['mensaje'])

    @override_settings(
        GOOGLE_MODO='real',
        GOOGLE_CLIENT_ID='cliente-test.apps.googleusercontent.com',
    )
    @patch('usuarios.google.requests.get')
    def test_real_audiencia_incorrecta(self, mock_get):
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = self._token_data(aud='otro-cliente')
        respuesta = self.client.post(
            '/api/auth/google/', {'credential': 'token'}, format='json'
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('esta aplicación', respuesta.data['mensaje'])

    @override_settings(
        GOOGLE_MODO='real',
        GOOGLE_CLIENT_ID='cliente-test.apps.googleusercontent.com',
    )
    @patch('usuarios.google.requests.get')
    def test_real_email_no_verificado(self, mock_get):
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = self._token_data(email_verified='false')
        respuesta = self.client.post(
            '/api/auth/google/', {'credential': 'token'}, format='json'
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('no está verificado', respuesta.data['mensaje'])

    @override_settings(
        GOOGLE_MODO='real',
        GOOGLE_CLIENT_ID='cliente-test.apps.googleusercontent.com',
    )
    @patch('usuarios.google.requests.get')
    def test_real_token_vencido(self, mock_get):
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = self._token_data(
            exp=str(int(time.time()) - 10)
        )
        respuesta = self.client.post(
            '/api/auth/google/', {'credential': 'token'}, format='json'
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('vencido', respuesta.data['mensaje'])

    @override_settings(
        GOOGLE_MODO='real',
        GOOGLE_CLIENT_ID='cliente-test.apps.googleusercontent.com',
    )
    @patch('usuarios.google.requests.get')
    def test_real_login_crea_usuario_y_emite_jwt(self, mock_get):
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = self._token_data()
        respuesta = self.client.post(
            '/api/auth/google/', {'credential': 'token-valido'}, format='json'
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertIn('access', respuesta.data)
        usuario = Usuario.objects.get(email='google.user@test.cl')
        self.assertEqual(usuario.google_sub, 'sub-123456')
        self.assertEqual(usuario.proveedor_auth, Usuario.Proveedor.GOOGLE)
        self.assertEqual(usuario.rol, Usuario.Rol.ESTUDIANTE)
        self.assertFalse(usuario.has_usable_password())

    @override_settings(
        GOOGLE_MODO='real',
        GOOGLE_CLIENT_ID='cliente-test.apps.googleusercontent.com',
    )
    @patch('usuarios.google.requests.get')
    def test_real_login_vincula_cuenta_existente(self, mock_get):
        existente = Usuario.objects.create_user(
            email='google.user@test.cl', nombre='Cuenta Local',
            password='Clave12345!',
        )
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = self._token_data()
        respuesta = self.client.post(
            '/api/auth/google/', {'credential': 'token-valido'}, format='json'
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        existente.refresh_from_db()
        self.assertEqual(existente.google_sub, 'sub-123456')
        self.assertEqual(respuesta.data['usuario']['id'], existente.id)

    @override_settings(
        GOOGLE_MODO='real',
        GOOGLE_CLIENT_ID='cliente-test.apps.googleusercontent.com',
    )
    @patch('usuarios.google.requests.get')
    def test_real_config_expone_client_id(self, mock_get):
        respuesta = self.client.get('/api/auth/google/config/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['modo'], 'real')
        self.assertEqual(
            respuesta.data['client_id'],
            'cliente-test.apps.googleusercontent.com',
        )
        self.assertFalse(respuesta.data['demo_habilitado'])
