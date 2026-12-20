"""Vistas de reservas de espacios.

Docente: ver disponibilidad, solicitar y cancelar.
Administrador: listar, aprobar y rechazar solicitudes.
"""

from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.text import capfirst
from django.views.decorators.http import require_POST

from ..forms import SolicitudReservaForm, inicio_de_bloque
from ..models import BloqueHorario, ReservaEspacio, Sala
from ..reglas_reserva import (
    clases_a_la_hora,
    clases_de_la_sala,
    clases_del_docente,
    otra_reserva_del_docente,
    resumen_de_clases,
    se_cruzan,
)
from .comun import nombre_docente, parsear_fecha
from usuarios.permisos import rol_requerido
from correo_avb.services import enviar_correo_avb
from django.core.paginator import Paginator


# ===== Espacios reservables (M4) =====
# Lista [(id, nombre)] de las salas marcadas como reservables y activas.
def _espacios_reservables():
    return [
        (str(sala.pk), sala.nombre)
        for sala in Sala.objects.filter(reservable=True, activa=True)
    ]
# ===== Espacios reservables (M4) =====


# ===== Disponibilidad semanal de un espacio (docente) =====
# Grilla bloques x días (lunes a viernes) de la semana elegida, con el
# estado de cada celda: pasado, mía, pendiente, ocupado (otro docente),
# con_clase (el espacio tiene una clase), otra_reserva (el docente ya reservó
# otro espacio a esa hora), fuera_de_plazo o disponible.
@login_required(login_url="login")
@rol_requerido("Docente")
def reservar_espacios(request):
    ahora = timezone.localtime()
    hoy = ahora.date()

    # Espacios reservables del modelo Sala (M4). El valor es el id de la sala.
    espacios = _espacios_reservables()
    if not espacios:
        messages.error(
            request,
            "Todavía no hay espacios reservables. Pide a Administración que "
            "marque alguna sala como reservable.",
        )
        return redirect("home")

    espacio = request.GET.get("espacio", "")
    if espacio not in dict(espacios):
        espacio = espacios[0][0]

    # Si es fin de semana, se muestra la semana siguiente.
    semana = parsear_fecha(request.GET.get("semana"))
    if semana is None:
        semana = hoy + timedelta(days=7 - hoy.weekday()) if hoy.weekday() > 4 else hoy
    lunes = semana - timedelta(days=semana.weekday())
    dias = [lunes + timedelta(days=i) for i in range(5)]

    reservas = (
        ReservaEspacio.objects
        .filter(
            espacio_id=espacio,
            fecha__range=(dias[0], dias[-1]),
            estado__in=["pendiente", "aprobada"],
        )
        .select_related("docente__perfil")
    )

    aprobadas = {}
    propias = {}
    for reserva in reservas:
        clave = (reserva.fecha, reserva.bloque_id)
        if reserva.estado == "aprobada":
            aprobadas[clave] = reserva
        if reserva.docente_id == request.user.id:
            propias[clave] = reserva

    # Se consultan una sola vez y después se comparan con cada celda
    clases_sala = clases_de_la_sala(espacio)
    clases_mias = clases_del_docente(request.user)
    otras_reservas = list(
        ReservaEspacio.objects
        .filter(
            docente=request.user,
            fecha__range=(dias[0], dias[-1]),
            estado__in=["pendiente", "aprobada"],
        )
        .exclude(espacio_id=espacio)
        .select_related("bloque", "espacio")
    )

    anticipacion = timedelta(hours=settings.RESERVA_ANTICIPACION_HORAS)
    ultimo_dia = hoy + timedelta(days=settings.RESERVA_ANTICIPACION_MAXIMA_DIAS)
    filas = []
    for bloque in BloqueHorario.objects.all():
        fila = {
            "id": bloque.id,
            "es_clase": bloque.tipo == "clase",
            "etiqueta": bloque.get_tipo_display(),
            "inicio": bloque.hora_inicio,
            "fin": bloque.hora_fin,
            "celdas": [],
        }

        if fila["es_clase"]:
            for dia in dias:
                clave = (dia, bloque.id)
                celda = {
                    "fecha": dia,
                    "resumen": capfirst(date_format(dia, r"l j \d\e F")),
                }
                propia = propias.get(clave)
                ocupada = aprobadas.get(clave)
                clases = clases_a_la_hora(clases_sala, dia, bloque)
                otra = next(
                    (r for r in otras_reservas if r.fecha == dia and se_cruzan(r.bloque, bloque)),
                    None,
                )

                if dia < hoy or (dia == hoy and bloque.hora_fin <= ahora.time()):
                    celda["estado"] = "pasado"
                elif propia is not None:
                    celda["estado"] = "mia" if propia.estado == "aprobada" else "pendiente"
                    celda["reserva_id"] = propia.id
                    celda["motivo"] = propia.motivo
                elif ocupada is not None:
                    celda["estado"] = "ocupado"
                    celda["docente"] = nombre_docente(ocupada.docente)
                elif clases:
                    celda["estado"] = "con_clase"
                    celda["detalle"] = resumen_de_clases(clases)
                elif otra is not None:
                    celda["estado"] = "otra_reserva"
                    celda["detalle"] = otra.espacio.nombre
                elif inicio_de_bloque(dia, bloque) - ahora < anticipacion or dia > ultimo_dia:
                    celda["estado"] = "fuera_de_plazo"
                else:
                    celda["estado"] = "disponible"
                    # Si el docente hace clases a esa hora, se le avisa al reservar
                    celda["mi_clase"] = resumen_de_clases(
                        clases_a_la_hora(clases_mias, dia, bloque)
                    )

                fila["celdas"].append(celda)

        filas.append(fila)

    # Historial del docente, en páginas
    mis_solicitudes = Paginator(
        ReservaEspacio.objects
        .filter(docente=request.user)
        .select_related("bloque", "espacio")
        .order_by("-creada", "-pk"),
        settings.RESERVAS_POR_PAGINA,
    ).get_page(request.GET.get("pagina"))

    return render(
        request,
        "portales/docente/reservar_espacios.html",
        {
            "espacios": espacios,
            "espacio": espacio,
            "espacio_nombre": dict(espacios)[espacio],
            "dias": dias,
            "lunes": dias[0],
            "viernes": dias[-1],
            "semana_numero": dias[0].isocalendar()[1],
            "anterior": dias[0] - timedelta(days=7),
            "siguiente": dias[0] + timedelta(days=7),
            "filas": filas,
            "mis_solicitudes": mis_solicitudes,
        },
    )
# ===== Disponibilidad semanal de un espacio (docente) =====


# ===== Solicitar y cancelar reserva (docente) =====
# Después de cada acción se vuelve a la misma semana y espacio.
def _volver_a_reservas(espacio, fecha):
    # espacio puede ser una Sala o el id que vino en el formulario
    espacio = str(getattr(espacio, "pk", espacio) or "")
    consulta = {}
    if espacio in dict(_espacios_reservables()):
        consulta["espacio"] = espacio
    if fecha:
        consulta["semana"] = (fecha - timedelta(days=fecha.weekday())).isoformat()
    destino = reverse("reservar_espacios")
    return redirect(f"{destino}?{urlencode(consulta)}" if consulta else destino)


@login_required(login_url="login")
@require_POST
@rol_requerido("Docente")
def solicitar_reserva(request):
    form = SolicitudReservaForm(request.POST, docente=request.user)

    if form.is_valid():
        datos = form.cleaned_data
        try:
            with transaction.atomic():
                ReservaEspacio.objects.create(
                    docente=request.user,
                    espacio=datos["espacio"],
                    fecha=datos["fecha"],
                    bloque=datos["bloque"],
                    motivo=datos["motivo"],
                )
        except IntegrityError:
            messages.error(
                request,
                "No se pudo registrar la solicitud: el bloque ya no está disponible.",
            )
        else:
            messages.success(
                request,
                "Solicitud enviada. Quedó pendiente de aprobación por Administración.",
            )
    else:
        for errores in form.errors.values():
            for error in errores:
                messages.error(request, error)

    return _volver_a_reservas(
        request.POST.get("espacio", ""),
        parsear_fecha(request.POST.get("fecha")),
    )


@login_required(login_url="login")
@require_POST
@rol_requerido("Docente")
def cancelar_reserva(request, pk):
    reserva = get_object_or_404(ReservaEspacio, pk=pk, docente=request.user)

    horas = settings.RESERVA_CANCELACION_HORAS
    falta = inicio_de_bloque(reserva.fecha, reserva.bloque) - timezone.now()

    if reserva.estado not in {"pendiente", "aprobada"} or falta <= timedelta(0):
        messages.error(request, "Esta reserva ya no se puede cancelar.")
    elif reserva.estado == "aprobada" and falta < timedelta(hours=horas):
        messages.error(
            request,
            f"Faltan menos de {horas} horas: ya no puedes cancelar esta reserva. "
            "Avisa a Administración.",
        )
    else:
        reserva.estado = "cancelada"
        reserva.save(update_fields=["estado"])
        messages.success(request, "La reserva fue cancelada.")

    return _volver_a_reservas(reserva.espacio, reserva.fecha)
# ===== Solicitar y cancelar reserva (docente) =====


# ===== Solicitudes de reserva (administrador) =====
# Lista filtrada por estado, con conteos y dividida en páginas (?pagina=2).
# Las filas por página se definen en settings.RESERVAS_POR_PAGINA.
@login_required(login_url="login")
@rol_requerido("Administrador")
def gestionar_reservas(request):
    filtros = [
        ("pendiente", "Pendientes"),
        ("aprobada", "Aprobadas"),
        ("rechazada", "Rechazadas"),
        ("todas", "Todas"),
    ]
    estado = request.GET.get("estado", "pendiente")
    if estado not in dict(filtros):
        estado = "pendiente"

    base = ReservaEspacio.objects.select_related("docente__perfil", "bloque", "espacio")
    conteos = {
        fila["estado"]: fila["total"]
        for fila in base.values("estado").annotate(total=Count("id"))
    }

    solicitudes = base if estado == "todas" else base.filter(estado=estado)
    if estado == "pendiente":
        solicitudes = solicitudes.order_by("fecha", "bloque__hora_inicio")

    solicitudes = Paginator(
        solicitudes, settings.RESERVAS_POR_PAGINA,
    ).get_page(request.GET.get("pagina"))
    for solicitud in solicitudes:
        solicitud.docente_nombre = nombre_docente(solicitud.docente)

    return render(
        request,
        "portales/administracion/solicitudes_reserva.html",
        {
            "solicitudes": solicitudes,
            "filtros": filtros,
            "estado": estado,
            "total_pendientes": conteos.get("pendiente", 0),
            "total_aprobadas": conteos.get("aprobada", 0),
            "total_rechazadas": conteos.get("rechazada", 0),
        },
    )
# ===== Solicitudes de reserva (administrador) =====


# ===== Aprobar y rechazar reserva (administrador) =====
# Al aprobar, las otras solicitudes pendientes del mismo espacio, fecha y
# bloque se rechazan automáticamente. Todo ocurre en una transacción.
# Se vuelve a revisar el horario, porque pudo cambiar desde que se pidió.
def _volver_a_solicitudes(request):
    estado = request.POST.get("estado_filtro", "pendiente")
    if estado not in {"pendiente", "aprobada", "rechazada", "todas"}:
        estado = "pendiente"
    return redirect(f"{reverse('gestionar_reservas')}?{urlencode({'estado': estado})}")

def _avisar_resultado(request, reserva):
    """Envía al docente el resultado de su solicitud (aprobada o rechazada)."""
    resultado = reserva.get_estado_display().lower()
    cuerpo = (
        f"Hola {nombre_docente(reserva.docente)},\n\n"
        f"Tu solicitud de reserva fue {resultado}.\n\n"
        f"Espacio: {reserva.espacio}\n"
        f"Fecha: {reserva.fecha:%d/%m/%Y}\n"
        f"Horario: {reserva.bloque.hora_inicio:%H:%M} a {reserva.bloque.hora_fin:%H:%M}\n"
    )
    if reserva.estado == "rechazada":
        cuerpo += f"Motivo del rechazo: {reserva.comentario_admin}\n"

    enviado, detalle = enviar_correo_avb(
        destinatarios=reserva.docente.email,
        asunto=f"Reserva {resultado}",
        cuerpo=cuerpo,
    )
    if not enviado:
        messages.warning(
            request,
            f"No se pudo avisar por correo a {nombre_docente(reserva.docente)}: {detalle}",
        )


@login_required(login_url="login")
@require_POST
@rol_requerido("Administrador")
def aprobar_reserva(request, pk):
    por_avisar = []

    with transaction.atomic():
        reserva = get_object_or_404(
            ReservaEspacio.objects.select_for_update(), pk=pk,
        )

        if reserva.estado != "pendiente":
            messages.error(request, "Esta solicitud ya fue revisada.")
        elif reserva.fecha < timezone.localdate():
            messages.error(request, "La fecha de esta solicitud ya pasó.")
        elif ReservaEspacio.objects.filter(
            espacio=reserva.espacio,
            fecha=reserva.fecha,
            bloque=reserva.bloque,
            estado="aprobada",
        ).exclude(pk=reserva.pk).exists():
            messages.error(
                request,
                "Ese bloque ya fue aprobado para otro docente.",
            )
        elif clases := clases_a_la_hora(
            clases_de_la_sala(reserva.espacio), reserva.fecha, reserva.bloque
        ):
            messages.error(
                request,
                f"{reserva.espacio} tiene clase a esa hora: {resumen_de_clases(clases)}.",
            )
        elif otra := otra_reserva_del_docente(
            reserva.docente, reserva.fecha, reserva.bloque,
            estados=("aprobada",), excepto=reserva.pk,
        ):
            messages.error(
                request,
                f"{nombre_docente(reserva.docente)} ya tiene aprobado {otra.espacio} a esa hora.",
            )
        else:
            ahora = timezone.now()
            reserva.estado = "aprobada"
            reserva.revisada_por = request.user
            reserva.revisada_en = ahora
            reserva.save()

            en_conflicto = list(
                ReservaEspacio.objects
                .select_for_update()
                .filter(
                    espacio=reserva.espacio,
                    fecha=reserva.fecha,
                    bloque=reserva.bloque,
                    estado="pendiente",
                )
                .exclude(pk=reserva.pk)
            )
            for otra in en_conflicto:
                otra.estado = "rechazada"
                otra.revisada_por = request.user
                otra.revisada_en = ahora
                otra.comentario_admin = "El espacio fue asignado a otro docente."
                otra.save()

            descartadas = len(en_conflicto)
            por_avisar = [reserva, *en_conflicto]

            mensaje = (
                f"Reserva aprobada para {nombre_docente(reserva.docente)}. "
                "Ya aparece en su horario de reservas."
            )
            if descartadas:
                mensaje += f" Se rechazaron {descartadas} solicitud(es) en conflicto."
            messages.success(request, mensaje)

    # Los correos salen después de confirmar los cambios
    for solicitud in por_avisar:
        _avisar_resultado(request, solicitud)

    return _volver_a_solicitudes(request)


@login_required(login_url="login")
@require_POST
@rol_requerido("Administrador")
def rechazar_reserva(request, pk):
    reserva = get_object_or_404(ReservaEspacio, pk=pk)
    comentario = request.POST.get("comentario", "").strip()[:200]

    if reserva.estado != "pendiente":
        messages.error(request, "Esta solicitud ya fue revisada.")
    elif not comentario:
        messages.error(request, "Escribe el motivo del rechazo.")
    else:
        reserva.estado = "rechazada"
        reserva.revisada_por = request.user
        reserva.revisada_en = timezone.now()
        reserva.comentario_admin = comentario
        reserva.save()
        messages.success(request, "La solicitud fue rechazada.")
        _avisar_resultado(request, reserva)

    return _volver_a_solicitudes(request)
# ===== Aprobar y rechazar reserva (administrador) =====
