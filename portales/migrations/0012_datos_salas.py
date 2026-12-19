# M4: copia los datos de texto al modelo Sala.
# - Crea los 5 espacios que antes eran una lista fija de reservas (reservables).
# - Crea una sala por cada nombre usado en el horario ("MAT4,MAT9" son dos salas;
#   "MAT 1" y "MAT1" son la misma).
# - Asigna las salas a cada clase y el espacio a cada reserva.
# Se puede revertir: vuelve a escribir los textos.

import re
from collections import Counter, defaultdict

from django.db import migrations

ESPACIOS_RESERVA = [
    ("biblioteca", "Biblioteca", "biblioteca"),
    ("laboratorio", "Laboratorio", "laboratorio"),
    ("gimnasio", "Gimnasio", "gimnasio"),
    ("cancha", "Cancha", "exterior"),
    ("patio_central", "Patio central", "exterior"),
]


def _clave(nombre):
    return "".join((nombre or "").split()).upper()


def _partes(texto):
    return [parte.strip() for parte in re.split(r"[,/]", texto or "") if parte.strip()]


def _tipo(nombre):
    clave = _clave(nombre)
    if clave.startswith(("LAB", "COMP", "PROG")):
        return "laboratorio"
    if clave.startswith(("GYM", "GIMNASIO")):
        return "gimnasio"
    if clave.startswith("BIBLIOTECA"):
        return "biblioteca"
    if clave in {"TECHADA", "ESCENARIO", "MURO", "CANCHA", "PATIOCENTRAL"}:
        return "exterior"
    if re.match(r"^T\d*\s", nombre.strip().upper()):
        return "taller"
    return "sala"


def texto_a_salas(apps, schema_editor):
    Sala = apps.get_model("portales", "Sala")
    ClaseHorario = apps.get_model("portales", "ClaseHorario")
    ReservaEspacio = apps.get_model("portales", "ReservaEspacio")

    salas = {}  # clave -> Sala

    for codigo, nombre, tipo in ESPACIOS_RESERVA:
        sala, _ = Sala.objects.get_or_create(
            nombre=nombre, defaults={"tipo": tipo, "reservable": True},
        )
        salas[_clave(nombre)] = sala

    # Nombre final de cada sala: la forma más usada en el horario
    variantes = defaultdict(Counter)
    for texto in ClaseHorario.objects.values_list("sala", flat=True):
        for parte in _partes(texto):
            variantes[_clave(parte)][parte] += 1

    for clave, contador in variantes.items():
        if clave not in salas:
            nombre = contador.most_common(1)[0][0]
            salas[clave] = Sala.objects.create(nombre=nombre, tipo=_tipo(nombre))

    Relacion = ClaseHorario.salas.through
    relaciones = []
    for clase_id, texto in ClaseHorario.objects.values_list("id", "sala"):
        ids = {salas[_clave(parte)].id for parte in _partes(texto)}
        relaciones += [Relacion(clasehorario_id=clase_id, sala_id=sala_id) for sala_id in ids]
    Relacion.objects.bulk_create(relaciones)

    por_codigo = {codigo: salas[_clave(nombre)] for codigo, nombre, _ in ESPACIOS_RESERVA}
    for reserva in ReservaEspacio.objects.all():
        sala = por_codigo.get(reserva.espacio) or salas.get(_clave(reserva.espacio))
        if sala is None:  # valor antiguo que no estaba en la lista
            sala = Sala.objects.create(nombre=reserva.espacio.strip(), reservable=True)
            salas[_clave(reserva.espacio)] = sala
        reserva.espacio_sala = sala
        reserva.save(update_fields=["espacio_sala"])


def salas_a_texto(apps, schema_editor):
    ClaseHorario = apps.get_model("portales", "ClaseHorario")
    ReservaEspacio = apps.get_model("portales", "ReservaEspacio")

    for clase in ClaseHorario.objects.prefetch_related("salas"):
        clase.sala = ",".join(sala.nombre for sala in clase.salas.all())[:50]
        clase.save(update_fields=["sala"])

    por_nombre = {nombre: codigo for codigo, nombre, _ in ESPACIOS_RESERVA}
    for reserva in ReservaEspacio.objects.select_related("espacio_sala"):
        nombre = reserva.espacio_sala.nombre if reserva.espacio_sala else ""
        reserva.espacio = por_nombre.get(nombre, nombre)[:30]
        reserva.save(update_fields=["espacio"])


class Migration(migrations.Migration):

    dependencies = [
        ('portales', '0011_sala'),
    ]

    operations = [
        migrations.RunPython(texto_a_salas, salas_a_texto),
    ]
