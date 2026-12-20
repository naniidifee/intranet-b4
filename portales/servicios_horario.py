"""Servicios para armar la grilla de horarios (bloques x días).

Antes esta lógica estaba copiada casi igual en la vista del estudiante
y en la gestión de horarios del administrador.
"""

from datetime import date, datetime

from .models import ClaseHorario


# ===== Horas reales de una clase =====
# Una clase puede ocupar el bloque completo o solo una mitad.
# Devuelve (hora_inicio, hora_fin) según el segmento de la clase.
def horas_de_clase(bloque, segmento):
    inicio = datetime.combine(date.today(), bloque.hora_inicio)
    termino = datetime.combine(date.today(), bloque.hora_fin)
    mitad = inicio + (termino - inicio) / 2

    if segmento == "primera_mitad":
        return inicio.time(), mitad.time()
    if segmento == "segunda_mitad":
        return mitad.time(), termino.time()
    return inicio.time(), termino.time()
# ===== Horas reales de una clase =====


# ===== Datos de una clase para la plantilla =====
# Convierte una ClaseHorario en el diccionario que usan las plantillas
# (tarjeta de la clase dentro de la grilla).
def datos_clase(clase, bloque):
    hora_inicio, hora_fin = horas_de_clase(bloque, clase.segmento)

    if clase.grupo != "todos":
        modalidad = "partido-grupo"
    elif clase.segmento != "completo":
        modalidad = "partido-tiempo"
    else:
        modalidad = "normal"

    return {
        "id": clase.id,
        "tipo": clase.tipo,
        "tipo_etiqueta": clase.get_tipo_display(),
        "asignatura": clase.asignatura,
        "docente": clase.docente,
        "sala": clase.sala,
        "hora_inicio": hora_inicio,
        "hora_fin": hora_fin,
        "modalidad_css": modalidad,
        "grupo_etiqueta": (
            clase.get_grupo_display() if clase.grupo != "todos" else ""
        ),
        "segmento_etiqueta": (
            clase.get_segmento_display() if clase.segmento != "completo" else ""
        ),
    }
# ===== Datos de una clase para la plantilla =====


# ===== Días de un bloque =====
# Para un bloque de clases, arma la lista de lunes a viernes con las
# clases que caen en cada día. "clases" es la lista ya consultada.
def dias_del_bloque(bloque, clases):
    dias = []
    for numero_dia, nombre_dia in ClaseHorario.DIAS:
        dias.append({
            "numero": numero_dia,
            "nombre": nombre_dia,
            "clases": [
                datos_clase(clase, bloque)
                for clase in clases
                if clase.bloque_id == bloque.id and clase.dia == numero_dia
            ],
        })
    return dias
# ===== Días de un bloque =====


# ===== Semana del docente =====
# Agrupa las clases del docente por día, en tarjetas:
# - varios cursos a la misma hora en la misma clase -> una tarjeta con todos;
# - bloques seguidos de la misma clase -> una tarjeta con el horario completo.
# "clases" viene ordenada por día y hora. Cada curso recibe un color (1 a 10).
def semana_del_docente(clases):
    codigos = sorted({clase.curso.codigo for clase in clases})
    colores = {codigo: i % 10 + 1 for i, codigo in enumerate(codigos)}

    # 1. Clases conjuntas: misma hora, asignatura, salas y grupo
    juntas = {}
    for clase in clases:
        inicio, fin = horas_de_clase(clase.bloque, clase.segmento)
        clave = (clase.dia, inicio, fin, clase.asignatura, clase.sala, clase.grupo)
        tarjeta = juntas.setdefault(clave, {
            "dia": clase.dia,
            "inicio": inicio,
            "fin": fin,
            "asignatura": clase.asignatura,
            "sala": clase.sala,
            "grupo": clase.get_grupo_display() if clase.grupo != "todos" else "",
            "cursos": [],
            "color": colores[clase.curso.codigo],
        })
        if clase.curso.codigo not in tarjeta["cursos"]:
            tarjeta["cursos"].append(clase.curso.codigo)

    # 2. Bloques seguidos: se alarga la tarjeta anterior
    dias = {numero: [] for numero, _ in ClaseHorario.DIAS}
    iguales = ("asignatura", "sala", "grupo", "cursos")
    for tarjeta in sorted(juntas.values(), key=lambda t: (t["dia"], t["inicio"], t["fin"])):
        tarjeta["cursos"].sort()
        for anterior in dias[tarjeta["dia"]]:
            if anterior["fin"] == tarjeta["inicio"] and all(
                anterior[campo] == tarjeta[campo] for campo in iguales
            ):
                anterior["fin"] = tarjeta["fin"]
                break
        else:
            dias[tarjeta["dia"]].append(tarjeta)

    return {
        "dias": [
            {"numero": numero, "nombre": nombre, "tarjetas": dias[numero]}
            for numero, nombre in ClaseHorario.DIAS
        ],
        "cursos": [{"codigo": codigo, "color": colores[codigo]} for codigo in codigos],
    }
# ===== Semana del docente =====
