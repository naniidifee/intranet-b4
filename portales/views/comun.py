"""Funciones de apoyo compartidas por las vistas de portales (y noticias).

Nota: la verificación de roles se reemplazará por el decorador
@rol_requerido de usuarios/permisos.py (tarea L4 de Lucas).
"""

from datetime import date

from django.core.exceptions import PermissionDenied


# ===== Verificación de roles =====
# Revisan el rol del perfil del usuario. Si no corresponde, responden 403.
# El superusuario siempre cuenta como administrador.
def es_administrador(user):
    if user.is_superuser:
        return True

    try:
        return user.perfil.rol.nombre == "Administrador"
    except AttributeError:
        return False


def verificar_administrador(request):
    if not es_administrador(request.user):
        raise PermissionDenied


def verificar_docente(request):
    try:
        es_docente = request.user.perfil.rol.nombre == "Docente"
    except AttributeError:
        es_docente = False

    if not es_docente:
        raise PermissionDenied
# ===== Verificación de roles =====


# ===== Utilidades =====
# nombre_docente: nombre completo del perfil o, si no tiene, su RUT.
# parsear_fecha: convierte "2026-12-15" en fecha; si no es válida, None.
def nombre_docente(usuario):
    try:
        nombre = usuario.perfil.nombre_completo
    except AttributeError:
        nombre = ""
    return nombre or usuario.get_username()


def parsear_fecha(texto):
    try:
        return date.fromisoformat((texto or "").strip())
    except ValueError:
        return None
# ===== Utilidades =====
