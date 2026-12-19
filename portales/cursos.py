"""Niveles, especialidades y nombres de los cursos.

La lista de cursos está en el modelo Curso (M5) y se edita desde el admin.
"""

import re

ESPECIALIDADES_TP = {
    "A": "Administración",
    "B": "Turismo",
    "C": "Electricidad",
    "D": "Gastronomía",
    "E": "Electrónica",
    "F": "Programación",
    "G": "Administración",
    "H": "Turismo",
    "I": "Electricidad",
    "J": "Gastronomía",
}

NIVELES = [
    ("1", "1° Medio"),
    ("2", "2° Medio"),
    ("3", "3° Medio"),
    ("4", "4° Medio"),
]


def etiqueta_curso(codigo):
    """Convierte '3B 510' en 'B — Turismo (510)'."""
    coincidencia = re.match(
        r"^\s*([1-4])\s*([A-J])\s*(.*)$",
        codigo,
        re.IGNORECASE,
    )

    if not coincidencia:
        return codigo

    nivel, paralelo, identificador = coincidencia.groups()
    paralelo = paralelo.upper()

    if nivel in {"1", "2"}:
        especialidad = "Formación General"
    else:
        especialidad = ESPECIALIDADES_TP.get(paralelo, "Especialidad técnica")

    etiqueta = f"{paralelo} — {especialidad}"

    if identificador.strip():
        etiqueta += f" ({identificador.strip()})"

    return etiqueta


# ===== Nivel y especialidad de un curso =====
# Funciones que antes estaban repetidas en portales/views.py.
# nivel_de_curso("3B 510") -> "3"
# especialidad_de_curso("3B 510") o ("3° Medio B") -> "Turismo"
def nivel_de_curso(nombre):
    coincidencia = re.match(r"^\s*([1-4])", nombre)
    return coincidencia.group(1) if coincidencia else ""


def especialidad_de_curso(nombre):
    coincidencia = re.match(
        r"^\s*[1-4]\s*(?:°?\s*medio\s*)?([A-J])",
        nombre,
        re.IGNORECASE,
    )
    if not coincidencia:
        return "Formación General"
    return ESPECIALIDADES_TP.get(coincidencia.group(1).upper(), "Formación General")
# ===== Nivel y especialidad de un curso =====
