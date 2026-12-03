from django.core.cache import cache
from guardian.shortcuts import assign_perm
from rest_framework import status
from rest_framework.test import APITestCase

from acordes.models import Acorde, Coleccion, Favorito, Instrumento, Postura
from usuarios.models import Usuario


class ApiSystemTests(APITestCase):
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
        self.instrumento = Instrumento.objects.create(
            nombre='Guitarra', cuerdas=6,
            afinacion=['E', 'A', 'D', 'G', 'B', 'E'],
        )
        self.acorde = Acorde.objects.create(
            nombre='C', fundamental='C', calidad=Acorde.Calidad.MAYOR,
        )
        self.postura = Postura.objects.create(
            acorde=self.acorde, instrumento=self.instrumento,
            nombre='Do mayor', trastes=[-1, 3, 2, 0, 1, 0],
            dedos=[0, 3, 2, 0, 1, 0], propietario=self.profesor,
        )

    def test_health_sin_autenticacion(self):
        respuesta = self.client.get('/api/health/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['status'], 'ok')
        self.assertEqual(respuesta.data['database'], 'ok')

    def test_api_info(self):
        respuesta = self.client.get('/api/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['nombre'], 'ChordPositions API')
        self.assertIn('posturas', respuesta.data['recursos'])

    def test_resumen_requiere_autenticacion(self):
        respuesta = self.client.get('/api/resumen/')
        self.assertEqual(respuesta.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_resumen_con_datos(self):
        Favorito.objects.create(usuario=self.estudiante, postura=self.postura)
        Coleccion.objects.create(
            nombre='Mi colección', propietario=self.estudiante,
        )
        privada = Postura.objects.create(
            acorde=self.acorde, instrumento=self.instrumento,
            nombre='Privada', trastes=[-1, 3, 2, 0, 1, 0],
            dedos=[0, 3, 2, 0, 1, 0], propietario=self.profesor,
            es_publica=False,
        )
        assign_perm('acordes.view_postura', self.estudiante, privada)
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.get('/api/resumen/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['acordes'], 1)
        self.assertEqual(respuesta.data['posturas_visibles'], 2)
        self.assertEqual(respuesta.data['mis_favoritos'], 1)
        self.assertEqual(respuesta.data['compartidas_conmigo'], 1)
        self.assertEqual(respuesta.data['mis_colecciones'], 1)
        self.assertTrue(respuesta.data['por_dificultad'])

    def test_documentacion_openapi(self):
        respuesta = self.client.get('/api/schema/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertIn(b'openapi', respuesta.content)

    def test_swagger(self):
        respuesta = self.client.get('/api/docs/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)

    def test_dashboard(self):
        respuesta = self.client.get('/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertContains(respuesta, 'ChordPositions')
        self.assertContains(respuesta, 'app.js')

    def test_error_404_con_formato_uniforme(self):
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.get('/api/posturas/9999/')
        self.assertEqual(respuesta.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(respuesta.data['error'])
        self.assertIn('mensaje', respuesta.data)

    def test_postura_sin_autenticacion(self):
        respuesta = self.client.get('/api/posturas/')
        self.assertEqual(respuesta.status_code, status.HTTP_401_UNAUTHORIZED)
