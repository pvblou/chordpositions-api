from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.db import models


class UsuarioManager(BaseUserManager):
    """Gestor de usuarios basado en correo electrónico."""

    def create_user(self, email, nombre, password=None, **extra_fields):
        if not email:
            raise ValueError('El correo electrónico es obligatorio.')
        if not nombre:
            raise ValueError('El nombre es obligatorio.')
        email = self.normalize_email(email).lower()
        usuario = self.model(email=email, nombre=nombre, **extra_fields)
        usuario.set_password(password)
        usuario.save(using=self._db)
        return usuario

    def create_superuser(self, email, nombre, password=None, **extra_fields):
        extra_fields.setdefault('rol', Usuario.Rol.ADMIN)
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('activo', True)
        if extra_fields.get('is_staff') is not True:
            raise ValueError('El superusuario debe tener is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('El superusuario debe tener is_superuser=True.')
        return self.create_user(email, nombre, password, **extra_fields)


class Usuario(AbstractBaseUser, PermissionsMixin):
    """Usuario de ChordPositions: administrador, profesor o estudiante."""

    class Rol(models.TextChoices):
        ADMIN = 'admin', 'Administrador'
        PROFESOR = 'profesor', 'Profesor'
        ESTUDIANTE = 'estudiante', 'Estudiante'

    class Proveedor(models.TextChoices):
        LOCAL = 'local', 'Correo y contraseña'
        GOOGLE = 'google', 'Google OAuth'

    email = models.EmailField('Correo electrónico', unique=True, max_length=150)
    nombre = models.CharField('Nombre completo', max_length=120)
    telefono = models.CharField('Teléfono', max_length=20, blank=True)
    avatar_url = models.URLField('Avatar', max_length=500, blank=True)
    rol = models.CharField(
        'Rol', max_length=20, choices=Rol.choices, default=Rol.ESTUDIANTE
    )
    proveedor_auth = models.CharField(
        'Proveedor de autenticación',
        max_length=20,
        choices=Proveedor.choices,
        default=Proveedor.LOCAL,
    )
    google_sub = models.CharField(
        'Identificador de Google',
        max_length=255,
        unique=True,
        null=True,
        blank=True,
    )
    activo = models.BooleanField('Activo', default=True)
    is_staff = models.BooleanField('Acceso al admin', default=False)
    fecha_registro = models.DateTimeField('Fecha de registro', auto_now_add=True)
    ultimo_acceso = models.DateTimeField('Último acceso', null=True, blank=True)

    objects = UsuarioManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['nombre']

    class Meta:
        verbose_name = 'Usuario'
        verbose_name_plural = 'Usuarios'
        ordering = ['nombre']

    def __str__(self):
        return f'{self.nombre} <{self.email}>'

    @property
    def is_active(self):
        return self.activo

    @property
    def es_admin(self):
        return self.rol == self.Rol.ADMIN or self.is_staff

    @property
    def es_profesor(self):
        return self.rol == self.Rol.PROFESOR

    @property
    def es_estudiante(self):
        return self.rol == self.Rol.ESTUDIANTE

    @property
    def puede_crear_posturas(self):
        return self.es_admin or self.es_profesor

    def get_full_name(self):
        return self.nombre

    def get_short_name(self):
        return self.nombre.split()[0] if self.nombre else self.email
