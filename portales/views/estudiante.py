"""Vistas del portal del estudiante."""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import redirect, render

from ..mapa_liceo import armar_mapa
from ..models import BloqueHorario, ClaseHorario, HorarioArchivo
from ..servicios_horario import dias_del_bloque


# ===== Horario del estudiante =====
# Muestra la grilla de su curso (bloques x días), sus electivas y talleres,
# el horario subido como archivo (si existe), la lista de compañeros y el
# mapa del liceo con las salas de su curso marcadas.
@login_required(login_url="login")
def horario_estudiante(request):
    try:
        perfil_estudiante = request.user.perfil
    except AttributeError:
        messages.error(request, "Tu cuenta no tiene un perfil asignado.")
        return redirect("home")

    if perfil_estudiante.rol.nombre != "Estudiante":
        raise PermissionDenied

    curso = perfil_estudiante.curso  # None si aún no tiene
    clases = []
    bloques = []
    electividades = []
    talleres = []

    archivo_horario = (
        HorarioArchivo.objects.filter(curso=curso).first()
        if curso else None
    )

    if curso:
        clases_qs = (
            ClaseHorario.objects
            .filter(curso=curso)
            .select_related("bloque")
            .prefetch_related("salas")
            .order_by("bloque__jornada", "bloque__orden", "dia", "grupo")
        )

        jornadas = list(
            clases_qs.values_list("bloque__jornada", flat=True).distinct()
        )
        clases = list(clases_qs)

        electividades = [clase for clase in clases if clase.tipo == "electiva"]
        talleres = [clase for clase in clases if clase.tipo == "taller"]

        # Bloques donde el curso tiene clases, más recreos y almuerzos
        # de las jornadas en que asiste.
        franjas = (
            BloqueHorario.objects
            .filter(
                Q(clases__curso=curso)
                | Q(tipo__in=["recreo", "almuerzo"], jornada__in=jornadas)
            )
            .distinct()
            .order_by("jornada", "orden", "hora_inicio")
        )

        for bloque in franjas:
            datos_bloque = {
                "tipo": bloque.tipo,
                "tipo_etiqueta": bloque.get_tipo_display(),
                "jornada": bloque.get_jornada_display(),
                "numero": bloque.numero,
                "hora_inicio": bloque.hora_inicio,
                "hora_fin": bloque.hora_fin,
            }

            if bloque.tipo == "clase":
                datos_bloque["dias"] = dias_del_bloque(bloque, clases)

            bloques.append(datos_bloque)

    Usuario = get_user_model()

    companeros = (
        Usuario.objects
        .filter(perfil__curso=curso, perfil__rol__nombre="Estudiante")
        .select_related("perfil__curso")
        .order_by("perfil__nombre_completo")
    ) if curso else Usuario.objects.none()

    return render(
        request,
        "portales/estudiantes/horario.html",
        {
            "bloques": bloques,
            "electividades": electividades,
            "talleres": talleres,
            "companeros": companeros,
            "archivo_horario": archivo_horario,
            "mapa": armar_mapa(clases),
        },
    )
# ===== Horario del estudiante =====
