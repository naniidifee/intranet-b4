"""Datos del mapa del liceo que ve el estudiante.

No hay un plano dibujado a mano: el mapa se arma con las salas guardadas en la
base de datos. Si se agrega o desactiva una sala en /admin/, el mapa cambia solo.
"""

import re

from .models import Sala

# ===== Cómo se leen los nombres de las salas =====
# PFP2S3 -> Pabellón F, Piso 2, Sala 3. Los paréntesis capturan cada parte.
CON_PISO = re.compile(r"^P([A-Z])P(\d)S(\d+)$")
# MAT10, LEN3, "MAT 1" -> letras de la asignatura y número de sala.
CON_NUMERO = re.compile(r"^[A-ZÑ]{3}\s?(\d+)$")
# ===== Cómo se leen los nombres de las salas =====


# ===== Íconos =====
# Nombres de Font Awesome: uno por sector y uno por tipo de espacio común.
ICONO_SECTOR = {
    "Espacios comunes": "fa-tree",
    "Salas numeradas": "fa-chalkboard-user",
    "Laboratorios": "fa-flask",
    "Talleres": "fa-screwdriver-wrench",
}
ICONO_TIPO = {
    "biblioteca": "fa-book-open",
    "gimnasio": "fa-dumbbell",
    "exterior": "fa-person-running",
}
# ===== Íconos =====


# ===== Ubicar una sala =====
# Devuelve (sector, piso, orden, descripción). Si en /admin/ la sala tiene
# escrito el pabellón, ese dato manda por sobre lo que diga el nombre.
def ubicar(sala):
    piso = CON_PISO.match(sala.nombre)
    if piso:
        letra, numero_piso, numero = piso.groups()
        sector = sala.pabellon or f"Pabellón {letra}"
        return sector, int(numero_piso), int(numero), f"{sector}, piso {numero_piso}, sala {numero}"

    numerada = CON_NUMERO.match(sala.nombre)
    orden = int(numerada.group(1)) if numerada else 0

    if sala.pabellon:
        sector = sala.pabellon
    elif sala.tipo in ("exterior", "gimnasio", "biblioteca"):
        sector = "Espacios comunes"
    elif sala.tipo == "laboratorio":
        sector = "Laboratorios"
    elif sala.tipo == "taller":
        sector = "Talleres"
    elif numerada:
        sector = "Salas numeradas"
    else:
        sector = "Otras salas"
    return sector, 0, orden, sector
# ===== Ubicar una sala =====


# ===== Armar el mapa =====
# "clases" son las clases del curso del estudiante: con ellas se marcan sus
# salas y se prepara el detalle que aparece al presionar una.
# Devuelve:
#   sectores: lo que dibuja la plantilla (sector -> pisos -> salas)
#   detalle:  lo que usa mapa_liceo.js, con el id de la sala como clave
def armar_mapa(clases):
    clases_por_sala = {}
    for clase in sorted(clases, key=lambda c: (c.dia, c.bloque.hora_inicio)):
        for sala in clase.salas.all():
            clases_por_sala.setdefault(sala.pk, []).append(
                f"{clase.get_dia_display()} {clase.bloque.hora_inicio:%H:%M}"
                f"–{clase.bloque.hora_fin:%H:%M} · {clase.asignatura}"
            )

    sectores = {}
    detalle = {}
    for sala in Sala.objects.filter(activa=True):
        sector, piso, orden, lugar = ubicar(sala)
        propias = clases_por_sala.get(sala.pk, [])
        sectores.setdefault(sector, {}).setdefault(piso, []).append(
            {
                "id": sala.pk,
                "nombre": sala.nombre,
                "orden": orden,
                "mia": bool(propias),
                "icono": ICONO_TIPO.get(sala.tipo, "") if sector == "Espacios comunes" else "",
            }
        )
        detalle[sala.pk] = {
            "nombre": sala.nombre,
            "tipo": sala.get_tipo_display(),
            "lugar": lugar,
            "clases": propias,
        }

    # Orden en el plano: los pabellones con pisos a los lados del patio, después
    # la fila de salas numeradas y al final el resto.
    con_pisos = sorted(n for n in sectores if any(sectores[n]))
    sin_pisos = sorted(n for n in sectores if n not in con_pisos)
    abajo = ["Salas numeradas", "Laboratorios", "Talleres"]
    orden = (
        con_pisos[:1]
        + [n for n in sin_pisos if n == "Espacios comunes"]
        + con_pisos[1:]
        + [n for n in abajo if n in sin_pisos]
        + [n for n in sin_pisos if n not in abajo and n != "Espacios comunes"]
    )

    lista = []
    for nombre in orden:
        # reverse=True deja el piso más alto arriba, como en un edificio
        pisos = [
            {"numero": piso, "salas": sorted(salas, key=lambda s: (s["orden"], s["nombre"]))}
            for piso, salas in sorted(sectores[nombre].items(), reverse=True)
        ]
        mas_salas = max(len(piso["salas"]) for piso in pisos)
        if nombre == "Espacios comunes":
            forma = "patio"
        elif nombre in con_pisos:
            forma = "edificio"
        else:
            forma = "bloque"
        lista.append({
            "nombre": nombre,
            "icono": ICONO_SECTOR.get(nombre, "fa-building"),
            "pisos": pisos,
            "forma": forma,
            # Los sectores con más salas por piso ocupan más ancho
            "ancho": "fila" if mas_salas > 12 else "grande" if mas_salas > 4 else "chico",
        })
    return {"sectores": lista, "detalle": detalle}
# ===== Armar el mapa =====
