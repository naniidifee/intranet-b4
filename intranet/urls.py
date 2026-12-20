from django.urls import path
from . import views

urlpatterns = [
    # Página pública principal (Inicio, Nosotros, Especialidades)
    path('', views.home, name='home'),
    
    # Módulo de Intranet
    path('intranet/', views.intranet_login, name='login'),

    
    path('cerrar-sesion/', views.cerrar_sesion, name='logout'),

    # Ruta dinámica para las especialidades
    path('especialidades/<slug:slug>/', views.especialidad_detail, name='especialidad_detail'),

    # Ruta para las noticias
    path('noticias/', views.portal_noticias, name='portal_noticias'),
    path('noticias/<slug:slug>/', views.detalle_noticia, name='detalle_noticia'),

    # Ruta para el equipo de gestion
    path('equipo/', views.equipo_gestion, name='equipo_gestion'),

    # Ruta para proyecto educativo
    path('proyecto-educativo/', views.proyecto_educativo_view, name='proyecto_educativo'),

    # Ruta para egresados
    path('egresados/', views.egresados_view, name='egresados'),
    
    
    path('intranet/dashboard/', views.intranet_dashboard, name='intranet_dashboard'),

    # Ruta para valores
    path('valores/', views.valores_view, name='valores'),

    # Ruta para talleres 
    path('talleres/', views.talleres_view, name='talleres'),

    # ===== Administración de noticias =====
    # Movidas desde portales (mismas rutas y nombres de URL).
    path('administrador/noticias/', views.gestion_noticias, name='gestion_noticias'),
    path('administrador/noticias/nueva/', views.crear_noticia, name='crear_noticia'),
    path('administrador/noticias/<int:noticia_id>/editar/', views.editar_noticia, name='editar_noticia'),
    path('administrador/noticias/<int:noticia_id>/estado/', views.cambiar_estado_noticia, name='cambiar_estado_noticia'),
    path('administrador/noticias/<int:noticia_id>/eliminar/', views.eliminar_noticia, name='eliminar_noticia'),
    path('administrador/noticias/<int:noticia_id>/restaurar/', views.restaurar_noticia, name='restaurar_noticia'),
    # ===== Administración de noticias =====

]
