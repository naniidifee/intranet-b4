from django.contrib import admin

from .models import Curso, HorarioArchivo, ReservaEspacio, Sala

# Register your models here.

admin.site.register(HorarioArchivo)
admin.site.register(ReservaEspacio)


# ===== Salas y espacios (M4) =====
# Desde aquí el administrador agrega, corrige o desactiva salas y decide
# cuáles pueden reservar los docentes.
@admin.register(Sala)
class SalaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "tipo", "pabellon", "capacidad", "reservable", "activa")
    list_editable = ("reservable", "activa")
    list_filter = ("tipo", "reservable", "activa")
    search_fields = ("nombre", "pabellon")
# ===== Salas y espacios (M4) =====


# ===== Cursos (M5) =====
# Desde aquí el administrador agrega cursos o los desactiva. Un curso
# inactivo ya no aparece en los formularios, pero conserva sus datos.
@admin.register(Curso)
class CursoAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre_largo", "activo")
    list_editable = ("activo",)
    list_filter = ("activo",)
    search_fields = ("codigo",)
# ===== Cursos (M5) =====
