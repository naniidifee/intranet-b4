# M5: copia los datos existentes.
# - Crea los cursos que estaban en la lista fija de cursos.py.
# - Une las clases y los horarios en archivo con su Curso.
# - Une las clases con las cuentas de los docentes cuyo nombre coincide.

import unicodedata
from collections import Counter

from django.db import migrations

# Lista que estaba en portales/cursos.py (CURSOS_CATALOGO)
CATALOGO = [
    "1A 410", "1B 410", "1C 410",
    "1A 510", "1B 510", "1C 510", "1D 510",
    "1A 610", "1B 610", "1C 610",
    "2A 410", "2B 410", "2C 410",
    "2A 510", "2B 510", "2C 510", "2D 510",
    "2A 610", "2B 610", "2C 610",
    "3A 410", "3B 410",
    "3A 510", "3B 510", "3C 510", "3D 510", "3E 510",
    "3A 610", "3B 610", "3C 610",
    "4A 410", "4B 410",
    "4A 510", "4B 510", "4C 510", "4D 510", "4E 510",
    "4A 610", "4B 610", "4C 610",
]


def _clave(texto):
    return "".join((texto or "").split()).upper()


def _clave_nombre(texto):
    sin_tildes = unicodedata.normalize("NFD", texto or "").encode("ascii", "ignore").decode()
    return tuple(sorted(sin_tildes.replace(",", " ").upper().split()))


# ===== Textos a relaciones =====
def copiar_datos(apps, schema_editor):
    Curso = apps.get_model("portales", "Curso")
    ClaseHorario = apps.get_model("portales", "ClaseHorario")
    HorarioArchivo = apps.get_model("portales", "HorarioArchivo")
    Perfil = apps.get_model("usuarios", "perfil")

    cursos = {_clave(codigo): Curso.objects.create(codigo=codigo) for codigo in CATALOGO}

    # Un curso que no estaba en la lista se conserva, pero inactivo:
    # no se ofrece en los formularios hasta que se active en el admin.
    for Modelo in (ClaseHorario, HorarioArchivo):
        for texto in set(Modelo.objects.order_by().values_list("curso", flat=True)):
            clave = _clave(texto)
            if clave not in cursos:
                cursos[clave] = Curso.objects.create(
                    codigo=texto.strip() or "Sin curso", activo=False
                )
            Modelo.objects.filter(curso=texto).update(curso_nuevo=cursos[clave])

    _revisar_repetidos(ClaseHorario, HorarioArchivo)

    # Docentes: solo si el nombre coincide con UNA cuenta de docente
    cuentas = {}
    for nombre, usuario_id in (
        Perfil.objects.filter(rol__nombre="Docente").values_list("nombre_completo", "usuario_id")
    ):
        cuentas.setdefault(_clave_nombre(nombre), []).append(usuario_id)

    Relacion = ClaseHorario.docentes.through
    nuevas = []
    for clase_id, texto in ClaseHorario.objects.order_by().values_list("pk", "docente"):
        usuarios = set()
        for nombre in texto.split("/"):
            encontrados = cuentas.get(_clave_nombre(nombre), [])
            if _clave_nombre(nombre) and len(encontrados) == 1:
                usuarios.add(encontrados[0])
        nuevas += [Relacion(clasehorario_id=clase_id, user_id=u) for u in usuarios]
    Relacion.objects.bulk_create(nuevas)


def _revisar_repetidos(ClaseHorario, HorarioArchivo):
    """Si "1c510" y "1C 510" tenían cada uno su clase en el mismo bloque, no se
    borra ninguna: se avisa para que una persona decida cuál queda."""
    lugares = Counter(
        ClaseHorario.objects.order_by().values_list(
            "curso_nuevo__codigo", "dia", "bloque_id", "grupo", "segmento"
        )
    )
    repetidas = sorted({lugar[0] for lugar, veces in lugares.items() if veces > 1})
    archivos = Counter(HorarioArchivo.objects.order_by().values_list("curso_nuevo__codigo", flat=True))
    repetidas += [curso for curso, veces in archivos.items() if veces > 1]
    if repetidas:
        raise RuntimeError(
            "Hay clases u horarios en archivo repetidos, escritos de distinta forma, "
            f"para: {', '.join(repetidas)}. Elimina los que sobran y repite el migrate."
        )
# ===== Textos a relaciones =====


# ===== Relaciones a textos (para revertir) =====
def volver_a_texto(apps, schema_editor):
    Curso = apps.get_model("portales", "Curso")
    for nombre in ("ClaseHorario", "HorarioArchivo"):
        Modelo = apps.get_model("portales", nombre)
        for curso in Curso.objects.all():
            Modelo.objects.filter(curso_nuevo=curso).update(curso=curso.codigo)
# ===== Relaciones a textos (para revertir) =====


class Migration(migrations.Migration):

    dependencies = [
        ('portales', '0014_curso'),
        ('usuarios', '0006_alter_perfil_rut'),
    ]

    operations = [
        migrations.RunPython(copiar_datos, volver_a_texto),
    ]
