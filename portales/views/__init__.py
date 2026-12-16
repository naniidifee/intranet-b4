"""Vistas de la app portales, separadas por tema.

- estudiante.py: portal del estudiante
- docente.py:    horario y lista de curso del docente
- horarios.py:   gestión de horarios (administrador / UTP)
- reservas.py:   reservas de espacios (docente y administrador)
- importacion.py: importar horarios desde el PDF de aSc Horarios
- comun.py:      verificación de roles y utilidades compartidas

Las noticias se administran desde la app intranet.
"""

# ===== Vistas disponibles para portales/urls.py =====
# Se reexportan para que urls.py siga usando "views.nombre_vista".
from .docente import horario_docente, lista_curso_docente
from .estudiante import horario_estudiante
from .horarios import (
    crear_bloque_horario,
    crear_clase_horario,
    editar_bloque_horario,
    editar_clase_horario,
    eliminar_bloque_horario,
    eliminar_clase_horario,
    eliminar_horario_archivo,
    gestionar_horarios,
    limpiar_horario_curso,
    subir_horario_archivo,
    ver_horario_archivo,
)
from .importacion import (
    cancelar_importacion,
    confirmar_importacion,
    importar_horario_pdf,
    vista_previa_importacion,
)
from .reservas import (
    aprobar_reserva,
    cancelar_reserva,
    gestionar_reservas,
    rechazar_reserva,
    reservar_espacios,
    solicitar_reserva,
)

__all__ = [
    "horario_estudiante",
    "horario_docente", "lista_curso_docente",
    "gestionar_horarios", "limpiar_horario_curso",
    "crear_bloque_horario", "editar_bloque_horario", "eliminar_bloque_horario",
    "crear_clase_horario", "editar_clase_horario", "eliminar_clase_horario",
    "subir_horario_archivo", "eliminar_horario_archivo", "ver_horario_archivo",
    "reservar_espacios", "solicitar_reserva", "cancelar_reserva",
    "gestionar_reservas", "aprobar_reserva", "rechazar_reserva",
    "importar_horario_pdf", "vista_previa_importacion",
    "confirmar_importacion", "cancelar_importacion",
]
# ===== Vistas disponibles para portales/urls.py =====
