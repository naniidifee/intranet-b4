"""Vistas del portal docente (horario y lista de curso).

Las reservas de espacios del docente están en reservas.py.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from ..cursos import especialidad_de_curso
from ..models import ClaseHorario
from usuarios.permisos import rol_requerido


# ===== Lista de curso del docente =====
# Muestra los estudiantes de los cursos donde el docente hace clases.
# Nota: ClaseHorario.docente es texto; se busca por el nombre del perfil
# (se cambiará a ForeignKey en la tarea M5).
@login_required(login_url="login")
@rol_requerido("Docente")
def lista_curso_docente(request):
    perfil = request.user.perfil
    nombre_docente = perfil.nombre_completo or request.user.username

    clases_docente = ClaseHorario.objects.filter(
        docente__icontains=nombre_docente
    )

    cursos = list(
        clases_docente
        .exclude(curso="")
        .values_list("curso", flat=True)
        .distinct()
        .order_by("curso")
    )

    curso_seleccionado = request.GET.get("curso", "")
    if curso_seleccionado not in cursos:
        curso_seleccionado = cursos[0] if cursos else ""

    Usuario = get_user_model()

    if curso_seleccionado:
        estudiantes = (
            Usuario.objects
            .filter(
                perfil__rol__nombre="Estudiante",
                perfil__curso__iexact=curso_seleccionado,
            )
            .select_related("perfil")
            .order_by("perfil__nombre_completo")
        )

        asignaturas = (
            clases_docente
            .filter(curso__iexact=curso_seleccionado)
            .values_list("asignatura", flat=True)
            .distinct()
            .order_by("asignatura")
        )

        especialidad = especialidad_de_curso(curso_seleccionado)
    else:
        estudiantes = Usuario.objects.none()
        asignaturas = []
        especialidad = ""

    return render(
        request,
        "portales/docente/lista_curso.html",
        {
            "cursos": cursos,
            "curso_seleccionado": curso_seleccionado,
            "estudiantes": estudiantes,
            "total_alumnos": estudiantes.count(),
            "asignaturas": asignaturas,
            "especialidad": especialidad,
            "docente_nombre": nombre_docente,
        },
    )
# ===== Lista de curso del docente =====


# ===== Horario del docente =====
# Lista las clases asignadas al docente, ordenadas por día y bloque.
@login_required(login_url="login")
@rol_requerido("Docente")
def horario_docente(request):
    perfil = request.user.perfil
    nombre_docente = perfil.nombre_completo or request.user.username

    clases = (
        ClaseHorario.objects
        .filter(docente__icontains=nombre_docente)
        .select_related("bloque")
        .prefetch_related("salas")
        .order_by(
            "dia",
            "bloque__jornada",
            "bloque__orden",
            "bloque__hora_inicio",
        )
    )

    return render(
        request,
        "portales/docente/horario_docente.html",
        {
            "clases": clases,
            "nombre_docente": nombre_docente,
        },
    )
# ===== Horario del docente =====
