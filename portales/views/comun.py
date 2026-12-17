"""Funciones de apoyo compartidas por las vistas de portales.

La verificación de roles está en usuarios/permisos.py.
"""

from datetime import date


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
