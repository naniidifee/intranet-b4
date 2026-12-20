"""Reglas para reservar un espacio, comparando con el horario de clases.

Las usan tres partes del sistema, para que todas respondan lo mismo:
- la grilla que ve el docente (views/reservas.py),
- el formulario que recibe la solicitud (forms.py),
- la aprobación del administrador (views/reservas.py).
"""

from .models import ClaseHorario, ReservaEspacio


# ===== Horas que se cruzan =====
# Dos bloques se cruzan si uno empieza antes de que termine el otro.
# Ejemplo: 08:00-08:45 y 08:30-09:15 se cruzan; 08:00-08:45 y 08:45-09:30 no.
# Se comparan las horas y no el bloque, porque las jornadas tienen bloques
# distintos que pueden ocurrir al mismo tiempo.
def se_cruzan(bloque, otro):
    return bloque.hora_inicio < otro.hora_fin and otro.hora_inicio < bloque.hora_fin
# ===== Horas que se cruzan =====


# ===== Clases a una hora =====
# De una lista de clases, devuelve las que ocurren en esa fecha y bloque.
# weekday() cuenta desde 0 (lunes) y el horario desde 1, por eso se suma 1.
def clases_a_la_hora(clases, fecha, bloque):
    dia = fecha.weekday() + 1
    return [
        clase for clase in clases
        if clase.dia == dia and se_cruzan(clase.bloque, bloque)
    ]


def clases_de_la_sala(sala):
    return list(ClaseHorario.objects.filter(salas=sala).select_related("curso", "bloque"))


def clases_del_docente(docente):
    return list(
        ClaseHorario.objects.filter(docentes=docente).select_related("curso", "bloque")
    )
# ===== Clases a una hora =====


# ===== Texto corto de las clases =====
# "1A 410 (CIENCIAS)" o, si es un taller con muchos cursos, "20 cursos (...)".
def resumen_de_clases(clases):
    if not clases:
        return ""
    cursos = sorted({clase.curso.codigo for clase in clases})
    nombres = ", ".join(cursos) if len(cursos) <= 3 else f"{len(cursos)} cursos"
    return f"{nombres} ({clases[0].asignatura})"
# ===== Texto corto de las clases =====


# ===== Otra reserva del docente a la misma hora =====
# Un docente no puede estar en dos espacios a la vez. Cuentan las reservas
# pendientes y aprobadas; las rechazadas y canceladas no.
def otra_reserva_del_docente(docente, fecha, bloque, estados=("pendiente", "aprobada"), excepto=None):
    reservas = (
        ReservaEspacio.objects
        .filter(docente=docente, fecha=fecha, estado__in=estados)
        .exclude(pk=excepto)
        .select_related("bloque", "espacio")
    )
    return next((r for r in reservas if se_cruzan(r.bloque, bloque)), None)
# ===== Otra reserva del docente a la misma hora =====
