"""Carga datos de demostración para ChordPositions API.

Uso:
    python manage.py seed_demo
    python manage.py seed_demo --no-reset-passwords

El comando es idempotente: se puede ejecutar varias veces sin duplicar datos.
En Render se ejecuta desde build.sh cuando SEED_DEMO=True.
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from guardian.shortcuts import assign_perm

from acordes.models import Acorde, Cancion, Coleccion, Favorito, Instrumento, Postura
from usuarios.models import Usuario


class Command(BaseCommand):
    help = 'Carga usuarios, instrumentos, acordes, posturas y colecciones de ejemplo.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--no-reset-passwords',
            action='store_true',
            help='No sobrescribe las contraseñas de las cuentas demo existentes.',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        reset = not options['no_reset_passwords']

        admin = self._usuario(
            'admin@chordpos.cl', 'Administrador ChordPositions',
            'Admin12345!', Usuario.Rol.ADMIN, reset,
            is_staff=True, is_superuser=True,
        )
        profesor = self._usuario(
            'profesor@chordpos.cl', 'Profesora Camila Rojas',
            'Profesor123!', Usuario.Rol.PROFESOR, reset,
        )
        estudiante = self._usuario(
            'estudiante@chordpos.cl', 'Estudiante Tomás Herrera',
            'Estudiante123!', Usuario.Rol.ESTUDIANTE, reset,
        )
        estudiante2 = self._usuario(
            'estudiante2@chordpos.cl', 'Estudiante Valentina Díaz',
            'Estudiante123!', Usuario.Rol.ESTUDIANTE, reset,
        )

        instrumentos = self._instrumentos()
        acordes = self._acordes()
        posturas = self._posturas(profesor, instrumentos, acordes)

        # Postura privada compartida con el estudiante mediante Guardian.
        privada = self._postura(
            acordes['C'], instrumentos['guitarra-acustica'],
            'Do mayor (digitación alternativa)',
            'Variante privada para trabajar la cejilla en clase.',
            'intermedio', [3, 3, 5, 5, 5, 3], [1, 1, 3, 4, 4, 2],
            cejilla=3, cejilla_desde=2, cejilla_hasta=6, posicion=3,
            es_publica=False, propietario=profesor,
        )
        assign_perm('acordes.view_postura', estudiante, privada)
        assign_perm('acordes.view_postura', estudiante2, privada)
        posturas['do-mayor-privada'] = privada

        self._canciones(profesor)
        self._colecciones(profesor, estudiante, posturas)
        self._favoritos(estudiante, posturas)

        self.stdout.write(self.style.SUCCESS('Datos demo cargados correctamente.'))
        self.stdout.write(
            'Cuentas: admin@chordpos.cl / Admin12345!  |  '
            'profesor@chordpos.cl / Profesor123!  |  '
            'estudiante@chordpos.cl / Estudiante123!'
        )
        self.stdout.write(
            f'Resumen: {Instrumento.objects.count()} instrumentos, '
            f'{Acorde.objects.count()} acordes, '
            f'{Postura.objects.count()} posturas, '
            f'{Coleccion.objects.count()} colecciones.'
        )

    def _usuario(self, email, nombre, password, rol, reset, **extra):
        usuario, creado = Usuario.objects.get_or_create(
            email=email,
            defaults={'nombre': nombre, 'rol': rol, **extra},
        )
        if creado:
            usuario.set_password(password)
        cambios = []
        if usuario.nombre != nombre:
            usuario.nombre = nombre
            cambios.append('nombre')
        if usuario.rol != rol:
            usuario.rol = rol
            cambios.append('rol')
        for campo, valor in extra.items():
            if getattr(usuario, campo) != valor:
                setattr(usuario, campo, valor)
                cambios.append(campo)
        if reset:
            usuario.set_password(password)
            cambios.append('password')
        if cambios:
            usuario.save()
        return usuario

    def _instrumentos(self):
        datos = [
            {
                'nombre': 'Guitarra acústica', 'slug': 'guitarra-acustica',
                'cuerdas': 6, 'afinacion': ['E', 'A', 'D', 'G', 'B', 'E'],
                'icono': '🎸', 'orden': 1,
                'descripcion': 'Guitarra de cuerdas de nylon o acero.',
            },
            {
                'nombre': 'Guitarra eléctrica', 'slug': 'guitarra-electrica',
                'cuerdas': 6, 'afinacion': ['E', 'A', 'D', 'G', 'B', 'E'],
                'icono': '🎸', 'orden': 2,
                'descripcion': 'Guitarra de cuerdas de acero con pastillas.',
            },
            {
                'nombre': 'Ukelele', 'slug': 'ukelele',
                'cuerdas': 4, 'afinacion': ['G', 'C', 'E', 'A'],
                'icono': '🎶', 'orden': 3,
                'descripcion': 'Ukelele soprano con afinación estándar.',
            },
            {
                'nombre': 'Bajo eléctrico', 'slug': 'bajo-electrico',
                'cuerdas': 4, 'afinacion': ['E', 'A', 'D', 'G'],
                'icono': '🎵', 'orden': 4,
                'descripcion': 'Bajo de cuatro cuerdas.',
            },
        ]
        resultado = {}
        for dato in datos:
            slug = dato.pop('slug')
            instrumento, _ = Instrumento.objects.update_or_create(
                nombre=dato['nombre'],
                defaults={**dato, 'slug': slug, 'activo': True},
            )
            resultado[slug] = instrumento
        return resultado

    def _acordes(self):
        datos = [
            ('C', 'C', 'mayor', '1 - 3 - 5', 'Do mayor'),
            ('Cm', 'C', 'menor', '1 - ♭3 - 5', 'Do menor'),
            ('C7', 'C', 'septima', '1 - 3 - 5 - ♭7', 'Do séptima'),
            ('Cmaj7', 'C', 'mayor_septima', '1 - 3 - 5 - 7', 'Do mayor séptima'),
            ('D', 'D', 'mayor', '1 - 3 - 5', 'Re mayor'),
            ('Dm', 'D', 'menor', '1 - ♭3 - 5', 'Re menor'),
            ('D7', 'D', 'septima', '1 - 3 - 5 - ♭7', 'Re séptima'),
            ('E', 'E', 'mayor', '1 - 3 - 5', 'Mi mayor'),
            ('Em', 'E', 'menor', '1 - ♭3 - 5', 'Mi menor'),
            ('E7', 'E', 'septima', '1 - 3 - 5 - ♭7', 'Mi séptima'),
            ('F', 'F', 'mayor', '1 - 3 - 5', 'Fa mayor'),
            ('Fm', 'F', 'menor', '1 - ♭3 - 5', 'Fa menor'),
            ('F7', 'F', 'septima', '1 - 3 - 5 - ♭7', 'Fa séptima'),
            ('G', 'G', 'mayor', '1 - 3 - 5', 'Sol mayor'),
            ('Gm', 'G', 'menor', '1 - ♭3 - 5', 'Sol menor'),
            ('G7', 'G', 'septima', '1 - 3 - 5 - ♭7', 'Sol séptima'),
            ('A', 'A', 'mayor', '1 - 3 - 5', 'La mayor'),
            ('Am', 'A', 'menor', '1 - ♭3 - 5', 'La menor'),
            ('A7', 'A', 'septima', '1 - 3 - 5 - ♭7', 'La séptima'),
            ('B', 'B', 'mayor', '1 - 3 - 5', 'Si mayor'),
            ('Bm', 'B', 'menor', '1 - ♭3 - 5', 'Si menor'),
            ('B7', 'B', 'septima', '1 - 3 - 5 - ♭7', 'Si séptima'),
            ('C#m', 'C#', 'menor', '1 - ♭3 - 5', 'Do sostenido menor'),
            ('F#m', 'F#', 'menor', '1 - ♭3 - 5', 'Fa sostenido menor'),
            ('Bb', 'Bb', 'mayor', '1 - 3 - 5', 'Si bemol mayor'),
            ('Bb7', 'Bb', 'septima', '1 - 3 - 5 - ♭7', 'Si bemol séptima'),
        ]
        resultado = {}
        for nombre, fundamental, calidad, formula, descripcion in datos:
            acorde, _ = Acorde.objects.update_or_create(
                nombre=nombre,
                defaults={
                    'fundamental': fundamental,
                    'calidad': calidad,
                    'formula': formula,
                    'descripcion': descripcion,
                    'activo': True,
                },
            )
            resultado[nombre] = acorde
        return resultado

    def _posturas(self, propietario, instrumentos, acordes):
        guitarra = instrumentos['guitarra-acustica']
        ukelele = instrumentos['ukelele']
        bajo = instrumentos['bajo-electrico']
        datos = [
            # Guitarra: acordes abiertos
            ('C', 'Do mayor abierto', 'La postura más común para empezar.',
             'principiante', [-1, 3, 2, 0, 1, 0], [0, 3, 2, 0, 1, 0], 1, 0, None, None),
            ('G', 'Sol mayor abierto', 'Postura abierta de tres dedos.',
             'principiante', [3, 2, 0, 0, 0, 3], [2, 1, 0, 0, 0, 3], 1, 0, None, None),
            ('D', 'Re mayor abierto', 'Triángulo en los tres primeros trastes.',
             'principiante', [-1, -1, 0, 2, 3, 2], [0, 0, 0, 1, 3, 2], 1, 0, None, None),
            ('A', 'La mayor abierto', 'Tres dedos juntos en el segundo traste.',
             'principiante', [-1, 0, 2, 2, 2, 0], [0, 0, 1, 2, 3, 0], 1, 0, None, None),
            ('E', 'Mi mayor abierto', 'Postura base para muchos acordes con cejilla.',
             'principiante', [0, 2, 2, 1, 0, 0], [0, 2, 3, 1, 0, 0], 1, 0, None, None),
            ('Am', 'La menor abierto', 'Un dedo y dos cuerdas al aire.',
             'principiante', [-1, 0, 2, 2, 1, 0], [0, 0, 2, 3, 1, 0], 1, 0, None, None),
            ('Em', 'Mi menor abierto', 'Dos dedos, ideal para principiantes.',
             'principiante', [0, 2, 2, 0, 0, 0], [0, 2, 3, 0, 0, 0], 1, 0, None, None),
            ('Dm', 'Re menor abierto', 'Requiere estirar un poco la mano.',
             'principiante', [-1, -1, 0, 2, 3, 1], [0, 0, 0, 2, 3, 1], 1, 0, None, None),
            ('C7', 'Do séptima abierto', 'Do mayor con el meñique en el tercer traste.',
             'intermedio', [-1, 3, 2, 3, 1, 0], [0, 3, 2, 4, 1, 0], 1, 0, None, None),
            ('G7', 'Sol séptima abierto', 'Sol mayor con un dedo adicional.',
             'principiante', [3, 2, 0, 0, 0, 1], [3, 2, 0, 0, 0, 1], 1, 0, None, None),
            ('A7', 'La séptima abierto', 'La mayor con la segunda cuerda al aire.',
             'principiante', [-1, 0, 2, 0, 2, 0], [0, 0, 2, 0, 3, 0], 1, 0, None, None),
            ('E7', 'Mi séptima abierto', 'Mi mayor con el dedo índice en el primer traste.',
             'principiante', [0, 2, 0, 1, 0, 0], [0, 2, 0, 1, 0, 0], 1, 0, None, None),
            ('D7', 'Re séptima abierto', 'Re mayor con el dedo índice en el primer traste.',
             'principiante', [-1, -1, 0, 2, 1, 2], [0, 0, 0, 2, 1, 3], 1, 0, None, None),
            ('B7', 'Si séptima abierto', 'Postura compacta de cuatro dedos.',
             'intermedio', [-1, 2, 1, 2, 0, 2], [0, 2, 1, 3, 0, 4], 1, 0, None, None),
            # Guitarra: cejillas
            ('F', 'Fa mayor con cejilla', 'Cejilla completa en el primer traste.',
             'intermedio', [1, 3, 3, 2, 1, 1], [1, 3, 4, 2, 1, 1], 1, 1, 1, 6),
            ('Bm', 'Si menor con cejilla', 'Cejilla en el segundo traste.',
             'intermedio', [-1, 2, 4, 4, 3, 2], [0, 1, 3, 4, 2, 1], 1, 2, 2, 6),
            ('Bb', 'Si bemol con cejilla', 'Cejilla en el primer traste, desde la quinta cuerda.',
             'intermedio', [-1, 1, 3, 3, 3, 1], [0, 1, 3, 3, 3, 1], 1, 1, 2, 6),
            ('C#m', 'Do sostenido menor con cejilla', 'Cejilla en el cuarto traste.',
             'avanzado', [-1, 4, 6, 6, 5, 4], [0, 1, 3, 4, 2, 1], 4, 4, 2, 6),
            ('F#m', 'Fa sostenido menor con cejilla', 'Cejilla en el segundo traste.',
             'avanzado', [2, 4, 4, 2, 2, 2], [1, 3, 4, 1, 1, 1], 2, 2, 1, 6),
            ('C', 'Do mayor con cejilla en 3', 'Do mayor con forma de La mayor.',
             'avanzado', [-1, 3, 5, 5, 5, 3], [0, 1, 3, 3, 3, 1], 3, 3, 2, 6),
            # Ukelele
            ('C', 'Do mayor en ukelele', 'La postura más simple del ukelele.',
             'principiante', [0, 0, 0, 3], [0, 0, 0, 3], 1, 0, None, None),
            ('G', 'Sol mayor en ukelele', 'Postura abierta de tres dedos.',
             'principiante', [0, 2, 3, 2], [0, 1, 3, 2], 1, 0, None, None),
            ('Am', 'La menor en ukelele', 'Un solo dedo en la primera cuerda.',
             'principiante', [2, 0, 0, 0], [2, 0, 0, 0], 1, 0, None, None),
            ('F', 'Fa mayor en ukelele', 'Postura de dos dedos.',
             'principiante', [2, 0, 1, 0], [2, 0, 1, 0], 1, 0, None, None),
            ('D', 'Re mayor en ukelele', 'Tres dedos en el segundo traste.',
             'intermedio', [2, 2, 2, 0], [1, 2, 3, 0], 1, 0, None, None),
            ('Em', 'Mi menor en ukelele', 'Requiere estirar los dedos.',
             'intermedio', [0, 4, 3, 2], [0, 4, 3, 2], 1, 0, None, None),
            # Bajo
            ('C', 'Do mayor (arpegio) en bajo', 'Arpegio de Do mayor en cuatro cuerdas.',
             'principiante', [0, 3, 2, 0], [0, 3, 2, 0], 1, 0, None, None),
            ('G', 'Sol mayor (arpegio) en bajo', 'Arpegio de Sol mayor desde la cuarta cuerda.',
             'principiante', [3, 0, 0, 0], [3, 0, 0, 0], 1, 0, None, None),
            ('Am', 'La menor (arpegio) en bajo', 'Arpegio de La menor en cuatro cuerdas.',
             'intermedio', [0, 0, 2, 0], [0, 0, 2, 0], 1, 0, None, None),
        ]

        resultado = {}
        for (
            acorde_nombre, nombre, descripcion, dificultad, trastes, dedos,
            posicion, cejilla, desde, hasta,
        ) in datos:
            if acorde_nombre in ('C', 'G', 'Am') and nombre.endswith('en ukelele'):
                instrumento = ukelele
            elif 'en ukelele' in nombre:
                instrumento = ukelele
            elif 'en bajo' in nombre:
                instrumento = bajo
            else:
                instrumento = guitarra

            postura = self._postura(
                acordes[acorde_nombre], instrumento, nombre, descripcion,
                dificultad, trastes, dedos, cejilla, desde, hasta, posicion,
                True, propietario,
            )
            clave = f'{acorde_nombre}-{instrumento.slug}-{nombre}'.lower()
            resultado[clave] = postura
            # Alias cortos para las colecciones.
            resultado.setdefault(f'{acorde_nombre}-{instrumento.slug}', postura)
        resultado['do-mayor-privada'] = None
        return resultado

    def _postura(
        self, acorde, instrumento, nombre, descripcion, dificultad, trastes,
        dedos, cejilla, cejilla_desde, cejilla_hasta, posicion, es_publica,
        propietario,
    ):
        postura, creado = Postura.objects.get_or_create(
            acorde=acorde,
            instrumento=instrumento,
            nombre=nombre,
            propietario=propietario,
            defaults={
                'descripcion': descripcion,
                'dificultad': dificultad,
                'trastes': trastes,
                'dedos': dedos,
                'cejilla': cejilla,
                'cejilla_desde': cejilla_desde,
                'cejilla_hasta': cejilla_hasta,
                'posicion': posicion,
                'es_publica': es_publica,
            },
        )
        if not creado:
            postura.descripcion = descripcion
            postura.dificultad = dificultad
            postura.trastes = trastes
            postura.dedos = dedos
            postura.cejilla = cejilla
            postura.cejilla_desde = cejilla_desde
            postura.cejilla_hasta = cejilla_hasta
            postura.posicion = posicion
            postura.es_publica = es_publica
            postura.save()
        for accion in ('view', 'change', 'delete'):
            assign_perm(f'acordes.{accion}_postura', propietario, postura)
        return postura

    def _canciones(self, propietario):
        datos = [
            {
                'titulo': 'Ritmo I - V - vi - IV',
                'artista': 'Ejercicio de clase',
                'genero': 'Pop',
                'tonalidad': 'C',
                'bpm': 85,
                'progresion': ['C', 'G', 'Am', 'F'],
                'descripcion': 'La progresión más usada en la música popular.',
            },
            {
                'titulo': 'Estrellita',
                'artista': 'Tradicional',
                'genero': 'Infantil',
                'tonalidad': 'C',
                'bpm': 90,
                'progresion': ['C', 'C', 'G', 'G', 'A', 'A', 'G'],
                'descripcion': 'Melodía tradicional para practicar el cambio de acordes.',
            },
            {
                'titulo': 'Blues básico en A',
                'artista': 'Tradicional',
                'genero': 'Blues',
                'tonalidad': 'A',
                'bpm': 90,
                'progresion': ['A', 'A', 'A', 'A', 'D', 'D', 'A', 'A', 'E', 'D', 'A', 'E'],
                'descripcion': 'Estructura de doce compases para improvisar.',
            },
            {
                'titulo': 'Círculo de Do',
                'artista': 'Ejercicio de clase',
                'genero': 'Ejercicio',
                'tonalidad': 'C',
                'bpm': 70,
                'progresion': ['C', 'Am', 'Dm', 'G', 'C'],
                'descripcion': 'Progresión para trabajar la digitación y el ritmo.',
            },
            {
                'titulo': 'Himno a la Alegría',
                'artista': 'Ludwig van Beethoven',
                'genero': 'Clásica',
                'tonalidad': 'C',
                'bpm': 100,
                'progresion': ['C', 'G', 'Am', 'F', 'C', 'G', 'C'],
                'descripcion': 'Adaptación sencilla de la melodía de la Novena Sinfonía.',
            },
        ]
        for dato in datos:
            cancion, creado = Cancion.objects.get_or_create(
                titulo=dato['titulo'], propietario=propietario,
                defaults={**dato, 'es_publica': True},
            )
            if not creado:
                for campo, valor in dato.items():
                    setattr(cancion, campo, valor)
                cancion.es_publica = True
                cancion.save()
            for accion in ('view', 'change', 'delete'):
                assign_perm(f'acordes.{accion}_cancion', propietario, cancion)

    def _colecciones(self, profesor, estudiante, posturas):
        def buscar(acorde, instrumento='guitarra-acustica'):
            return posturas.get(f'{acorde}-{instrumento}')

        rutina = Coleccion.objects.get_or_create(
            propietario=profesor,
            nombre='Rutina principiante',
            defaults={
                'descripcion': 'Acordes abiertos para las primeras clases.',
                'es_publica': True,
            },
        )[0]
        rutina.es_publica = True
        rutina.descripcion = 'Acordes abiertos para las primeras clases.'
        rutina.save()
        for acorde in ('C', 'G', 'D', 'A', 'Em', 'Am'):
            postura = buscar(acorde)
            if postura:
                rutina.posturas.add(postura)
        self._permisos_coleccion(profesor, rutina)

        barras = Coleccion.objects.get_or_create(
            propietario=profesor,
            nombre='Acordes con cejilla',
            defaults={
                'descripcion': 'Posturas para trabajar la fuerza de la mano.',
                'es_publica': True,
            },
        )[0]
        barras.es_publica = True
        barras.descripcion = 'Posturas para trabajar la fuerza de la mano.'
        barras.save()
        for acorde in ('F', 'Bm', 'Bb', 'C#m', 'F#m'):
            postura = buscar(acorde)
            if postura:
                barras.posturas.add(postura)
        self._permisos_coleccion(profesor, barras)

        privada = Coleccion.objects.get_or_create(
            propietario=profesor,
            nombre='Clase privada de cejillas',
            defaults={
                'descripcion': 'Material compartido solo con estudiantes de la clase.',
                'es_publica': False,
            },
        )[0]
        privada.es_publica = False
        privada.descripcion = 'Material compartido solo con estudiantes de la clase.'
        privada.save()
        for acorde in ('F', 'Bm'):
            postura = buscar(acorde)
            if postura:
                privada.posturas.add(postura)
        self._permisos_coleccion(profesor, privada)
        assign_perm('acordes.view_coleccion', estudiante, privada)

        propia = Coleccion.objects.get_or_create(
            propietario=estudiante,
            nombre='Mis primeras canciones',
            defaults={
                'descripcion': 'Posturas que estoy practicando esta semana.',
                'es_publica': False,
            },
        )[0]
        propia.es_publica = False
        propia.save()
        for acorde in ('C', 'G', 'Am', 'F'):
            postura = buscar(acorde)
            if postura:
                propia.posturas.add(postura)
        self._permisos_coleccion(estudiante, propia)

    def _permisos_coleccion(self, usuario, coleccion):
        for accion in ('view', 'change', 'delete'):
            assign_perm(f'acordes.{accion}_coleccion', usuario, coleccion)

    def _favoritos(self, estudiante, posturas):
        for acorde in ('C', 'G', 'Am'):
            postura = posturas.get(f'{acorde}-guitarra-acustica')
            if postura:
                Favorito.objects.get_or_create(usuario=estudiante, postura=postura)
