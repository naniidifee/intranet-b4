"""Vistas para importar horarios desde el PDF de aSc Horarios (M9 / HU15).

Flujo en 3 pasos:
1. importar_horario_pdf: el administrador sube el PDF; se lee y el
   resultado queda guardado en la sesión (todavía no se guarda nada).
2. vista_previa_importacion: muestra el horario de cada curso tal como
   quedará, los cambios de bloques y los avisos para revisar.
3. confirmar_importacion / cancelar_importacion.
"""

from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from ..cursos import etiqueta_curso, nivel_de_curso
from ..forms import ImportarHorarioPDFForm
from ..importar_asc import ImportacionError, aplicar_importacion, comparar_bloques, leer_pdf_asc
from ..models import BloqueHorario, ClaseHorario
from usuarios.permisos import rol_requerido

CLAVE_SESION = "importacion_asc"


# ===== Paso 1: subir el PDF =====
# Lee el PDF y guarda el resultado en la sesión. Si el archivo no tiene
# el formato de aSc, se muestra el error en el mismo formulario.
@login_required(login_url="login")
@rol_requerido("Administrador")
def importar_horario_pdf(request):
    form = ImportarHorarioPDFForm(request.POST or None, request.FILES or None)

    if request.method == "POST" and form.is_valid():
        archivo = form.cleaned_data["archivo"]
        try:
            datos = leer_pdf_asc(archivo)
        except ImportacionError as error:
            form.add_error("archivo", str(error))
        else:
            datos["nombre_archivo"] = archivo.name
            request.session[CLAVE_SESION] = datos
            return redirect("vista_previa_importacion")

    return render(
        request,
        "portales/horarios/formulario.html",
        {
            "form": form,
            "titulo": "Importar horarios desde aSc",
            "ayuda": (
                "Sube el PDF de horarios exportado desde aSc Horarios (una página "
                "por curso). Antes de guardar verás una vista previa de cada curso."
            ),
        },
    )
# ===== Paso 1: subir el PDF =====


# ===== Paso 2: vista previa =====
# Arma la grilla del curso elegido con los bloques del PDF, usando las
# mismas clases CSS de la gestión de horarios.
def _matriz_vista_previa(datos, curso):
    tipos_bloque = dict(BloqueHorario.TIPOS)
    tipos_clase = dict(ClaseHorario.TIPOS)
    clases = datos["cursos"].get(curso, [])
    matriz = []

    for bloque in datos["bloques"]:
        fila = {
            "tipo": bloque["tipo"],
            "tipo_etiqueta": tipos_bloque[bloque["tipo"]],
            "numero": bloque["numero"],
            "inicio": bloque["inicio"],
            "fin": bloque["fin"],
            "dias": [],
        }
        if bloque["tipo"] == "clase":
            for numero_dia, nombre_dia in ClaseHorario.DIAS:
                fila["dias"].append({
                    "nombre": nombre_dia,
                    "clases": [
                        {
                            **clase,
                            "modalidad_css": "partido-grupo" if clase["grupo"] != "todos" else "normal",
                            "grupo_etiqueta": "" if clase["grupo"] == "todos" else f"Grupo {clase['grupo']}",
                            "tipo_etiqueta": tipos_clase[clase["tipo"]],
                        }
                        for clase in clases
                        if clase["dia"] == numero_dia and bloque["numero"] in clase["bloques"]
                    ],
                })
        matriz.append(fila)

    return matriz


@login_required(login_url="login")
@rol_requerido("Administrador")
def vista_previa_importacion(request):
    datos = request.session.get(CLAVE_SESION)
    if not datos:
        messages.error(request, "Primero sube el PDF de horarios.")
        return redirect("importar_horario_pdf")

    cursos = list(datos["cursos"].keys())
    curso = request.GET.get("curso", "")
    if curso not in datos["cursos"]:
        curso = cursos[0]

    cambios_bloques, bloques_sin_usar = comparar_bloques(datos)
    total_clases = sum(
        len(clase["bloques"]) for clases in datos["cursos"].values() for clase in clases
    )
    cursos_con_clases = set(
        ClaseHorario.objects.filter(curso__codigo__in=cursos)
        .values_list("curso__codigo", flat=True)
    )

    return render(
        request,
        "portales/horarios/vista_previa_importacion.html",
        {
            "nombre_archivo": datos.get("nombre_archivo", ""),
            "cursos": [
                {"codigo": c, "etiqueta": f"{c} · {etiqueta_curso(c)}"} for c in cursos
            ],
            "curso_seleccionado": curso,
            "matriz": _matriz_vista_previa(datos, curso),
            "total_cursos": len(cursos),
            "total_clases": total_clases,
            "cursos_reemplazados": len(cursos_con_clases),
            "cambios_bloques": cambios_bloques,
            "bloques_sin_usar": bloques_sin_usar,
            "avisos": datos["avisos"],
            "unidas": datos.get("unidas", []),
        },
    )
# ===== Paso 2: vista previa =====


# ===== Paso 3: confirmar o cancelar =====
# Confirmar guarda todo en una transacción y limpia la sesión.
# Cancelar solo limpia la sesión (no se guarda nada).
@login_required(login_url="login")
@require_POST
@rol_requerido("Administrador")
def confirmar_importacion(request):
    datos = request.session.pop(CLAVE_SESION, None)
    if not datos:
        messages.error(request, "La importación ya no está disponible. Sube el PDF otra vez.")
        return redirect("importar_horario_pdf")

    resultado = aplicar_importacion(datos)
    messages.success(
        request,
        f"Se importaron {resultado['clases']} clases de {resultado['cursos']} cursos "
        f"(se reemplazaron {resultado['eliminadas']} clases anteriores).",
    )

    primer_curso = next(iter(datos["cursos"]))
    consulta = urlencode({
        "vista": "horarios",
        "nivel": nivel_de_curso(primer_curso),
        "curso": primer_curso,
        "jornada": "completa",
    })
    return redirect(f"{reverse('gestionar_horarios')}?{consulta}")


@login_required(login_url="login")
@require_POST
@rol_requerido("Administrador")
def cancelar_importacion(request):
    request.session.pop(CLAVE_SESION, None)
    messages.info(request, "Se canceló la importación. No se guardó ningún cambio.")
    return redirect("gestionar_horarios")
# ===== Paso 3: confirmar o cancelar =====
