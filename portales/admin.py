from django.contrib import admin

from .models import HorarioArchivo, ReservaEspacio, Sala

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
