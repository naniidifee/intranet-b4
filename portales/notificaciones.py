"""Avisos que se muestran al iniciar sesión (notificaciones Bootstrap)."""

from django.contrib import messages

from usuarios.models import SolicitudRecuperacion
from usuarios.permisos import es_administrador

from .models import HorarioArchivo, ReservaEspacio
from .views.comun import nombre_docente


def _cantidad(numero, singular, plural):
    return f"{numero} {singular if numero == 1 else plural}"


# ===== Avisos al iniciar sesión =====
# Saluda por el nombre y avisa lo que cada rol tiene por revisar.
# "ultimo_acceso" es la fecha de la sesión anterior (None si es la primera):
# al docente y al estudiante solo se les avisa lo que cambió desde entonces.
def avisar_al_entrar(request, usuario, ultimo_acceso):
    messages.success(request, f"¡Hola, {nombre_docente(usuario)}! Iniciaste sesión correctamente.")

    if es_administrador(usuario):
        reservas = ReservaEspacio.objects.filter(estado="pendiente").count()
        if reservas:
            messages.warning(
                request,
                f"Tienes {_cantidad(reservas, 'solicitud', 'solicitudes')} de reserva por revisar.",
            )
        recuperaciones = SolicitudRecuperacion.objects.filter(estado="pendiente").count()
        if recuperaciones:
            messages.warning(
                request,
                f"Tienes {_cantidad(recuperaciones, 'solicitud', 'solicitudes')} "
                "de recuperación de contraseña por revisar.",
            )
        return

    perfil = getattr(usuario, "perfil", None)
    if not (perfil and ultimo_acceso):
        return

    if perfil.rol.nombre == "Docente":
        respondidas = ReservaEspacio.objects.filter(
            docente=usuario,
            estado__in=["aprobada", "rechazada"],
            revisada_en__gt=ultimo_acceso,
        ).select_related("espacio")
        for reserva in respondidas[:3]:
            texto = (
                f"Tu reserva de {reserva.espacio} para el {reserva.fecha:%d/%m/%Y} "
                f"fue {reserva.get_estado_display().lower()}."
            )
            if reserva.estado == "aprobada":
                messages.success(request, texto)
            else:
                messages.warning(request, texto)

    if perfil.rol.nombre == "Estudiante" and perfil.curso_id:
        if HorarioArchivo.objects.filter(
            curso=perfil.curso_id, actualizado__gt=ultimo_acceso
        ).exists():
            messages.info(request, f"Se publicó un nuevo horario para {perfil.curso}.")
# ===== Avisos al iniciar sesión =====
