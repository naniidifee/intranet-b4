"""Control de acceso por rol."""

from functools import wraps

from django.core.exceptions import PermissionDenied


def tiene_rol(usuario, *roles):
    """True si el perfil del usuario tiene alguno de los roles.
    El superusuario siempre cuenta como Administrador."""
    if "Administrador" in roles and usuario.is_superuser:
        return True

    try:
        return usuario.perfil.rol.nombre in roles
    except AttributeError:
        return False


def es_administrador(usuario):
    return tiene_rol(usuario, "Administrador")


def rol_requerido(*roles):
    """Responde 403 si el usuario no tiene uno de los roles.
    Se usa debajo de @login_required."""
    def decorador(vista):
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            if not tiene_rol(request.user, *roles):
                raise PermissionDenied
            return vista(request, *args, **kwargs)
        return envoltura
    return decorador
