from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(BaseUserAdmin):
    list_display = ('email', 'nombre', 'rol', 'proveedor_auth', 'activo', 'is_staff')
    list_filter = ('rol', 'proveedor_auth', 'activo', 'is_staff')
    search_fields = ('email', 'nombre')
    ordering = ('nombre',)
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Datos personales', {'fields': ('nombre', 'telefono', 'avatar_url')}),
        ('Permisos', {
            'fields': (
                'rol', 'activo', 'is_staff', 'is_superuser',
                'groups', 'user_permissions',
            )
        }),
        ('Google OAuth', {'fields': ('proveedor_auth', 'google_sub')}),
        ('Fechas', {'fields': ('fecha_registro', 'ultimo_acceso', 'last_login')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'nombre', 'rol', 'password1', 'password2'),
        }),
    )
    readonly_fields = ('fecha_registro', 'ultimo_acceso', 'last_login')
