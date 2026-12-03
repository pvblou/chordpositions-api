from django.core.cache import cache
from django.core.exceptions import ValidationError
from guardian.shortcuts import assign_perm
from rest_framework import status
from rest_framework.test import APITestCase

from usuarios.models import Usuario

from .models import Acorde, Cancion, Coleccion, Favorito, Instrumento, Postura


class AcordesBaseTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.profesor = Usuario.objects.create_user(
            email='profesor@test.cl', nombre='Profesora Test',
            password='Profesor123!', rol=Usuario.Rol.PROFESOR,
        )
        self.estudiante = Usuario.objects.create_user(
            email='estudiante@test.cl', nombre='Estudiante Test',
            password='Estudiante123!',
        )
        self.otro = Usuario.objects.create_user(
            email='otro@test.cl', nombre='Otro Estudiante',
            password='Estudiante123!',
        )
        self.admin = Usuario.objects.create_superuser(
            email='admin@test.cl', nombre='Admin Test',
            password='Admin12345!',
        )
        self.guitarra = Instrumento.objects.create(
            nombre='Guitarra', cuerdas=6,
            afinacion=['E', 'A', 'D', 'G', 'B', 'E'],
        )
        self.ukelele = Instrumento.objects.create(
            nombre='Ukelele', cuerdas=4,
            afinacion=['G', 'C', 'E', 'A'],
        )
        self.c = Acorde.objects.create(
            nombre='C', fundamental='C', calidad=Acorde.Calidad.MAYOR,
        )
        self.am = Acorde.objects.create(
            nombre='Am', fundamental='A', calidad=Acorde.Calidad.MENOR,
        )
        self.postura = Postura.objects.create(
            acorde=self.c,
            instrumento=self.guitarra,
            nombre='Do mayor abierto',
            descripcion='Postura base.',
            trastes=[-1, 3, 2, 0, 1, 0],
            dedos=[0, 3, 2, 0, 1, 0],
            propietario=self.profesor,
            es_publica=True,
        )

    def crear_postura(self, nombre='Postura privada', publica=False, propietario=None):
        return Postura.objects.create(
            acorde=self.am,
            instrumento=self.guitarra,
            nombre=nombre,
            trastes=[-1, 0, 2, 2, 1, 0],
            dedos=[0, 0, 2, 3, 1, 0],
            propietario=propietario or self.profesor,
            es_publica=publica,
        )


class DashboardGoogleOnlyTests(APITestCase):
    def test_dashboard_solo_muestra_inicio_de_sesion_con_google(self):
        respuesta = self.client.get('/')

        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertContains(respuesta, 'Continúa con Google')
        self.assertContains(respuesta, 'google-button')
        self.assertNotContains(respuesta, 'login-form')
        self.assertNotContains(respuesta, 'register-form')
        self.assertEqual(
            respuesta.headers.get('Cross-Origin-Opener-Policy'),
            'same-origin-allow-popups',
        )


class PosturaModelTests(AcordesBaseTests):
    def test_slug_de_acorde_con_sostenido(self):
        acorde = Acorde.objects.create(
            nombre='C#m', fundamental='C#', calidad=Acorde.Calidad.MENOR,
        )
        self.assertEqual(acorde.slug, 'c-sostenido-m')

    def test_slug_de_instrumento(self):
        self.assertEqual(self.guitarra.slug, 'guitarra')

    def test_postura_rechaza_cantidad_de_trastes_incorrecta(self):
        postura = Postura(
            acorde=self.c, instrumento=self.guitarra, nombre='Mala',
            trastes=[0, 2, 2], dedos=[0, 1, 2], propietario=self.profesor,
        )
        with self.assertRaises(ValidationError):
            postura.full_clean()

    def test_postura_rechaza_traste_invalido(self):
        postura = Postura(
            acorde=self.c, instrumento=self.guitarra, nombre='Mala',
            trastes=[-1, 3, 2, 0, 1, 99], dedos=[0, 1, 2, 0, 1, 0],
            propietario=self.profesor,
        )
        with self.assertRaises(ValidationError):
            postura.full_clean()

    def test_postura_rechaza_todas_apagadas(self):
        postura = Postura(
            acorde=self.c, instrumento=self.guitarra, nombre='Mala',
            trastes=[-1, -1, -1, -1, -1, -1],
            dedos=[0, 0, 0, 0, 0, 0], propietario=self.profesor,
        )
        with self.assertRaises(ValidationError):
            postura.full_clean()

    def test_postura_rechaza_posicion_mayor_al_traste_minimo(self):
        postura = Postura(
            acorde=self.c, instrumento=self.guitarra, nombre='Mala',
            trastes=[0, 2, 2, 1, 0, 0], dedos=[0, 1, 2, 1, 0, 0],
            posicion=3, propietario=self.profesor,
        )
        with self.assertRaises(ValidationError):
            postura.full_clean()

    def test_postura_valida_con_cejilla(self):
        postura = Postura(
            acorde=self.c, instrumento=self.guitarra, nombre='Fa',
            trastes=[1, 3, 3, 2, 1, 1], dedos=[1, 3, 4, 2, 1, 1],
            cejilla=1, cejilla_desde=1, cejilla_hasta=6,
            propietario=self.profesor,
        )
        postura.full_clean()
        self.assertEqual(postura.cejilla, 1)

    def test_diagrama_svg(self):
        svg = self.postura.diagrama_svg
        self.assertIn('<svg', svg)
        self.assertIn('Do mayor abierto', svg)
        self.assertIn('Guitarra', svg)

    def test_cancion_rechaza_progresion_vacia(self):
        cancion = Cancion(
            titulo='Vacía', progresion=[], propietario=self.profesor,
        )
        with self.assertRaises(ValidationError):
            cancion.full_clean()

    def test_cancion_rechaza_bpm_fuera_de_rango(self):
        cancion = Cancion(
            titulo='Rápida', progresion=['C', 'G'], bpm=500,
            propietario=self.profesor,
        )
        with self.assertRaises(ValidationError):
            cancion.full_clean()


class PosturaApiTests(AcordesBaseTests):
    def test_listado_requiere_autenticacion(self):
        respuesta = self.client.get('/api/posturas/')
        self.assertEqual(respuesta.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_listado_publico_para_estudiante(self):
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.get('/api/posturas/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['count'], 1)

    def test_privada_no_visible_para_otro(self):
        privada = self.crear_postura()
        self.client.force_authenticate(self.otro)
        respuesta = self.client.get('/api/posturas/')
        ids = [item['id'] for item in respuesta.data['results']]
        self.assertNotIn(privada.id, ids)
        detalle = self.client.get(f'/api/posturas/{privada.id}/')
        self.assertEqual(detalle.status_code, status.HTTP_404_NOT_FOUND)

    def test_privada_visible_para_propietario(self):
        privada = self.crear_postura()
        self.client.force_authenticate(self.profesor)
        respuesta = self.client.get(f'/api/posturas/{privada.id}/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)

    def test_admin_ve_todas(self):
        self.crear_postura()
        self.client.force_authenticate(self.admin)
        respuesta = self.client.get('/api/posturas/')
        self.assertEqual(respuesta.data['count'], 2)

    def test_compartir_asigna_permiso_guardian(self):
        privada = self.crear_postura()
        self.client.force_authenticate(self.profesor)
        respuesta = self.client.post(
            f'/api/posturas/{privada.id}/compartir/',
            {'email': self.estudiante.email},
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertTrue(
            self.estudiante.has_perm('acordes.view_postura', privada)
        )
        self.client.force_authenticate(self.estudiante)
        detalle = self.client.get(f'/api/posturas/{privada.id}/')
        self.assertEqual(detalle.status_code, status.HTTP_200_OK)
        compartidos = self.client.get('/api/posturas/compartidos-conmigo/')
        self.assertEqual(compartidos.data['count'], 1)

    def test_revocar_quita_permiso(self):
        privada = self.crear_postura()
        assign_perm('acordes.view_postura', self.estudiante, privada)
        self.client.force_authenticate(self.profesor)
        respuesta = self.client.post(
            f'/api/posturas/{privada.id}/revocar/',
            {'email': self.estudiante.email},
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertFalse(
            self.estudiante.has_perm('acordes.view_postura', privada)
        )

    def test_no_propietario_no_puede_compartir(self):
        self.client.force_authenticate(self.otro)
        respuesta = self.client.post(
            f'/api/posturas/{self.postura.id}/compartir/',
            {'email': self.estudiante.email},
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_403_FORBIDDEN)

    def test_estudiante_no_puede_crear_postura(self):
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.post(
            '/api/posturas/',
            {
                'acorde': self.c.id,
                'instrumento': self.guitarra.id,
                'nombre': 'Estudiante intenta',
                'trastes': [-1, 3, 2, 0, 1, 0],
                'dedos': [0, 3, 2, 0, 1, 0],
            },
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_403_FORBIDDEN)

    def test_profesor_crea_postura_y_es_propietario(self):
        self.client.force_authenticate(self.profesor)
        respuesta = self.client.post(
            '/api/posturas/',
            {
                'acorde': self.c.id,
                'instrumento': self.ukelele.id,
                'nombre': 'Do en ukelele',
                'dificultad': 'principiante',
                'trastes': [0, 0, 0, 3],
                'dedos': [0, 0, 0, 3],
                'es_publica': True,
            },
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED)
        self.assertEqual(respuesta.data['propietario'], self.profesor.id)
        self.assertTrue(
            self.profesor.has_perm(
                'acordes.change_postura',
                Postura.objects.get(pk=respuesta.data['id']),
            )
        )

    def test_crear_postura_con_trastes_invalidos(self):
        self.client.force_authenticate(self.profesor)
        respuesta = self.client.post(
            '/api/posturas/',
            {
                'acorde': self.c.id,
                'instrumento': self.guitarra.id,
                'nombre': 'Incorrecta',
                'trastes': [0, 2],
                'dedos': [0, 1],
            },
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_crear_postura_todas_apagadas(self):
        self.client.force_authenticate(self.profesor)
        respuesta = self.client.post(
            '/api/posturas/',
            {
                'acorde': self.c.id,
                'instrumento': self.guitarra.id,
                'nombre': 'Apagada',
                'trastes': [-1, -1, -1, -1, -1, -1],
                'dedos': [0, 0, 0, 0, 0, 0],
            },
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_propietario_actualiza_postura(self):
        self.client.force_authenticate(self.profesor)
        respuesta = self.client.patch(
            f'/api/posturas/{self.postura.id}/',
            {'nombre': 'Do mayor actualizado'},
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['nombre'], 'Do mayor actualizado')

    def test_no_propietario_no_actualiza_postura(self):
        self.client.force_authenticate(self.otro)
        respuesta = self.client.patch(
            f'/api/posturas/{self.postura.id}/',
            {'nombre': 'Hackeada'},
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_403_FORBIDDEN)

    def test_propietario_elimina_postura(self):
        postura = self.crear_postura()
        self.client.force_authenticate(self.profesor)
        respuesta = self.client.delete(f'/api/posturas/{postura.id}/')
        self.assertEqual(respuesta.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Postura.objects.filter(pk=postura.id).exists())

    def test_no_propietario_no_elimina_postura(self):
        self.client.force_authenticate(self.otro)
        respuesta = self.client.delete(f'/api/posturas/{self.postura.id}/')
        self.assertEqual(respuesta.status_code, status.HTTP_403_FORBIDDEN)

    def test_mias_solo_devuelve_propias(self):
        self.crear_postura()
        self.client.force_authenticate(self.profesor)
        respuesta = self.client.get('/api/posturas/mias/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['count'], 2)

    def test_diagrama_endpoint(self):
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.get(f'/api/posturas/{self.postura.id}/diagrama/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta['Content-Type'], 'image/svg+xml')
        self.assertIn(b'<svg', respuesta.content)

    def test_acorde_con_posturas(self):
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.get(f'/api/acordes/{self.c.id}/posturas/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['count'], 1)

    def test_acordes_busqueda(self):
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.get('/api/acordes/?search=Am')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['count'], 1)


class FavoritoApiTests(AcordesBaseTests):
    def test_favoritos_solo_del_usuario(self):
        Favorito.objects.create(usuario=self.estudiante, postura=self.postura)
        self.client.force_authenticate(self.otro)
        respuesta = self.client.get('/api/favoritos/')
        self.assertEqual(respuesta.data['count'], 0)

    def test_alternar_agrega_y_quita(self):
        self.client.force_authenticate(self.estudiante)
        primera = self.client.post(
            '/api/favoritos/alternar/',
            {'postura_id': self.postura.id},
            format='json',
        )
        self.assertEqual(primera.status_code, status.HTTP_201_CREATED)
        self.assertTrue(primera.data['favorito'])
        segunda = self.client.post(
            '/api/favoritos/alternar/',
            {'postura_id': self.postura.id},
            format='json',
        )
        self.assertEqual(segunda.status_code, status.HTTP_200_OK)
        self.assertFalse(segunda.data['favorito'])
        self.assertEqual(Favorito.objects.count(), 0)

    def test_favorito_duplicado_por_post(self):
        Favorito.objects.create(usuario=self.estudiante, postura=self.postura)
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.post(
            '/api/favoritos/',
            {'postura': self.postura.id},
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_no_puede_favoritear_privada_ajena(self):
        privada = self.crear_postura()
        self.client.force_authenticate(self.otro)
        respuesta = self.client.post(
            '/api/favoritos/alternar/',
            {'postura_id': privada.id},
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_400_BAD_REQUEST)


class ColeccionApiTests(AcordesBaseTests):
    def test_crear_coleccion_asigna_propietario(self):
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.post(
            '/api/colecciones/',
            {'nombre': 'Mi colección', 'descripcion': 'Prueba'},
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED)
        self.assertEqual(respuesta.data['propietario'], self.estudiante.id)
        self.assertTrue(
            self.estudiante.has_perm(
                'acordes.change_coleccion',
                Coleccion.objects.get(pk=respuesta.data['id']),
            )
        )

    def test_coleccion_publica_visible_para_otros(self):
        coleccion = Coleccion.objects.create(
            nombre='Pública', propietario=self.profesor, es_publica=True,
        )
        coleccion.posturas.add(self.postura)
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.get('/api/colecciones/')
        self.assertEqual(respuesta.data['count'], 1)

    def test_coleccion_privada_oculta_para_otros(self):
        privada = Coleccion.objects.create(
            nombre='Privada', propietario=self.profesor, es_publica=False,
        )
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.get('/api/colecciones/')
        self.assertEqual(respuesta.data['count'], 0)
        detalle = self.client.get(f'/api/colecciones/{privada.id}/')
        self.assertEqual(detalle.status_code, status.HTTP_404_NOT_FOUND)

    def test_compartir_coleccion_con_guardian(self):
        privada = Coleccion.objects.create(
            nombre='Privada', propietario=self.profesor, es_publica=False,
        )
        self.client.force_authenticate(self.profesor)
        respuesta = self.client.post(
            f'/api/colecciones/{privada.id}/compartir/',
            {'email': self.estudiante.email},
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertTrue(
            self.estudiante.has_perm('acordes.view_coleccion', privada)
        )
        self.client.force_authenticate(self.estudiante)
        detalle = self.client.get(f'/api/colecciones/{privada.id}/')
        self.assertEqual(detalle.status_code, status.HTTP_200_OK)
        compartidas = self.client.get('/api/colecciones/compartidas-conmigo/')
        self.assertEqual(compartidas.data['count'], 1)

    def test_agregar_y_quitar_postura(self):
        self.client.force_authenticate(self.profesor)
        crear = self.client.post(
            '/api/colecciones/', {'nombre': 'Clase'}, format='json',
        )
        coleccion_id = crear.data['id']
        agregar = self.client.post(
            f'/api/colecciones/{coleccion_id}/agregar-postura/',
            {'postura_id': self.postura.id},
            format='json',
        )
        self.assertEqual(agregar.status_code, status.HTTP_200_OK)
        self.assertEqual(agregar.data['total_posturas'], 1)
        quitar = self.client.post(
            f'/api/colecciones/{coleccion_id}/quitar-postura/',
            {'postura_id': self.postura.id},
            format='json',
        )
        self.assertEqual(quitar.status_code, status.HTTP_200_OK)
        self.assertEqual(quitar.data['total_posturas'], 0)

    def test_no_propietario_no_agrega_postura(self):
        coleccion = Coleccion.objects.create(
            nombre='Pública', propietario=self.profesor, es_publica=True,
        )
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.post(
            f'/api/colecciones/{coleccion.id}/agregar-postura/',
            {'postura_id': self.postura.id},
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_403_FORBIDDEN)

    def test_revocar_coleccion(self):
        privada = Coleccion.objects.create(
            nombre='Privada', propietario=self.profesor, es_publica=False,
        )
        assign_perm('acordes.view_coleccion', self.estudiante, privada)
        self.client.force_authenticate(self.profesor)
        respuesta = self.client.post(
            f'/api/colecciones/{privada.id}/revocar/',
            {'email': self.estudiante.email},
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertFalse(
            self.estudiante.has_perm('acordes.view_coleccion', privada)
        )


class CancionApiTests(AcordesBaseTests):
    def test_listado_canciones_publicas(self):
        Cancion.objects.create(
            titulo='Pública', progresion=['C', 'G'], propietario=self.profesor,
            es_publica=True,
        )
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.get('/api/canciones/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['count'], 1)

    def test_crear_cancion_propia(self):
        self.client.force_authenticate(self.profesor)
        respuesta = self.client.post(
            '/api/canciones/',
            {
                'titulo': 'Mi canción',
                'artista': 'Yo',
                'progresion': ['C', 'G', 'Am', 'F'],
                'bpm': 90,
            },
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_201_CREATED)
        self.assertEqual(respuesta.data['propietario'], self.profesor.id)
        self.assertTrue(
            self.profesor.has_perm(
                'acordes.change_cancion',
                Cancion.objects.get(pk=respuesta.data['id']),
            )
        )

    def test_no_propietario_no_edita_cancion(self):
        cancion = Cancion.objects.create(
            titulo='Privada', progresion=['C'], propietario=self.profesor,
            es_publica=False,
        )
        self.client.force_authenticate(self.estudiante)
        respuesta = self.client.patch(
            f'/api/canciones/{cancion.id}/',
            {'titulo': 'Hackeada'},
            format='json',
        )
        self.assertEqual(respuesta.status_code, status.HTTP_404_NOT_FOUND)

    def test_mias_canciones(self):
        Cancion.objects.create(
            titulo='Mía', progresion=['C'], propietario=self.profesor,
        )
        self.client.force_authenticate(self.profesor)
        respuesta = self.client.get('/api/canciones/mias/')
        self.assertEqual(respuesta.status_code, status.HTTP_200_OK)
        self.assertEqual(respuesta.data['count'], 1)
