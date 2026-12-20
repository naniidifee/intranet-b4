from datetime import date

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User

from django.http import Http404, HttpResponseRedirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_POST


from .data import ESPECIALIDADES_DATA, equipo_data
from .forms import NoticiaForm
from .models import Noticia, Taller
from portales.notificaciones import avisar_al_entrar
from usuarios.permisos import rol_requerido
from django.utils import timezone
from django.core.paginator import Paginator

# -------------------------------------------------------------------
# Vistas Públicas e Intranet Base
# -------------------------------------------------------------------

def home(request):

    ultimas_noticias = Noticia.objects.filter(
        publicada=True,
        archivada=False,
        fecha__lte=timezone.localdate()
    ).order_by('-fecha')[:3]
    
    context = {
        'ultimas_noticias': ultimas_noticias,
    }
    return render(request, 'intranet/index.html', context)



# ===== Iniciar sesión =====
# 1. authenticate() revisa el RUT y la contraseña (django-axes cuenta los fallos).
# 2. login() abre la sesión y avisar_al_entrar() prepara las notificaciones.
# 3. Se envía al usuario a su portal o a la página que quería abrir (?next=).
def intranet_login(request):
    # Solo se respeta ?next= si apunta a este mismo sitio
    destino = request.POST.get("next") or request.GET.get("next", "")
    if not url_has_allowed_host_and_scheme(
        destino,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        destino = ""

    if request.method == "POST":
        usuario = request.POST.get('username')
        contrasena = request.POST.get('password')
        user = authenticate(request, username=usuario, password=contrasena)

        if user is not None:
            ultimo_acceso = user.last_login  # login() lo reemplaza por ahora
            login(request, user)
            avisar_al_entrar(request, user, ultimo_acceso)
            if destino:
                return HttpResponseRedirect(destino)
            return redirect('intranet_dashboard')

        # Cuenta desactivada: se avisa solo si la contraseña es correcta, para
        # no revelar a otras personas qué cuentas existen.
        desactivado = User.objects.filter(username=usuario, is_active=False).first()
        if desactivado and desactivado.check_password(contrasena or ""):
            messages.error(request, 'Tu cuenta está desactivada. Comunícate con la administración del liceo.')
        else:
            messages.error(request, 'Credenciales incorrectas. Verifique su usuario y contraseña.')

    return render(request, 'usuarios/login.html', {"next": destino})
# ===== Iniciar sesión =====


@require_POST
def cerrar_sesion(request):
    logout(request)
    return redirect("login")


# Diccionario centralizado con la información de cada especialidad

def inicio(request):
    return render(request, 'intranet/index.html')

def especialidad_detail(request, slug):
    # Busca la especialidad en el diccionario o lanza un error 404 si no existe
    esp = ESPECIALIDADES_DATA.get(slug)
    if not esp:
        raise Http404("Especialidad no encontrada")
    context = {
        'esp': esp
    }
    return render(request, 'intranet/especialidades.html', context)


# ===== Portal según el rol =====
# Todos llegan aquí al entrar, y la vista los envía a la pantalla de su rol.
@login_required(login_url="login")
def intranet_dashboard(request):
    if request.user.is_superuser:
        return render(request, "portales/portal_administrador.html")
    try:
        rol = request.user.perfil.rol.nombre
    except AttributeError:
        messages.error(request, "Tu cuenta aún no tiene un rol asignado.")
        return redirect("home")

    if rol == "Administrador":
        return render(request, "portales/portal_administrador.html")

    if rol == "Estudiante":
        return redirect("horario_estudiante")
    
    if rol == "Docente":
        return redirect("reservar_espacios")

    messages.info(request, "La pantalla de tu rol aún está en preparación.")
    return redirect("home")
# ===== Portal según el rol =====


def portal_noticias(request):
    noticias = Noticia.objects.filter(
        publicada=True,
        archivada=False,
        fecha__lte=timezone.localdate()
    ).order_by('-fecha', '-id')

    categoria_query = request.GET.get('categoria')
    if categoria_query and categoria_query != 'todas':
        noticias = noticias.filter(categoria=categoria_query)

    paginator = Paginator(noticias, 6)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'noticias': page_obj,
        'page_obj': page_obj,
        'categoria_activa': categoria_query or 'todas'
    }

    return render(request, 'intranet/noticias.html', context)

def detalle_noticia(request, slug):
    noticia = get_object_or_404(
        Noticia,
        slug=slug,
        publicada=True,
        archivada=False,
        fecha__lte=timezone.localdate(),
    )
    context = {
        'noticia': noticia
    }
    return render(request, 'intranet/detalle_noticia.html', context)

def equipo_gestion(request):
    return render(request, 'intranet/equipo.html', {'equipo': equipo_data})


def proyecto_educativo_view(request):
    return render(request, 'intranet/proyecto_educativo.html') 

def egresados_view(request):
    return render(request, 'intranet/egresados.html')

def valores_view(request):
    return render(request, 'intranet/valores.html')

def talleres_view(request):
    talleres = Taller.objects.filter(activo=True).prefetch_related("niveles")
    return render(request, "intranet/talleres.html", {"talleres": talleres})


# -------------------------------------------------------------------
# Administración de noticias (portal del administrador)
# Antes estaban en portales/views.py; se movieron aquí porque el
# modelo Noticia pertenece a esta app. Las URL no cambiaron.
# -------------------------------------------------------------------

# ===== Listado de noticias (administrador) =====
# Filtra por estado (?estado=publicadas|borradores|todas) y muestra conteos.
# ===== Listado de noticias (administrador) =====
@login_required(login_url="login")
@rol_requerido("Administrador")
def gestion_noticias(request):
    todas_las_noticias = Noticia.objects.all()
    estado = request.GET.get("estado", "todas")

    if estado == "archivadas":
        noticias = todas_las_noticias.filter(archivada=True)
    else:
        noticias = todas_las_noticias.filter(archivada=False)

        if estado == "publicadas":
            noticias = noticias.filter(publicada=True)
        elif estado == "borradores":
            noticias = noticias.filter(publicada=False)
        else:
            estado = "todas"

    noticias_activas = todas_las_noticias.filter(archivada=False)

    paginator = Paginator(noticias.order_by("-fecha", "-id"), 6)
    page_obj = paginator.get_page(request.GET.get("page"))

    hoy = date.today()

    contexto = {
        "noticias": page_obj,
        "page_obj": page_obj,
        "estado_seleccionado": estado,
        "publicadas_count": noticias_activas.filter(publicada=True).count(),
        "borradores_count": noticias_activas.filter(publicada=False).count(),
        "total_count": noticias_activas.count(),
        "archivadas_count": todas_las_noticias.filter(archivada=True).count(),
        "mes_count": noticias_activas.filter(
            fecha__month=hoy.month,
            fecha__year=hoy.year,
        ).count(),
    }

    return render(
        request,
        "portales/administracion/gestionar_noticias.html",
        contexto,
    )


# ===== Archivar noticia =====
@login_required(login_url="login")
@require_POST
@rol_requerido("Administrador")
def eliminar_noticia(request, noticia_id):
    noticia = get_object_or_404(
        Noticia,
        pk=noticia_id,
        archivada=False,
    )

    noticia.archivada = True
    noticia.save(update_fields=["archivada"])

    messages.success(request, "La noticia fue archivada correctamente.")
    return redirect("gestion_noticias")

# ===== Listado de noticias (administrador) =====


# ===== Crear y editar noticia =====
# Al crear se genera un slug único a partir del título y el autor es el
# nombre del perfil. El botón usado ("publicar" u otro) define si queda
# publicada o como borrador.
@login_required(login_url="login")
@rol_requerido("Administrador")
def crear_noticia(request):
    form = NoticiaForm(
        request.POST or None,
        request.FILES or None,
    )

    if request.method == "POST" and form.is_valid():
        noticia = form.save(commit=False)

        slug_base = slugify(noticia.titulo) or "noticia"
        noticia.slug = slug_base
        numero = 2

        while Noticia.objects.filter(slug=noticia.slug).exists():
            noticia.slug = f"{slug_base}-{numero}"
            numero += 1

        try:
            noticia.autor = request.user.perfil.nombre_completo
        except AttributeError:
            noticia.autor = request.user.username

        noticia.publicada = request.POST.get("accion") == "publicar"
        noticia.save()

        if noticia.publicada:
            messages.success(request, "La noticia fue publicada.")
        else:
            messages.success(request, "El borrador fue guardado.")

        return redirect("gestion_noticias")

    return render(
        request,
        "portales/administracion/crear_noticia.html",
        {"form": form},
    )


@login_required(login_url="login")
@rol_requerido("Administrador")
def editar_noticia(request, noticia_id):
    noticia = get_object_or_404(Noticia, pk=noticia_id)
    form = NoticiaForm(
        request.POST or None,
        request.FILES or None,
        instance=noticia,
    )

    if request.method == "POST" and form.is_valid():
        noticia = form.save(commit=False)
        noticia.publicada = request.POST.get("accion") == "publicar"
        noticia.save()

        messages.success(request, "La noticia fue actualizada.")
        return redirect("gestion_noticias")

    return render(
        request,
        "portales/administracion/crear_noticia.html",
        {
            "form": form,
            "modo_edicion": True,
        },
    )
# ===== Crear y editar noticia =====


# ===== Publicar/ocultar noticia =====
@login_required(login_url="login")
@require_POST
@rol_requerido("Administrador")
def cambiar_estado_noticia(request, noticia_id):
    noticia = get_object_or_404(
        Noticia,
        pk=noticia_id,
        archivada=False,
    )

    noticia.publicada = not noticia.publicada
    noticia.save(update_fields=["publicada"])

    messages.success(request, "El estado de la noticia fue actualizado.")
    return redirect("gestion_noticias")


# ===== Restaurar noticia archivada =====
@login_required(login_url="login")
@require_POST
@rol_requerido("Administrador")
def restaurar_noticia(request, noticia_id):
    noticia = get_object_or_404(
        Noticia,
        pk=noticia_id,
        archivada=True,
    )

    noticia.archivada = False
    noticia.save(update_fields=["archivada"])

    messages.success(request, "La noticia fue restaurada correctamente.")
    return redirect("gestion_noticias")

