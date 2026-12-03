from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.text import slugify

from .diagram import generar_diagrama_svg


class Instrumento(models.Model):
    """Instrumento de cuerdas con su afinación estándar."""

    nombre = models.CharField('Nombre', max_length=80, unique=True)
    slug = models.SlugField('Slug', max_length=100, unique=True, blank=True)
    descripcion = models.TextField('Descripción', blank=True)
    cuerdas = models.PositiveSmallIntegerField('Cantidad de cuerdas', default=6)
    afinacion = models.JSONField(
        'Afinación',
        default=list,
        help_text='Notas de la cuerda más grave a la más aguda.',
    )
    icono = models.CharField('Icono', max_length=10, default='🎸')
    activo = models.BooleanField('Activo', default=True)
    orden = models.PositiveSmallIntegerField('Orden', default=0)

    class Meta:
        verbose_name = 'Instrumento'
        verbose_name_plural = 'Instrumentos'
        ordering = ['orden', 'nombre']

    def __str__(self):
        return self.nombre

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.nombre)
        super().save(*args, **kwargs)

    @property
    def afinacion_texto(self):
        return ' · '.join(str(nota) for nota in (self.afinacion or []))


class Acorde(models.Model):
    """Acorde musical, por ejemplo C, Am, F#m7 o Bb7."""

    class Calidad(models.TextChoices):
        MAYOR = 'mayor', 'Mayor'
        MENOR = 'menor', 'Menor'
        SEPTIMA = 'septima', 'Séptima'
        MAYOR_SEPTIMA = 'mayor_septima', 'Mayor séptima'
        MENOR_SEPTIMA = 'menor_septima', 'Menor séptima'
        DISMINUIDO = 'disminuido', 'Disminuido'
        AUMENTADO = 'aumentado', 'Aumentado'
        SUSPENDIDO = 'suspendido', 'Suspendido'

    nombre = models.CharField('Nombre', max_length=20, unique=True)
    slug = models.SlugField('Slug', max_length=60, unique=True, blank=True)
    fundamental = models.CharField('Fundamental', max_length=5, blank=True)
    calidad = models.CharField(
        'Calidad', max_length=20, choices=Calidad.choices, default=Calidad.MAYOR
    )
    formula = models.CharField(
        'Fórmula',
        max_length=80,
        blank=True,
        help_text='Por ejemplo: 1 - 3 - 5.',
    )
    descripcion = models.TextField('Descripción', blank=True)
    activo = models.BooleanField('Activo', default=True)

    class Meta:
        verbose_name = 'Acorde'
        verbose_name_plural = 'Acordes'
        ordering = ['nombre']

    def __str__(self):
        return self.nombre

    def save(self, *args, **kwargs):
        if not self.slug:
            base = self.nombre.replace('#', ' sostenido ').replace('♭', ' bemol ')
            self.slug = slugify(base)
        super().save(*args, **kwargs)


class Postura(models.Model):
    """Posición concreta de un acorde en un instrumento."""

    class Dificultad(models.TextChoices):
        PRINCIPIANTE = 'principiante', 'Principiante'
        INTERMEDIO = 'intermedio', 'Intermedio'
        AVANZADO = 'avanzado', 'Avanzado'

    acorde = models.ForeignKey(
        Acorde, on_delete=models.CASCADE, related_name='posturas'
    )
    instrumento = models.ForeignKey(
        Instrumento, on_delete=models.CASCADE, related_name='posturas'
    )
    nombre = models.CharField('Nombre de la postura', max_length=120)
    descripcion = models.TextField('Descripción', blank=True)
    dificultad = models.CharField(
        'Dificultad',
        max_length=20,
        choices=Dificultad.choices,
        default=Dificultad.PRINCIPIANTE,
    )
    trastes = models.JSONField(
        'Trastes',
        default=list,
        help_text='De la cuerda más grave a la más aguda: -1 apagada, 0 al aire.',
    )
    dedos = models.JSONField(
        'Dedos',
        default=list,
        help_text='0 sin dedo, 1 índice, 2 medio, 3 anular, 4 meñique.',
    )
    cejilla = models.PositiveSmallIntegerField(
        'Cejilla (traste)', default=0, help_text='0 si no tiene cejilla.'
    )
    cejilla_desde = models.PositiveSmallIntegerField(
        'Cejilla desde cuerda', null=True, blank=True
    )
    cejilla_hasta = models.PositiveSmallIntegerField(
        'Cejilla hasta cuerda', null=True, blank=True
    )
    posicion = models.PositiveSmallIntegerField(
        'Traste base', default=1, help_text='Primer traste que muestra el diagrama.'
    )
    es_publica = models.BooleanField('Pública', default=True)
    propietario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='posturas_creadas',
    )
    creado = models.DateTimeField('Creado', auto_now_add=True)
    actualizado = models.DateTimeField('Actualizado', auto_now=True)

    class Meta:
        verbose_name = 'Postura'
        verbose_name_plural = 'Posturas'
        ordering = ['acorde__nombre', 'dificultad', 'nombre']
        constraints = [
            models.UniqueConstraint(
                fields=['acorde', 'instrumento', 'nombre', 'propietario'],
                name='postura_unica_por_propietario',
            )
        ]

    def __str__(self):
        return f'{self.acorde.nombre} · {self.nombre} ({self.instrumento.nombre})'

    def clean(self):
        errores = {}
        cuerdas = self.instrumento.cuerdas if self.instrumento_id else 0
        trastes = self.trastes or []
        dedos = self.dedos or []

        if not isinstance(trastes, list) or len(trastes) != cuerdas:
            errores['trastes'] = (
                f'Debes indicar exactamente {cuerdas} valores, uno por cuerda.'
            )
        else:
            for valor in trastes:
                if not isinstance(valor, int) or valor < -1 or valor > 24:
                    errores['trastes'] = (
                        'Cada traste debe ser -1 (apagada), 0 (al aire) o un '
                        'número entre 1 y 24.'
                    )
                    break
            if all(valor == -1 for valor in trastes):
                errores['trastes'] = 'La postura no puede tener todas las cuerdas apagadas.'

        if not isinstance(dedos, list) or len(dedos) != cuerdas:
            errores['dedos'] = (
                f'Debes indicar exactamente {cuerdas} dedos, uno por cuerda.'
            )
        else:
            for valor in dedos:
                if not isinstance(valor, int) or valor < 0 or valor > 4:
                    errores['dedos'] = 'Cada dedo debe estar entre 0 y 4.'
                    break

        if self.posicion < 1 or self.posicion > 24:
            errores['posicion'] = 'La posición debe estar entre 1 y 24.'
        elif isinstance(trastes, list) and any(
            isinstance(valor, int) and valor > 0 and valor < self.posicion
            for valor in trastes
        ):
            errores['posicion'] = (
                'La posición no puede ser mayor que el traste más bajo de la postura.'
            )

        if self.cejilla:
            if self.cejilla > 24:
                errores['cejilla'] = 'La cejilla debe estar entre 1 y 24.'
            if not self.cejilla_desde or not self.cejilla_hasta:
                errores['cejilla_desde'] = (
                    'Indica desde y hasta qué cuerda va la cejilla.'
                )
            else:
                if not (1 <= self.cejilla_desde <= cuerdas):
                    errores['cejilla_desde'] = 'La cuerda inicial no es válida.'
                if not (1 <= self.cejilla_hasta <= cuerdas):
                    errores['cejilla_hasta'] = 'La cuerda final no es válida.'
                if self.cejilla_desde > self.cejilla_hasta:
                    errores['cejilla_desde'] = (
                        'La cuerda inicial debe ser menor o igual a la final.'
                    )
        else:
            self.cejilla_desde = None
            self.cejilla_hasta = None

        if errores:
            raise ValidationError(errores)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def diagrama_svg(self):
        return generar_diagrama_svg(self)

    @property
    def resumen_trastes(self):
        return ' '.join(str(valor) for valor in (self.trastes or []))


class Cancion(models.Model):
    """Canción con una progresión de acordes para practicar."""

    titulo = models.CharField('Título', max_length=150)
    artista = models.CharField('Artista', max_length=150, blank=True)
    genero = models.CharField('Género', max_length=80, blank=True)
    tonalidad = models.CharField('Tonalidad', max_length=20, blank=True)
    bpm = models.PositiveSmallIntegerField('BPM', default=90)
    progresion = models.JSONField(
        'Progresión',
        default=list,
        help_text='Lista de acordes, por ejemplo ["C", "G", "Am", "F"].',
    )
    descripcion = models.TextField('Descripción', blank=True)
    es_publica = models.BooleanField('Pública', default=True)
    propietario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='canciones_creadas',
    )
    creado = models.DateTimeField('Creada', auto_now_add=True)
    actualizado = models.DateTimeField('Actualizada', auto_now=True)

    class Meta:
        verbose_name = 'Canción'
        verbose_name_plural = 'Canciones'
        ordering = ['titulo']

    def __str__(self):
        return f'{self.titulo} — {self.artista}' if self.artista else self.titulo

    def clean(self):
        if not isinstance(self.progresion, list) or not self.progresion:
            raise ValidationError(
                {'progresion': 'Agrega al menos un acorde a la progresión.'}
            )
        if any(not isinstance(acorde, str) or not acorde.strip() for acorde in self.progresion):
            raise ValidationError(
                {'progresion': 'Todos los acordes deben ser textos no vacíos.'}
            )
        if not (30 <= self.bpm <= 300):
            raise ValidationError({'bpm': 'El BPM debe estar entre 30 y 300.'})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class Coleccion(models.Model):
    """Colección personal de posturas que puede compartirse con otros usuarios."""

    nombre = models.CharField('Nombre', max_length=120)
    descripcion = models.TextField('Descripción', blank=True)
    propietario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='colecciones',
    )
    es_publica = models.BooleanField('Pública', default=False)
    posturas = models.ManyToManyField(
        Postura, related_name='colecciones', blank=True
    )
    creada = models.DateTimeField('Creada', auto_now_add=True)
    actualizada = models.DateTimeField('Actualizada', auto_now=True)

    class Meta:
        verbose_name = 'Colección'
        verbose_name_plural = 'Colecciones'
        ordering = ['nombre']
        constraints = [
            models.UniqueConstraint(
                fields=['propietario', 'nombre'],
                name='coleccion_unica_por_propietario',
            )
        ]

    def __str__(self):
        return f'{self.nombre} ({self.propietario.nombre})'

    @property
    def total_posturas(self):
        return self.posturas.count()


class Favorito(models.Model):
    """Postura guardada como favorita por un usuario."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='favoritos',
    )
    postura = models.ForeignKey(
        Postura, on_delete=models.CASCADE, related_name='favoritos'
    )
    creado = models.DateTimeField('Creado', auto_now_add=True)

    class Meta:
        verbose_name = 'Favorito'
        verbose_name_plural = 'Favoritos'
        ordering = ['-creado']
        constraints = [
            models.UniqueConstraint(
                fields=['usuario', 'postura'],
                name='favorito_unico_por_usuario',
            )
        ]

    def __str__(self):
        return f'{self.usuario.nombre} → {self.postura}'
