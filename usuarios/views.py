from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from .models import perfil, SolicitudRecuperacion
from django.views.decorators.http import require_POST

from .forms import CrearUsuarioForm, EditarPerfilUsuarioForm, SolicitudRecuperacionForm
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from correo_avb.services import enviar_correo_avb
from usuarios.permisos import rol_requerido

# Cómo leer este archivo:
# - @login_required: si no hay sesión iniciada, envía a la página de acceso.
# - @rol_requerido("..."): si el rol no corresponde, responde 403.
# - @require_POST: la vista solo acepta formularios enviados, no enlaces.
# - messages.success / error: aviso que se muestra en la página siguiente.



# ===== Pedir recuperación de contraseña (pública) =====
# Quien olvidó su clave deja sus datos. Solo se guarda la solicitud: el correo
# se envía cuando el administrador la aprueba.
def solicitar_recuperacion(request):
    form = SolicitudRecuperacionForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(
            request,
            "Recibimos tu solicitud. El administrador revisará los datos.",
        )
        return redirect("solicitar_recuperacion")

    return render(
        request,
        "usuarios/solicitar_recuperacion.html",
        {"form": form},
    )
# ===== Pedir recuperación de contraseña (pública) =====


# ===== Solicitudes de recuperación (administrador) =====
# listar: muestra todas las solicitudes.
# resolver: rechaza, o aprueba y envía un enlace para crear una clave nueva.
# El enlace lleva dos datos: uid (qué cuenta es) y token (sirve una sola vez).
# Vence a los 30 minutos (PASSWORD_RESET_TIMEOUT en settings.py).
# Se envía al correo de la cuenta, nunca a uno que escriba quien lo pide.
@login_required(login_url="login")
@rol_requerido("Administrador")
def listar_solicitudes_recuperacion(request):
    solicitudes = SolicitudRecuperacion.objects.all()

    return render(
        request,
        "usuarios/listar_solicitudes_recuperacion.html",
        {"solicitudes": solicitudes},
    )

@login_required(login_url="login")
@require_POST
@rol_requerido("Administrador")
def resolver_solicitud_recuperacion(request, solicitud_id):
    solicitud = get_object_or_404(
        SolicitudRecuperacion,
        pk=solicitud_id,
    )

    if solicitud.estado != "pendiente":
        messages.info(request, "Esta solicitud ya fue revisada.")
        return redirect("listar_solicitudes_recuperacion")

    accion = request.POST.get("accion")

    if accion == "aprobar":
        if request.POST.get("confirmacion") != "si":
            messages.error(
                request,
                "Confirma que verificaste la identidad y el correo antes de aprobar.",
            )
            return redirect("listar_solicitudes_recuperacion")
        
        perfil_usuario = (
            perfil.objects
            .select_related("usuario")
            .filter(rut=solicitud.rut)
            .first()
        )

        if not perfil_usuario:
            messages.error(
                request,
                "No se encontró un usuario registrado con ese RUT.",
            )
            return redirect("listar_solicitudes_recuperacion")

        usuario = perfil_usuario.usuario
        if not usuario.email:
            messages.error(
                request,
            "La cuenta no tiene correo asignado.",
            )
            return redirect("listar_solicitudes_recuperacion")
        uid = urlsafe_base64_encode(force_bytes(usuario.pk))
        token = default_token_generator.make_token(usuario)

        ruta = reverse(
            "password_reset_confirm",
            kwargs={"uidb64": uid, "token": token},
        )
        enlace = request.build_absolute_uri(ruta)

        enviado, detalle = enviar_correo_avb(
            destinatarios=[usuario.email],
            asunto="Recuperación de contraseña",
            cuerpo=(
                f"Hola {solicitud.nombre_completo},\n\n"
                "El administrador aprobó tu solicitud. "
                "Usa este enlace para crear una contraseña nueva:\n\n"
                f"{enlace}\n\n"
                f"El enlace vence en {settings.PASSWORD_RESET_TIMEOUT // 60} minutos. "
                "Si ya venció, vuelve a solicitar la recuperación.\n\n"
                "Si no solicitaste este cambio, contacta al liceo."
            ),
        )

        # Si el correo no sale, la solicitud sigue pendiente para reintentar.
        if not enviado:
            messages.error(request, detalle)
            return redirect("listar_solicitudes_recuperacion")

        solicitud.estado = "aprobada"
        solicitud.save(update_fields=["estado"])
        messages.success(
            request,
            "Solicitud aprobada y correo de recuperación generado.",
        )

    elif accion == "rechazar":
        solicitud.estado = "rechazada"
        solicitud.save(update_fields=["estado"])
        messages.success(request, "Solicitud rechazada.")

    return redirect("listar_solicitudes_recuperacion")
# ===== Solicitudes de recuperación (administrador) =====


# ===== Crear usuario =====
# Si el formulario se envía dos veces seguidas (doble clic), el segundo envío
# puede pasar la validación antes de que el primero guarde. La base de datos
# lo rechaza y aquí se muestra un aviso en vez de una página de error.
@login_required(login_url="login")
@rol_requerido("Administrador")
def crear_usuario(request):
    form = CrearUsuarioForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        try:
            usuario = form.save()
        except IntegrityError:
            form.add_error(
                "username",
                "Este RUT ya quedó registrado. Revísalo en Usuarios registrados.",
            )
        else:
            messages.success(
                request,
                f"El usuario {usuario.username} fue creado correctamente."
            )
            return redirect("crear_usuario")

    return render(
        request,
        "usuarios/crear_usuario.html",
        {"form": form},
    )
# ===== Crear usuario =====


# ===== Listar usuarios =====
# select_related trae el usuario, el rol y el curso en una sola consulta.
# El buscador y los filtros los hace tablas.js en el navegador.
@login_required(login_url="login")
@rol_requerido("Administrador")
def listar_usuarios(request):
    perfiles = (
        perfil.objects
        .select_related("usuario", "rol", "curso")
        .order_by("nombre_completo")
    )

    return render(
        request,
        "usuarios/listar_usuarios.html",
        {"perfiles": perfiles},
    )
# ===== Listar usuarios =====


# ===== Editar usuario =====
# Guarda el perfil y copia a la cuenta el correo y el permiso is_staff, que
# deja entrar al admin de Django (/admin/) solo a los administradores.
@login_required(login_url="login")
@rol_requerido("Administrador")
def editar_usuario(request, usuario_id):
    perfil_obj = get_object_or_404(
        perfil.objects.select_related("usuario", "rol", "curso"),
        usuario_id=usuario_id,
    )

    form = EditarPerfilUsuarioForm(
        request.POST or None,
        instance=perfil_obj,
        editor=request.user,
    )

    if request.method == "POST" and form.is_valid():
        perfil_actualizado = form.save()
        usuario = perfil_actualizado.usuario
        usuario.is_staff = (
            usuario.is_superuser
            or perfil_actualizado.rol.nombre == "Administrador"
        )
        usuario.email = form.cleaned_data["email"]
        usuario.save(update_fields=["is_staff", "email"])

        messages.success(request, "Los datos del usuario se actualizaron.")
        return redirect("listar_usuarios")

    return render(
        request,
        "usuarios/editar_usuario.html",
        {"form": form, "perfil": perfil_obj},
    )
# ===== Editar usuario =====


# ===== Desactivar o reactivar una cuenta =====
# No borra nada: con is_active=False la persona no puede entrar y, si estaba
# conectada, Django cierra su sesión. Nadie puede desactivarse a sí mismo.
@login_required(login_url="login")
@require_POST
@rol_requerido("Administrador")
def cambiar_estado_usuario(request, usuario_id):
    perfil_obj = get_object_or_404(perfil, usuario_id=usuario_id)
    usuario = perfil_obj.usuario

    if usuario.pk == request.user.pk:
        messages.error(request, "No puedes desactivar tu propia cuenta.")
        return redirect("listar_usuarios")

    usuario.is_active = not usuario.is_active
    usuario.save(update_fields=["is_active"])

    estado = "reactivada" if usuario.is_active else "desactivada"
    messages.success(request, f"La cuenta de {perfil_obj.nombre_completo} fue {estado}.")
    return redirect("listar_usuarios")
# ===== Desactivar o reactivar una cuenta =====
