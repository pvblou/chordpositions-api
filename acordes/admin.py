from django.contrib import admin

from .models import Acorde, Cancion, Coleccion, Favorito, Instrumento, Postura


@admin.register(Instrumento)
class InstrumentoAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'cuerdas', 'afinacion_texto', 'activo', 'orden')
    list_filter = ('activo', 'cuerdas')
    search_fields = ('nombre',)
    prepopulated_fields = {'slug': ('nombre',)}


@admin.register(Acorde)
class AcordeAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'fundamental', 'calidad', 'activo')
    list_filter = ('calidad', 'activo')
    search_fields = ('nombre', 'fundamental')
    prepopulated_fields = {'slug': ('nombre',)}


@admin.register(Postura)
class PosturaAdmin(admin.ModelAdmin):
    list_display = (
        'nombre', 'acorde', 'instrumento', 'dificultad', 'es_publica',
        'propietario',
    )
    list_filter = ('dificultad', 'es_publica', 'instrumento')
    search_fields = ('nombre', 'acorde__nombre', 'instrumento__nombre')
    autocomplete_fields = ('acorde', 'instrumento', 'propietario')
    readonly_fields = ('creado', 'actualizado')


@admin.register(Cancion)
class CancionAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'artista', 'tonalidad', 'bpm', 'es_publica')
    list_filter = ('genero', 'es_publica')
    search_fields = ('titulo', 'artista')


@admin.register(Coleccion)
class ColeccionAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'propietario', 'es_publica', 'total_posturas')
    list_filter = ('es_publica',)
    search_fields = ('nombre', 'propietario__email')
    filter_horizontal = ('posturas',)
    autocomplete_fields = ('propietario',)

    @admin.display(description='Posturas')
    def total_posturas(self, obj):
        return obj.posturas.count()


@admin.register(Favorito)
class FavoritoAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'postura', 'creado')
    search_fields = ('usuario__email', 'postura__nombre')
    autocomplete_fields = ('usuario', 'postura')
