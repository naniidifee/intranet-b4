"""Relación entre los nombres del horario y las cuentas de los docentes (M5).

El PDF de aSc trae los docentes como texto ("DÍAZ, MIGUEL" o "SA / JBA").
Estas funciones buscan la cuenta que corresponde a cada nombre.
"""

import re
import unicodedata

from usuarios.models import perfil

from .models import ClaseHorario


# ===== Comparar nombres =====
# Sin tildes, mayúsculas ni orden: "DÍAZ, MIGUEL" y "Miguel Diaz" son iguales.
# Las iniciales ("JBA") no se pueden adivinar: se eligen al editar el docente.
def clave_nombre(texto):
    sin_tildes = (
        unicodedata.normalize("NFD", texto or "").encode("ascii", "ignore").decode()
    )
    return tuple(sorted(sin_tildes.replace(",", " ").upper().split()))


def separar_nombres(texto):
    """"SA / JBA" -> ["SA", "JBA"]. Si al PDF le falta una barra entre las
    iniciales al cambiar de línea ("DS DT"), también las separa."""
    nombres = []
    for parte in (texto or "").split("/"):
        parte = " ".join(parte.split())
        if re.fullmatch(r"[A-ZÑ]{2,3}( [A-ZÑ]{2,3})+", parte):
            nombres += parte.split()
        elif parte:
            nombres.append(parte)
    return nombres


def claves_de(texto):
    """Claves de cada nombre de un texto como "DÍAZ, MIGUEL / SOTO, ANA"."""
    return {clave_nombre(nombre) for nombre in separar_nombres(texto)} - {()}
# ===== Comparar nombres =====


# ===== Cuentas de docentes por nombre =====
# Primero valen los nombres elegidos al editar el docente y después su nombre
# completo. Si dos docentes se llaman igual no se elige ninguno.
def cuentas_por_nombre():
    elegidos = {}
    completos = {}
    for nombre, nombres_horario, usuario_id in (
        perfil.objects
        .filter(rol__nombre="Docente", usuario__is_active=True)
        .values_list("nombre_completo", "nombres_horario", "usuario_id")
    ):
        for clave in claves_de(nombres_horario):
            elegidos[clave] = usuario_id
        completos.setdefault(clave_nombre(nombre), []).append(usuario_id)

    cuentas = {clave: ids[0] for clave, ids in completos.items() if clave and len(ids) == 1}
    cuentas.update(elegidos)
    return cuentas


def ids_docentes(texto, cuentas):
    return {cuentas[clave] for clave in claves_de(texto) if clave in cuentas}
# ===== Cuentas de docentes por nombre =====


# ===== Nombres guardados en el horario =====
# Cada nombre por separado ("SA / JBA" son dos), para elegirlos en una lista.
# No incluye los que ya eligió otro docente.
def nombres_disponibles(perfil_docente):
    ocupados = set()
    for nombres in (
        perfil.objects
        .exclude(pk=perfil_docente.pk)
        .exclude(nombres_horario="")
        .values_list("nombres_horario", flat=True)
    ):
        ocupados |= claves_de(nombres)

    textos = [perfil_docente.nombres_horario]
    textos += ClaseHorario.objects.order_by().values_list("docente", flat=True).distinct()

    nombres = {}
    for texto in textos:
        for nombre in separar_nombres(texto):
            clave = clave_nombre(nombre)
            if clave and clave not in ocupados:
                nombres.setdefault(clave, nombre)
    return sorted(nombres.values())
# ===== Nombres guardados en el horario =====


# ===== Nombres para mostrar en pantalla =====
# Sin repetir y ordenados, en dos listas: nombres ("DÍAZ, MIGUEL" se muestra
# "Miguel Díaz") e iniciales ("JBA").
def nombres_para_mostrar(textos):
    nombres, iniciales = {}, set()
    for texto in textos:
        for nombre in separar_nombres(texto):
            if re.fullmatch(r"[A-ZÑ]{2,3}", nombre):
                iniciales.add(nombre)
                continue
            apellido, coma, pila = nombre.partition(",")
            if coma and pila.strip() == "NN":  # aSc: docente aún sin definir
                nombre = f"Por asignar ({apellido.strip().capitalize()})"
            elif coma:
                nombre = f"{pila.strip()} {apellido.strip()}".title()
            nombres.setdefault(clave_nombre(nombre), nombre)
    return sorted(nombres.values()), sorted(iniciales)
# ===== Nombres para mostrar en pantalla =====


# ===== Asociar un docente con sus clases =====
# Se usa al crear o editar la cuenta: el docente ve sus clases de inmediato.
# "antes" son las claves que tenía: las clases que solo coincidían con un
# nombre que se quitó dejan de ser suyas. Devuelve cuántas clases encontró.
def claves_del_docente(usuario):
    return {clave for clave, pk in cuentas_por_nombre().items() if pk == usuario.pk}


def asociar_clases(usuario, antes=frozenset()):
    ahora = claves_del_docente(usuario)
    suyas, quitar = [], []
    for clase_id, texto in ClaseHorario.objects.order_by().values_list("pk", "docente"):
        claves = claves_de(texto)
        if claves & ahora:
            suyas.append(clase_id)
        elif claves & antes:
            quitar.append(clase_id)
    usuario.clases_docente.add(*suyas)
    usuario.clases_docente.remove(*quitar)
    return len(suyas)
# ===== Asociar un docente con sus clases =====
