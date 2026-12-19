"""Importación de horarios desde el PDF que genera aSc Horarios (M9 / HU15).

El PDF de aSc trae una página por curso con texto real (no imagen):
- columna izquierda: número de bloque y horas (o RECREO / ALMUERZO),
- una columna por día (Lu a Vi),
- en cada celda: asignatura (letra grande), docentes arriba y sala abajo,
- celdas partidas en dos = Grupo A (izquierda) y Grupo B (derecha).

Flujo: leer_pdf_asc() -> vista previa -> aplicar_importacion().
"""

import re
from collections import Counter
from datetime import time

import pdfplumber
from django.db import transaction

from .docentes import cuentas_por_nombre, ids_docentes
from .models import BloqueHorario, ClaseHorario, Curso, Sala

TOLERANCIA = 1.5
MAX_PAGINAS = 100


class ImportacionError(Exception):
    """El archivo no tiene el formato esperado de aSc Horarios."""


# ===== Utilidades de geometría =====
# Las líneas de la tabla vienen como segmentos. Estas funciones revisan
# si hay una línea horizontal o vertical en una posición dada.
def _horizontales(pagina):
    return [
        (linea["x0"], linea["x1"], linea["top"])
        for linea in pagina.lines
        if abs(linea["top"] - linea["bottom"]) < 1
    ]


def _verticales(pagina):
    return [
        (linea["x0"], linea["top"], linea["bottom"])
        for linea in pagina.lines
        if abs(linea["x0"] - linea["x1"]) < 1
    ]


def _hay_horizontal(segmentos, x0, x1, y):
    return any(
        abs(sy - y) < TOLERANCIA and sx0 <= x0 + TOLERANCIA and sx1 >= x1 - TOLERANCIA
        for sx0, sx1, sy in segmentos
    )


def _hay_vertical(segmentos, x, y0, y1):
    return any(
        abs(sx - x) < TOLERANCIA and st <= y0 + TOLERANCIA and sb >= y1 - TOLERANCIA
        for sx, st, sb in segmentos
    )


def _centro_y(palabra):
    return (palabra["top"] + palabra["bottom"]) / 2


def _centro_x(palabra):
    return (palabra["x0"] + palabra["x1"]) / 2
# ===== Utilidades de geometría =====


# ===== Filas de la tabla (bloques y pausas) =====
# Lee la columna izquierda: "1 8:00 - 8:45", "1er RECREO 9:30 - 9:50", etc.
def _leer_filas(pagina, ys, x_limite):
    palabras = [p for p in pagina.extract_words() if p["x1"] <= x_limite + TOLERANCIA]
    filas = []

    for y0, y1 in zip(ys, ys[1:]):
        texto = " ".join(p["text"] for p in palabras if y0 <= _centro_y(p) < y1)
        horas = re.findall(r"\d{1,2}:\d{2}", texto)
        if len(horas) < 2:
            continue  # encabezado de días u otra fila sin horas

        numero = re.match(r"^\s*(\d+)\b", texto)
        es_pausa = not numero or "RECREO" in texto.upper() or "ALMUERZO" in texto.upper()
        if es_pausa:
            tipo = "almuerzo" if "ALMUERZO" in texto.upper() else "recreo"
        else:
            tipo = "clase"

        filas.append({
            "y0": y0,
            "y1": y1,
            "tipo": tipo,
            "numero": None if es_pausa else int(numero.group(1)),
            "inicio": horas[0].zfill(5),
            "fin": horas[1].zfill(5),
        })

    return filas
# ===== Filas de la tabla (bloques y pausas) =====


# ===== Contenido de una celda =====
# Asignatura = palabras de letra más grande (por líneas).
# Docente = el resto de palabras en la mitad superior; sala = mitad inferior.
def _agrupar_lineas(palabras, ancho_celda=None):
    """Agrupa palabras por línea. Con ancho_celda devuelve también qué
    fracción del ancho de la celda ocupa cada línea."""
    lineas = []
    for palabra in sorted(palabras, key=lambda p: (p["top"], p["x0"])):
        if lineas and abs(lineas[-1][0]["top"] - palabra["top"]) < 2:
            lineas[-1].append(palabra)
        else:
            lineas.append([palabra])

    resultado = []
    for linea in lineas:
        linea = sorted(linea, key=lambda p: p["x0"])
        texto = " ".join(p["text"] for p in linea)
        if ancho_celda:
            ancho = (linea[-1]["x1"] - linea[0]["x0"]) / ancho_celda
            resultado.append([texto, round(ancho, 3)])
        else:
            resultado.append(texto)
    return resultado


def _leer_celda(palabras, x0, x1, y0, y1):
    en_celda = [
        p for p in palabras
        if x0 <= _centro_x(p) < x1 and y0 <= _centro_y(p) < y1
    ]
    if not en_celda:
        return None

    mayor = max(p["size"] for p in en_celda)
    asignatura = [p for p in en_celda if abs(p["size"] - mayor) < 0.3]
    resto = [p for p in en_celda if p not in asignatura]
    medio = (y0 + y1) / 2

    docente = " ".join(_agrupar_lineas([p for p in resto if _centro_y(p) < medio]))
    sala = " ".join(_agrupar_lineas([p for p in resto if _centro_y(p) >= medio]))

    # aSc escribe "Grupo 1" / "Grupo 2" junto al docente: se quita del texto
    docente = re.sub(r"\s*\bGrupo\s+\d+\b\s*", " ", docente).strip()

    return {
        "lineas_asignatura": _agrupar_lineas(asignatura, x1 - x0),
        "docente": docente,
        "sala": sala.strip(),
    }
# ===== Contenido de una celda =====


# ===== Lectura de una página (un curso) =====
# Detecta columnas (días) y filas (bloques), une las filas que forman una
# misma celda (ej. bloques 1-2) y separa las celdas partidas en grupos A/B.
def _leer_pagina(pagina):
    horizontales = _horizontales(pagina)
    verticales = _verticales(pagina)
    if not horizontales or not verticales:
        raise ImportacionError("La página no contiene una tabla de horario.")

    # Columnas: líneas verticales que cruzan la fila de encabezado (días)
    ys_todas = sorted({round(y, 1) for _, _, y in horizontales})
    encabezado_arriba, encabezado_abajo = ys_todas[0], ys_todas[1]
    columnas = sorted({
        round(x, 1) for x, top, bottom in verticales
        if top <= encabezado_arriba + TOLERANCIA and bottom >= encabezado_abajo - TOLERANCIA
    })
    if len(columnas) != 7:
        raise ImportacionError(
            "No se reconocen las 5 columnas de días (Lunes a Viernes)."
        )

    # Filas: líneas horizontales que parten en el borde izquierdo
    izquierda = columnas[0]
    ys = sorted({round(y, 1) for x0, _, y in horizontales if x0 <= izquierda + TOLERANCIA})
    filas = _leer_filas(pagina, ys, columnas[1])
    if not any(fila["tipo"] == "clase" for fila in filas):
        raise ImportacionError("No se encontraron bloques de clases en la página.")

    palabras = pagina.extract_words(extra_attrs=["size"])
    curso = (pagina.extract_text() or "").split("\n")[0].strip()

    clases = []
    for indice_dia, (cx0, cx1) in enumerate(zip(columnas[1:], columnas[2:]), start=1):
        mitad = (cx0 + cx1) / 2
        i = 0
        while i < len(filas):
            # Unir filas mientras no haya línea horizontal que las separe
            j = i
            while (
                j + 1 < len(filas)
                and not _hay_horizontal(horizontales, cx0, cx1, filas[j]["y1"])
                and not _hay_horizontal(horizontales, cx0, mitad, filas[j]["y1"])
            ):
                j += 1

            y0, y1 = filas[i]["y0"], filas[j]["y1"]
            numeros = [f["numero"] for f in filas[i:j + 1] if f["tipo"] == "clase"]

            partes = [("todos", cx0, cx1)]
            if _hay_vertical(verticales, mitad, y0, y1):
                partes = [("A", cx0, mitad), ("B", mitad, cx1)]

            for grupo, x0, x1 in partes:
                celda = _leer_celda(palabras, x0, x1, y0, y1)
                if celda and numeros:
                    clases.append({
                        "dia": indice_dia,
                        "bloques": numeros,
                        "grupo": grupo,
                        **celda,
                    })
            i = j + 1

    return curso, filas, clases
# ===== Lectura de una página (un curso) =====


# ===== Unión de palabras cortadas =====
# aSc corta palabras largas en dos líneas ("ESPECIALID" / "ADES").
# Se arma un vocabulario con las palabras que aparecen completas en el PDF.
# En cada salto de línea se unen las palabras solo si la línea llena la
# celda (más del 80 % del ancho), la primera no es una palabra corta
# y ninguna de las dos es una palabra conocida.
ANCHO_LINEA_LLENA = 0.8


def _vocabulario(todas_las_lineas):
    vocabulario = set()
    for lineas in todas_las_lineas:
        for n, (linea, _) in enumerate(lineas):
            tokens = linea.split()
            for k, token in enumerate(tokens):
                es_primero = k == 0 and n > 0
                es_ultimo = k == len(tokens) - 1 and n < len(lineas) - 1
                if not (es_primero or es_ultimo):
                    vocabulario.add(token)
    return vocabulario


def _unir_asignatura(lineas, vocabulario):
    """Devuelve (texto, unida). unida=True si se juntó una palabra cortada."""
    if not lineas:
        return "", False

    texto, ancho_anterior = lineas[0]
    unida = False
    for siguiente, ancho in lineas[1:]:
        anterior = texto.split()[-1] if texto.split() else ""
        primero = siguiente.split()[0] if siguiente.split() else ""
        palabra_cortada = (
            ancho_anterior >= ANCHO_LINEA_LLENA
            and len(anterior) > 3  # "LA", "DE", "Y" nunca son pedazos
            and anterior not in vocabulario
            and primero not in vocabulario
            and not anterior.endswith((",", ".", "-"))
        )
        if anterior + primero in vocabulario or palabra_cortada:
            texto += siguiente
            unida = True
        else:
            texto += " " + siguiente
        ancho_anterior = ancho
    return texto.strip(), unida
# ===== Unión de palabras cortadas =====


# ===== Tipo de clase =====
# Se deduce del nombre: "TALLER ..." -> taller; "... ELECTIVO" -> electiva.
def _tipo_clase(asignatura):
    nombre = asignatura.upper()
    if nombre.startswith("TALLER"):
        return "taller"
    if "ELECTIV" in nombre:
        return "electiva"
    return "normal"
# ===== Tipo de clase =====


# ===== Lectura del PDF completo =====
# Devuelve un diccionario simple (se puede guardar en la sesión) con los
# bloques, las clases por curso y los avisos para revisar.
def leer_pdf_asc(archivo):
    try:
        pdf = pdfplumber.open(archivo)
    except Exception as error:  # PDF dañado o no es PDF
        raise ImportacionError("No se pudo abrir el archivo como PDF.") from error

    with pdf:
        if not pdf.pages:
            raise ImportacionError("El PDF no tiene páginas.")
        if len(pdf.pages) > MAX_PAGINAS:
            raise ImportacionError(f"El PDF tiene más de {MAX_PAGINAS} páginas.")

        paginas = []
        for numero_pagina, pagina in enumerate(pdf.pages, start=1):
            if not (pagina.extract_text() or "").strip():
                raise ImportacionError(
                    f"La página {numero_pagina} no tiene texto: parece una imagen "
                    "escaneada. Usa el PDF original exportado desde aSc Horarios."
                )
            try:
                paginas.append(_leer_pagina(pagina))
            except ImportacionError as error:
                raise ImportacionError(f"Página {numero_pagina}: {error}") from error

    # Estructura de bloques: debe ser igual en todas las páginas
    estructuras = Counter(
        tuple((f["tipo"], f["numero"], f["inicio"], f["fin"]) for f in filas)
        for _, filas, _ in paginas
    )
    if len(estructuras) > 1:
        raise ImportacionError(
            "Las páginas del PDF tienen bloques horarios distintos entre sí. "
            "Importa cursos con la misma estructura de bloques."
        )

    bloques = _bloques_desde_filas(paginas[0][1])

    vocabulario = _vocabulario(
        clase["lineas_asignatura"] for _, _, clases in paginas for clase in clases
    )

    cursos = {}
    avisos = []
    unidas = set()
    nombres_dia = dict(ClaseHorario.DIAS)
    for curso, _, clases in paginas:
        lista = []
        for clase in clases:
            asignatura, unida = _unir_asignatura(clase.pop("lineas_asignatura"), vocabulario)
            if unida:
                unidas.add(asignatura)
            clase["asignatura"] = asignatura[:100]
            clase["docente"] = clase["docente"][:200]
            clase["sala"] = clase["sala"][:50]
            clase["tipo"] = _tipo_clase(asignatura)

            motivos = []
            if not asignatura:
                motivos.append("no tiene asignatura")
            if not clase["docente"]:
                motivos.append("no tiene docente")
            if "," in asignatura and not clase["docente"]:
                motivos.append("la asignatura parece un nombre de docente")
            if motivos:
                clase["revisar"] = True
                avisos.append({
                    "curso": curso,
                    "dia": nombres_dia[clase["dia"]],
                    "bloques": "-".join(str(n) for n in clase["bloques"]),
                    "asignatura": asignatura,
                    "motivo": "; ".join(motivos),
                })
            lista.append(clase)

        if curso in cursos:
            raise ImportacionError(f"El curso {curso} aparece en más de una página.")
        cursos[curso] = lista

    return {
        "bloques": bloques,
        "cursos": cursos,
        "avisos": avisos,
        "unidas": sorted(unidas),
    }


def _bloques_desde_filas(filas):
    """Asigna jornada (antes o después del almuerzo) y orden dentro de ella."""
    bloques = []
    jornada = "manana"
    orden = 0
    for fila in filas:
        orden += 1
        bloques.append({
            "tipo": fila["tipo"],
            "numero": fila["numero"],
            "jornada": jornada,
            "orden": orden,
            "inicio": fila["inicio"],
            "fin": fila["fin"],
        })
        if fila["tipo"] == "almuerzo":
            jornada, orden = "tarde", 0
    return bloques
# ===== Lectura del PDF completo =====


# ===== Comparar bloques del PDF con los del sistema =====
# Para la vista previa: qué bloques se actualizan, cuáles se crean y
# cuáles del sistema no están en el PDF (se dejan tal cual).
def _hora(texto):
    horas, minutos = texto.split(":")
    return time(int(horas), int(minutos))


def _buscar_bloque(bloque, existentes):
    if bloque["tipo"] == "clase":
        return next((b for b in existentes if b.numero == bloque["numero"]), None)
    return next(
        (
            b for b in existentes
            if b.tipo != "clase"
            and b.jornada == bloque["jornada"]
            and b.orden == bloque["orden"]
        ),
        None,
    )


def comparar_bloques(datos):
    existentes = list(BloqueHorario.objects.all())
    usados = set()
    cambios = []

    for bloque in datos["bloques"]:
        actual = _buscar_bloque(bloque, existentes)
        nombre = (
            f"Bloque {bloque['numero']}" if bloque["tipo"] == "clase"
            else dict(BloqueHorario.TIPOS)[bloque["tipo"]]
        )
        nuevo = f"{bloque['inicio']}–{bloque['fin']}"
        if actual is None:
            cambios.append({"accion": "crear", "nombre": nombre, "antes": "", "despues": nuevo})
        else:
            usados.add(actual.pk)
            antes = f"{actual.hora_inicio:%H:%M}–{actual.hora_fin:%H:%M}"
            if antes != nuevo or actual.jornada != bloque["jornada"] or actual.tipo != bloque["tipo"]:
                cambios.append({"accion": "actualizar", "nombre": nombre, "antes": antes, "despues": nuevo})

    sin_usar = [b for b in existentes if b.pk not in usados]
    return cambios, sin_usar
# ===== Comparar bloques del PDF con los del sistema =====


# ===== Guardar la importación =====
# En una sola transacción: ajusta los bloques del sistema a los del PDF
# (sin borrar ninguno, así las reservas existentes se conservan), borra las
# clases de los cursos importados y crea las nuevas (una por bloque).
# Las salas del PDF ("MAT4,MAT9") se buscan en el modelo Sala y, si no
# existen, se crean (M4). Lo mismo con los cursos (M5).
# Los docentes se asocian a su cuenta por el nombre; las asociaciones hechas
# a mano en el mismo curso y con el mismo texto ("SA / JBA") se conservan.
@transaction.atomic
def aplicar_importacion(datos):
    existentes = list(BloqueHorario.objects.select_for_update())
    por_numero = {}

    for bloque in datos["bloques"]:
        actual = _buscar_bloque(bloque, existentes)
        if actual is None:
            actual = BloqueHorario(numero=bloque["numero"])
            existentes.append(actual)
        actual.tipo = bloque["tipo"]
        actual.jornada = bloque["jornada"]
        actual.orden = bloque["orden"]
        actual.hora_inicio = _hora(bloque["inicio"])
        actual.hora_fin = _hora(bloque["fin"])
        actual.save()
        if bloque["tipo"] == "clase":
            por_numero[bloque["numero"]] = actual

    salas = {Sala.clave(sala.nombre): sala for sala in Sala.objects.all()}

    def salas_de(texto):
        resultado = []
        for nombre in re.split(r"[,/]", texto or ""):
            nombre = nombre.strip()
            if not nombre:
                continue
            clave = Sala.clave(nombre)
            if clave not in salas:
                salas[clave] = Sala.objects.create(nombre=nombre)
            resultado.append(salas[clave])
        return resultado

    cursos = {Curso.clave(curso.codigo): curso for curso in Curso.objects.all()}
    cuentas = cuentas_por_nombre()

    eliminadas = 0
    nuevas = []
    salas_por_clase = []
    docentes_por_clase = []
    for codigo, clases in datos["cursos"].items():
        clave = Curso.clave(codigo)
        if clave not in cursos:
            cursos[clave] = Curso.objects.create(codigo=codigo)
        curso = cursos[clave]

        anteriores = ClaseHorario.objects.filter(curso=curso)
        asociados = {}
        for texto, usuario_id in (
            anteriores.order_by()
            .filter(docentes__isnull=False)
            .values_list("docente", "docentes")
        ):
            asociados.setdefault(texto, set()).add(usuario_id)
        eliminadas += anteriores.count()
        anteriores.delete()
        for clase in clases:
            salas_clase = salas_de(clase["sala"])
            docentes_clase = (
                ids_docentes(clase["docente"], cuentas)
                | asociados.get(clase["docente"], set())
            )
            for numero in clase["bloques"]:
                nuevas.append(ClaseHorario(
                    curso=curso,
                    dia=clase["dia"],
                    bloque=por_numero[numero],
                    asignatura=clase["asignatura"],
                    docente=clase["docente"],
                    tipo=clase["tipo"],
                    grupo=clase["grupo"],
                    segmento="completo",
                ))
                salas_por_clase.append(salas_clase)
                docentes_por_clase.append(docentes_clase)

    ClaseHorario.objects.bulk_create(nuevas)

    Relacion = ClaseHorario.salas.through
    Relacion.objects.bulk_create([
        Relacion(clasehorario_id=nueva.pk, sala_id=sala.pk)
        for nueva, salas_clase in zip(nuevas, salas_por_clase)
        for sala in {s.pk: s for s in salas_clase}.values()
    ])

    RelacionDocente = ClaseHorario.docentes.through
    RelacionDocente.objects.bulk_create([
        RelacionDocente(clasehorario_id=nueva.pk, user_id=usuario_id)
        for nueva, docentes_clase in zip(nuevas, docentes_por_clase)
        for usuario_id in docentes_clase
    ])
    return {"cursos": len(datos["cursos"]), "clases": len(nuevas), "eliminadas": eliminadas}
# ===== Guardar la importación =====
