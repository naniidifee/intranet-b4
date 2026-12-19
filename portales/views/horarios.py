"""Vistas de gestión de horarios (administrador / UTP).

Incluye: pantalla principal de horarios, bloques, clases, limpiar un curso
y el horario subido como archivo (PDF/PNG).
"""

import mimetypes
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.http import require_POST

from ..cursos import NIVELES, etiqueta_curso, nivel_de_curso
from ..docentes import nombres_para_mostrar
from ..forms import BloqueHorarioForm, ClaseHorarioForm, HorarioArchivoForm
from ..models import BloqueHorario, ClaseHorario, Curso, HorarioArchivo, Sala
from ..servicios_horario import dias_del_bloque
from usuarios.permisos import es_administrador, rol_requerido


# ===== Pantalla principal de horarios =====
# Tiene 3 vistas (?vista=): "horarios" (grilla de un curso), "cursos"
# (tarjetas por curso) y "salas" (clases con sala asignada).
# Filtros por nivel, curso y jornada.
@login_required(login_url="login")
@rol_requerido("Administrador")
def gestionar_horarios(request):
    vista = request.GET.get("vista", "horarios")
    if vista not in {"horarios", "cursos", "salas"}:
        vista = "horarios"

    cursos = list(
        ClaseHorario.objects
        .order_by("curso__codigo")
        .values_list("curso__codigo", flat=True)
        .distinct()
    )

    # --- Filtro por nivel y curso (modelo Curso, M5) ---
    nivel_solicitado = request.GET.get("nivel", "")
    niveles_validos = [valor for valor, _ in NIVELES]
    nivel_seleccionado = (
        nivel_solicitado
        if nivel_solicitado in niveles_validos
        else (niveles_validos[0] if niveles_validos else "")
    )

    cursos_nivel = [
        curso
        for curso in Curso.objects.filter(activo=True).values_list("codigo", flat=True)
        if not nivel_seleccionado
        or nivel_de_curso(curso) == nivel_seleccionado
    ]

    cursos_opciones = [
        {
            "codigo": curso,
            "etiqueta": etiqueta_curso(curso),
        }
        for curso in cursos_nivel
    ]

    curso_solicitado = request.GET.get("curso", "").strip()
    curso_seleccionado = (
        curso_solicitado
        if curso_solicitado in cursos_nivel
        else (cursos_nivel[0] if cursos_nivel else "")
    )

    archivo_horario = (
        HorarioArchivo.objects.filter(curso__codigo=curso_seleccionado).first()
        if curso_seleccionado else None
    )

    # --- Bloques y clases según la jornada elegida ---
    jornadas = BloqueHorario.JORNADAS
    jornada_seleccionada = request.GET.get("jornada", "manana")

    if jornada_seleccionada not in ("manana", "tarde", "completa"):
        jornada_seleccionada = "manana"

    if jornada_seleccionada == "completa":
        bloques = list(
            BloqueHorario.objects.order_by(
                "jornada", "orden", "hora_inicio"
            )
        )

        clases = list(
            ClaseHorario.objects
            .filter(curso__codigo=curso_seleccionado)
            .select_related("bloque", "curso")
            .prefetch_related("salas")
            .order_by("bloque__jornada", "dia", "grupo", "segmento")
        ) if curso_seleccionado else []
    else:
        bloques = list(
            BloqueHorario.objects
            .filter(jornada=jornada_seleccionada)
            .order_by("orden", "hora_inicio")
        )

        clases = list(
            ClaseHorario.objects
            .filter(
                curso__codigo=curso_seleccionado,
                bloque__jornada=jornada_seleccionada,
            )
            .select_related("bloque", "curso")
            .prefetch_related("salas")
            .order_by("dia", "grupo", "segmento")
        ) if curso_seleccionado else []

    # --- Tarjetas por curso: UNA sola consulta (antes era una por curso) ---
    clases_por_curso = {}
    for clase in (
        ClaseHorario.objects
        .select_related("bloque", "curso")
        .order_by("bloque__jornada", "bloque__orden")
    ):
        clases_por_curso.setdefault(clase.curso.codigo, []).append(clase)

    cursos_tarjetas = []

    for nombre_curso in cursos:
        clases_curso = clases_por_curso.get(nombre_curso, [])

        if not clases_curso:
            continue

        primer_bloque = clases_curso[0].bloque
        docentes_curso, iniciales_curso = nombres_para_mostrar(
            clase.docente for clase in clases_curso
        )

        cursos_tarjetas.append({
            "nombre": nombre_curso,
            "nivel": nivel_de_curso(nombre_curso),
            "jornada": primer_bloque.jornada,
            "jornada_nombre": primer_bloque.get_jornada_display(),
            "bloques": len({clase.bloque_id for clase in clases_curso}),
            "docentes": docentes_curso,
            "iniciales": iniciales_curso,
            "total_docentes": len(docentes_curso) + len(iniciales_curso),
        })

    # --- Grilla bloques x días (servicio compartido) ---
    matriz = []

    for bloque in bloques:
        fila = {
            "id": bloque.id,
            "tipo": bloque.tipo,
            "tipo_etiqueta": bloque.get_tipo_display(),
            "numero": bloque.numero,
            "hora_inicio": bloque.hora_inicio,
            "hora_fin": bloque.hora_fin,
            "dias": [],
        }

        if bloque.tipo == "clase":
            fila["dias"] = dias_del_bloque(bloque, clases)

        matriz.append(fila)

    # --- Vista de salas (con el modelo Sala, M4) ---
    clases_con_sala = sorted(
        ClaseHorario.objects
        .filter(salas__isnull=False)
        .distinct()
        .select_related("bloque", "curso")
        .prefetch_related("salas"),
        key=lambda clase: (clase.sala.casefold(), clase.dia, clase.bloque.orden),
    )

    salas_ocupadas_count = Sala.objects.filter(clases__isnull=False).distinct().count()

    return render(
        request,
        "portales/horarios/gestionar.html",
        {
            "bloques": bloques,
            "clases": clases,
            "matriz": matriz,
            "cursos": cursos_nivel,
            "cursos_tarjetas": cursos_tarjetas,
            "curso_seleccionado": curso_seleccionado,
            "jornadas": jornadas,
            "jornada_seleccionada": jornada_seleccionada,
            "niveles": NIVELES,
            "nivel_seleccionado": nivel_seleccionado,
            "vista": vista,
            "cursos_opciones": cursos_opciones,
            "clases_con_sala": clases_con_sala,
            "salas_ocupadas_count": salas_ocupadas_count,
            "archivo_horario": archivo_horario,
        },
    )
# ===== Pantalla principal de horarios =====


# ===== Limpiar horario de un curso =====
# Borra todas las clases de un curso; los bloques y pausas se conservan.
@login_required(login_url="login")
@require_POST
@rol_requerido("Administrador")
def limpiar_horario_curso(request):
    curso = request.POST.get("curso", "").strip()

    if not curso:
        messages.error(request, "Selecciona un curso antes de limpiar.")
    else:
        cantidad = ClaseHorario.objects.filter(
            curso__codigo=curso
        ).count()

        ClaseHorario.objects.filter(curso__codigo=curso).delete()

        messages.success(
            request,
            f"Se eliminaron {cantidad} clases de {curso}. "
            "Los bloques y pausas se conservaron."
        )

    return redirect("gestionar_horarios")
# ===== Limpiar horario de un curso =====


# ===== Bloques horarios: crear, editar y eliminar =====
# Un bloque no se puede eliminar si tiene clases o reservas asignadas.
@login_required(login_url="login")
@rol_requerido("Administrador")
def crear_bloque_horario(request):
    form = BloqueHorarioForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "El bloque horario fue creado.")
        return redirect("gestionar_horarios")

    return render(
        request,
        "portales/horarios/formulario.html",
        {"form": form, "titulo": "Crear bloque horario"},
    )


@login_required(login_url="login")
@rol_requerido("Administrador")
def editar_bloque_horario(request, bloque_id):
    bloque = get_object_or_404(BloqueHorario, pk=bloque_id)
    form = BloqueHorarioForm(request.POST or None, instance=bloque)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "El bloque horario fue actualizado.")
        return redirect("gestionar_horarios")

    return render(
        request,
        "portales/horarios/formulario.html",
        {"form": form, "titulo": "Editar bloque horario"},
    )


@login_required(login_url="login")
@require_POST
@rol_requerido("Administrador")
def eliminar_bloque_horario(request, bloque_id):
    bloque = get_object_or_404(BloqueHorario, pk=bloque_id)

    if bloque.clases.exists() or bloque.reservas.exists():
        messages.error(
            request,
            "No puedes eliminar este bloque porque tiene clases o reservas asignadas.",
        )
    else:
        bloque.delete()
        messages.success(request, "El bloque horario fue eliminado.")

    return redirect("gestionar_horarios")
# ===== Bloques horarios: crear, editar y eliminar =====


# ===== Clases del horario: crear, editar y eliminar =====
# Al crear, se pueden precargar curso, día y bloque desde la URL (?curso=...).
@login_required(login_url="login")
@rol_requerido("Administrador")
def crear_clase_horario(request):
    form = ClaseHorarioForm(
        request.POST or None,
        initial={
            "curso": request.GET.get("curso", ""),
            "dia": request.GET.get("dia", ""),
            "bloque": request.GET.get("bloque", ""),
        },
    )

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "La clase fue agregada al horario.")
        return redirect("gestionar_horarios")

    return render(
        request,
        "portales/horarios/formulario.html",
        {"form": form, "titulo": "Agregar clase al horario"},
    )


@login_required(login_url="login")
@rol_requerido("Administrador")
def editar_clase_horario(request, clase_id):
    clase = get_object_or_404(ClaseHorario, pk=clase_id)
    form = ClaseHorarioForm(request.POST or None, instance=clase)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "La clase fue actualizada.")
        return redirect("gestionar_horarios")

    return render(
        request,
        "portales/horarios/formulario.html",
        {"form": form, "titulo": "Editar clase"},
    )


@login_required(login_url="login")
@require_POST
@rol_requerido("Administrador")
def eliminar_clase_horario(request, clase_id):
    clase = get_object_or_404(ClaseHorario, pk=clase_id)
    clase.delete()
    messages.success(request, "La clase fue eliminada del horario.")
    return redirect("gestionar_horarios")
# ===== Clases del horario: crear, editar y eliminar =====


# ===== Horario en archivo (PDF/PNG) =====
# Subir, eliminar y ver el horario de un curso subido como archivo.
# Solo lo ven los administradores y los estudiantes de ese curso.
def _redirigir_a_horario(curso):
    consulta = urlencode({
        "vista": "horarios",
        "nivel": nivel_de_curso(curso),
        "curso": curso,
    })
    return redirect(f"{reverse('gestionar_horarios')}?{consulta}")


@login_required(login_url="login")
@rol_requerido("Administrador")
def subir_horario_archivo(request):
    form = HorarioArchivoForm(
        request.POST or None,
        request.FILES or None,
        initial={"curso": request.GET.get("curso", "")},
    )

    if request.method == "POST" and form.is_valid():
        horario = form.guardar(request.user)
        messages.success(
            request,
            f"El horario de {horario.curso} fue publicado y ya aparece "
            "en la intranet de los estudiantes del curso.",
        )
        return _redirigir_a_horario(horario.curso.codigo)

    return render(
        request,
        "portales/horarios/formulario.html",
        {
            "form": form,
            "titulo": "Subir horario del curso",
            "ayuda": (
                "Elige el curso y sube el horario en PDF o PNG (máximo 10 MB). "
                "Si el curso ya tiene un horario, será reemplazado."
            ),
        },
    )


@login_required(login_url="login")
@require_POST
@rol_requerido("Administrador")
def eliminar_horario_archivo(request, pk):
    horario = get_object_or_404(HorarioArchivo, pk=pk)
    curso = horario.curso.codigo
    horario.delete()
    messages.success(request, f"Se eliminó el horario en archivo de {curso}.")
    return _redirigir_a_horario(curso)


@login_required(login_url="login")
@xframe_options_sameorigin
def ver_horario_archivo(request, pk):
    horario = get_object_or_404(HorarioArchivo, pk=pk)

    if not es_administrador(request.user):
        try:
            perfil = request.user.perfil
            permitido = (
                perfil.rol.nombre == "Estudiante"
                and perfil.curso_id == horario.curso_id
            )
        except AttributeError:
            permitido = False

        if not permitido:
            raise PermissionDenied

    try:
        archivo = horario.archivo.open("rb")
    except FileNotFoundError:
        raise Http404("El archivo del horario no está disponible.")

    tipo, _ = mimetypes.guess_type(horario.archivo.name)
    return FileResponse(
        archivo,
        content_type=tipo or "application/octet-stream",
        as_attachment=request.GET.get("descargar") == "1",
        filename=horario.nombre_descarga,
    )
# ===== Horario en archivo (PDF/PNG) =====
