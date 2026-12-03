from rest_framework.permissions import SAFE_METHODS, BasePermission


class EsAdmin(BasePermission):
    """Solo administradores (staff) pueden acceder."""

    message = 'Solo un administrador puede realizar esta acción.'

    def has_permission(self, request, view):
        usuario = request.user
        return bool(usuario and usuario.is_authenticated and usuario.is_staff)


class PuedeCrearPostura(BasePermission):
    """Profesores y administradores crean posturas."""

    message = 'Solo un profesor o administrador puede crear posturas.'

    def has_permission(self, request, view):
        usuario = request.user
        return bool(
            usuario
            and usuario.is_authenticated
            and (usuario.is_staff or getattr(usuario, 'es_profesor', False))
        )


class PuedeVerPostura(BasePermission):
    """Lectura pública o compartida; escritura del dueño o permiso Guardian."""

    message = 'No tienes acceso a esta postura.'

    def has_object_permission(self, request, view, obj):
        usuario = request.user
        if usuario.is_staff or obj.propietario_id == usuario.id:
            return True
        if request.method in SAFE_METHODS:
            return bool(
                obj.es_publica
                or usuario.has_perm('acordes.view_postura', obj)
            )
        if request.method == 'DELETE':
            return usuario.has_perm('acordes.delete_postura', obj)
        return usuario.has_perm('acordes.change_postura', obj)


class PuedeEditarPostura(BasePermission):
    """Solo el propietario, un administrador o quien tenga change_postura."""

    message = 'Solo el propietario puede modificar esta postura.'

    def has_object_permission(self, request, view, obj):
        usuario = request.user
        if usuario.is_staff or obj.propietario_id == usuario.id:
            return True
        return usuario.has_perm('acordes.change_postura', obj)


class PuedeGestionarColeccion(BasePermission):
    """Lectura pública o compartida; escritura del dueño o Guardian."""

    message = 'No tienes acceso a esta colección.'

    def has_object_permission(self, request, view, obj):
        usuario = request.user
        if usuario.is_staff or obj.propietario_id == usuario.id:
            return True
        if request.method in SAFE_METHODS:
            return bool(
                obj.es_publica
                or usuario.has_perm('acordes.view_coleccion', obj)
            )
        if request.method == 'DELETE':
            return usuario.has_perm('acordes.delete_coleccion', obj)
        return usuario.has_perm('acordes.change_coleccion', obj)


class PuedeGestionarCancion(BasePermission):
    """Lectura pública; escritura del dueño, profesor o administrador."""

    message = 'No tienes acceso a esta canción.'

    def has_object_permission(self, request, view, obj):
        usuario = request.user
        if usuario.is_staff or obj.propietario_id == usuario.id:
            return True
        if request.method in SAFE_METHODS:
            return bool(
                obj.es_publica
                or usuario.has_perm('acordes.view_cancion', obj)
            )
        if request.method == 'DELETE':
            return usuario.has_perm('acordes.delete_cancion', obj)
        return usuario.has_perm('acordes.change_cancion', obj)


class EsPropietarioFavorito(BasePermission):
    """Un favorito solo lo ve y administra su dueño."""

    message = 'No tienes acceso a este favorito.'

    def has_object_permission(self, request, view, obj):
        return obj.usuario_id == request.user.id
