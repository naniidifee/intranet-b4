import os
from datetime import datetime, timedelta

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone

from .cursos import NIVELES
from .docentes import clave_nombre, cuentas_por_nombre, ids_docentes, separar_nombres
from .models import BloqueHorario, ClaseHorario, Curso, HorarioArchivo, ReservaEspacio, Sala
from .reglas_reserva import (
    clases_a_la_hora,
    clases_de_la_sala,
    clases_del_docente,
    otra_reserva_del_docente,
    resumen_de_clases,
)


# ===== Lista de cursos para los formularios (M5) =====
# Muestra los cursos activos agrupados por nivel (1° Medio, 2° Medio...).
# El valor de cada opción es el código ("3B 510"), igual que en las URLs.
# La usan los formularios de portales y de usuarios.
class CursosPorNivel(forms.models.ModelChoiceIterator):
    def __iter__(self):
        yield ("", self.field.empty_label)
        cursos = list(self.queryset)
        for nivel, nombre in NIVELES + [("", "Otros")]:
            opciones = [self.choice(curso) for curso in cursos if curso.nivel == nivel]
            if opciones:
                yield (nombre, opciones)


class CursoField(forms.ModelChoiceField):
    iterator = CursosPorNivel

    def __init__(self, **kwargs):
        kwargs.setdefault("queryset", Curso.objects.filter(activo=True))
        kwargs.setdefault("empty_label", "Selecciona un curso")
        kwargs.setdefault("label", "Curso")
        super().__init__(to_field_name="codigo", **kwargs)

    def label_from_instance(self, curso):
        return curso.nombre_largo

    def incluir(self, curso):
        """Agrega el curso ya guardado, por si ahora está inactivo."""
        self.queryset = Curso.objects.filter(Q(activo=True) | Q(pk=curso.pk))
# ===== Lista de cursos para los formularios (M5) =====


# ===== Lista de docentes con cuenta (M5) =====
# Muestra nombre y RUT, porque puede haber dos docentes con el mismo nombre.
class DocentesField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, usuario):
        return f"{usuario.perfil.nombre_completo} ({usuario.perfil.rut})"
# ===== Lista de docentes con cuenta (M5) =====


class BloqueHorarioForm(forms.ModelForm):
    class Meta:
        model = BloqueHorario
        fields = [
            "tipo",
            "jornada",
            "numero",
            "orden",
            "hora_inicio",
            "hora_fin",
        ]
        labels = {
            "tipo": "Tipo de franja",
            "jornada": "Jornada",
            "numero": "Número de bloque (solo para clases)",
            "orden": "Orden en la jornada",
            "hora_inicio": "Hora de inicio",
            "hora_fin": "Hora de término",
        }
        widgets = {
            "hora_inicio": forms.TimeInput(
                format="%H:%M",
                attrs={"type": "time"},
            ),
            "hora_fin": forms.TimeInput(
                format="%H:%M",
                attrs={"type": "time"},
            ),
        }

    def clean(self):
        datos = super().clean()

        if (
            self.instance.pk
            and (self.instance.clases.exists() or self.instance.reservas.exists())
            and datos.get("tipo") != "clase"
        ):
            self.add_error(
                "tipo",
                "Este bloque tiene clases o reservas asignadas y no puede cambiarse a recreo o almuerzo.",
            )

        return datos

class ClaseHorarioForm(forms.ModelForm):
    curso = CursoField()
    docentes = DocentesField(
        queryset=get_user_model().objects.none(),
        required=False,
        label="Docentes con cuenta",
    )

    class Meta:
        model = ClaseHorario
        fields = [
            "curso",
            "dia",
            "bloque",
            "asignatura",
            "docentes",
            "docente",
            "salas",
            "tipo",
            "grupo",
            "segmento",
        ]
        labels = {
            "dia": "Día",
            "bloque": "Bloque de clase",
            "asignatura": "Asignatura",
            "salas": "Salas o espacios",
            "tipo": "Tipo de asignatura",
            "grupo": "Grupo",
            "segmento": "Parte del bloque",
        }
        widgets = {
            "asignatura": forms.TextInput(attrs={"placeholder": "Asignatura"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["bloque"].queryset = BloqueHorario.objects.filter(
            tipo="clase"
        )

        # ===== Salas desde el modelo Sala (M4) =====
        # Se pueden elegir varias. Se muestran las salas activas y, al editar,
        # también las que la clase ya tenía aunque estén desactivadas.
        salas = Sala.objects.filter(activa=True)
        if self.instance.pk:
            salas = salas | Sala.objects.filter(clases=self.instance)
        self.fields["salas"].queryset = salas.distinct().order_by("nombre")
        # data-desplegable: selector_multiple.js lo muestra como un select normal
        # y deja las salas elegidas debajo (se pueden agregar varias).
        self.fields["salas"].widget.attrs.update({
            "data-desplegable": "",
            "data-vacio": "Selecciona una sala",
            "data-agregar": "Agregar otra sala",
        })
        # ===== Salas desde el modelo Sala (M4) =====

        # ===== Curso y docentes (M5) =====
        # Se ofrecen los docentes activos y, al editar, también los que la
        # clase ya tenía. "Nombre en el horario" guarda el texto del PDF
        # ("SA / JBA"), porque no todos esos docentes tienen cuenta.
        docentes = Q(perfil__rol__nombre="Docente", is_active=True)
        self.nombre_automatico = ""
        if self.instance.pk:
            self.initial["curso"] = self.instance.curso
            self.fields["curso"].incluir(self.instance.curso)
            actuales = list(self.instance.docentes.select_related("perfil"))
            docentes |= Q(pk__in=[usuario.pk for usuario in actuales])
            self.nombre_automatico = _unir_nombres(actuales)

        self.fields["docentes"].queryset = (
            get_user_model().objects
            .filter(docentes, perfil__isnull=False)
            .select_related("perfil")
            .order_by("perfil__nombre_completo")
        )
        self.fields["docentes"].widget.attrs.update({
            "data-desplegable": "",
            "data-vacio": "Selecciona un docente",
            "data-agregar": "Agregar otro docente",
        })
        # El nombre no se escribe: se elige de los que ya están en el horario
        nombres = (
            ClaseHorario.objects.exclude(docente="")
            .order_by("docente").values_list("docente", flat=True).distinct()
        )
        self.fields["docente"] = forms.ChoiceField(
            choices=[("", "Automático: los docentes elegidos")]
            + [(nombre, nombre) for nombre in nombres],
            required=False,
            label="Nombre en el horario",
        )
        # ===== Curso y docentes (M5) =====

    # ===== Nombre que se muestra en el horario (M5) =====
    # Si está vacío, o era el que se armó solo, se arma de nuevo con los
    # docentes elegidos. Si se elige otro nombre del horario sin indicar
    # docentes, se asocian las cuentas que tengan ese nombre.
    def _completar_nombre(self, datos):
        nombre = (datos.get("docente") or "").strip()
        if nombre == self.nombre_automatico:
            nombre = _unir_nombres(datos.get("docentes") or [])
        elif nombre != (self.instance.docente or "").strip() and not datos.get("docentes"):
            datos["docentes"] = self.fields["docentes"].queryset.filter(
                pk__in=ids_docentes(nombre, cuentas_por_nombre())
            )
        datos["docente"] = nombre
        if not nombre and "docentes" not in self.errors and "docente" not in self.errors:
            self.add_error("docentes", "Elige un docente o un nombre del horario.")
    # ===== Nombre que se muestra en el horario (M5) =====

    # ===== Cruces de docente y sala (M6 / HU08) =====
    # Un docente o una sala no puede estar en dos clases el mismo día y bloque:
    # ni en otro curso, ni en el otro grupo (A/B) del mismo curso.
    # Excepción: clase conjunta, como la arma aSc. Es la misma asignatura y
    # comparten al menos DOS docentes (ej. MATEMÁTICA con "JBA / NXG / GTA" en
    # varios cursos). Un docente solo no puede hacer dos clases a la vez.
    def clean(self):
        datos = super().clean()
        self._completar_nombre(datos)
        curso = datos.get("curso")
        dia = datos.get("dia")
        bloque = datos.get("bloque")
        if not (curso and dia and bloque):
            return datos

        asignatura = (datos.get("asignatura") or "").strip().casefold()
        segmento = datos.get("segmento") or "completo"
        segmentos = (
            {"completo", "primera_mitad", "segunda_mitad"}
            if segmento == "completo"
            else {"completo", segmento}
        )
        por_nombre = cuentas_por_nombre()
        docentes = _docentes_de(datos.get("docente"), datos.get("docentes") or [], por_nombre)
        salas = {sala.pk: sala.nombre for sala in datos.get("salas") or []}

        otras_clases = (
            ClaseHorario.objects
            .filter(dia=dia, bloque=bloque, segmento__in=segmentos)
            .exclude(pk=self.instance.pk)
            .select_related("curso")
            .prefetch_related("salas", "docentes__perfil")
        )

        for otra in otras_clases:
            # Mismo curso y grupos que se pisan: ya lo avisa el modelo (M7)
            if otra.curso == curso and {otra.grupo, datos.get("grupo")} != {"A", "B"}:
                continue

            comunes, cantidad = _docentes_en_comun(
                docentes, _docentes_de(otra.docente, otra.docentes.all(), por_nombre)
            )
            if cantidad >= 2 and otra.asignatura.strip().casefold() == asignatura:
                continue  # clase conjunta

            grupo = "" if otra.grupo == "todos" else f", {otra.get_grupo_display()}"
            lugar = (
                f"{otra.curso} ({otra.asignatura}{grupo}) el {otra.get_dia_display()} "
                f"en este bloque."
            )
            if comunes:
                self.add_error("docentes", f"{', '.join(comunes)} ya tiene clase con {lugar}")
                break

            sala_comun = salas.keys() & {sala.pk for sala in otra.salas.all()}
            if sala_comun:
                nombres = ", ".join(sorted(salas[n] for n in sala_comun))
                self.add_error("salas", f"La sala {nombres} ya está ocupada por {lugar}")
                break

        return datos


def _nombres_de_cuentas(usuarios):
    """{id de la cuenta: nombre del docente}"""
    return {usuario.pk: usuario.perfil.nombre_completo.strip() for usuario in usuarios}


def _unir_nombres(usuarios):
    """Nombres de los docentes como en aSc: "Ana Soto / Miguel Díaz"."""
    return " / ".join(sorted(_nombres_de_cuentas(usuarios).values()))


def _docentes_de(texto, usuarios, por_nombre):
    """Docentes de una clase: (nombres del horario, cuentas, nombres de cuentas).
    "NN" se omite: en aSc significa que aún no hay docente."""
    nombres = {
        clave_nombre(nombre): nombre
        for nombre in separar_nombres(texto)
        if "NN" not in clave_nombre(nombre)
    }
    elegidas = _nombres_de_cuentas(usuarios)
    cuentas = elegidas.keys() | ids_docentes(texto, por_nombre)
    return nombres, cuentas, elegidas


def _docentes_en_comun(unos, otros):
    """(nombres para el mensaje, cantidad de docentes) que están en las dos clases."""
    nombres, cuentas, elegidas = unos
    otros_nombres, otras_cuentas, otras_elegidas = otros

    # Dos docentes distintos, con cuenta y el mismo nombre, no chocan
    tocayos = (
        {clave_nombre(nombre) for nombre in elegidas.values()}
        & {clave_nombre(nombre) for nombre in otras_elegidas.values()}
    )
    por_texto = {clave for clave in nombres.keys() & otros_nombres.keys() if clave not in tocayos}
    por_cuenta = cuentas & otras_cuentas

    mensaje = {nombres[clave] for clave in por_texto}
    if not mensaje and por_cuenta:
        mensaje = {
            elegidas.get(pk) or otras_elegidas.get(pk) or "El docente" for pk in por_cuenta
        }
    # Una persona puede coincidir por su cuenta y por su nombre: no se suma dos veces
    return sorted(mensaje), max(len(por_texto), len(por_cuenta))
# ===== Cruces de docente y sala (M6 / HU08) =====

class HorarioArchivoForm(forms.Form):
    """Sube el horario de un curso como PDF o imagen (PNG/JPG)."""

    FIRMAS = {
        ".pdf": (b"%PDF-",),
        ".png": (b"\x89PNG\r\n\x1a\n",),
        ".jpg": (b"\xff\xd8\xff",),
        ".jpeg": (b"\xff\xd8\xff",),
    }
    TAMANO_MAXIMO = 10 * 1024 * 1024  # 10 MB

    curso = CursoField()
    archivo = forms.FileField(
        label="Archivo del horario (PDF o PNG)",
        widget=forms.ClearableFileInput(
            attrs={"accept": ".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"}
        ),
    )

    def clean_archivo(self):
        archivo = self.cleaned_data["archivo"]
        extension = os.path.splitext(archivo.name)[1].lower()

        if extension not in self.FIRMAS:
            raise forms.ValidationError("El archivo debe ser PDF o imagen PNG/JPG.")

        if archivo.size > self.TAMANO_MAXIMO:
            raise forms.ValidationError("El archivo no puede superar los 10 MB.")

        encabezado = archivo.read(8)
        archivo.seek(0)

        if not any(encabezado.startswith(firma) for firma in self.FIRMAS[extension]):
            raise forms.ValidationError(
                "El contenido no coincide con el formato del archivo."
            )
        return archivo
    
    def guardar(self, usuario):
        """Crea o reemplaza el horario del curso y borra el archivo anterior."""
        curso = self.cleaned_data["curso"]
        archivo = self.cleaned_data["archivo"]
    
        horario, _ = HorarioArchivo.objects.get_or_create(curso=curso)
        anterior = horario.archivo.name if horario.archivo else ""
    
        horario.archivo = archivo
        horario.subido_por = usuario
        horario.save()
    
        if anterior and anterior != horario.archivo.name:
            horario.archivo.storage.delete(anterior)
    
        return horario
    
# ===== Importar horarios desde PDF de aSc (M9) =====
# Solo acepta el PDF original exportado desde aSc Horarios (con texto),
# máximo 10 MB. La lectura del contenido la hace portales/importar_asc.py.
class ImportarHorarioPDFForm(forms.Form):
    TAMANO_MAXIMO = 10 * 1024 * 1024  # 10 MB

    archivo = forms.FileField(
        label="PDF de horarios exportado desde aSc Horarios",
        widget=forms.ClearableFileInput(attrs={"accept": ".pdf,application/pdf"}),
    )

    def clean_archivo(self):
        archivo = self.cleaned_data["archivo"]

        if os.path.splitext(archivo.name)[1].lower() != ".pdf":
            raise forms.ValidationError("El archivo debe ser un PDF.")

        if archivo.size > self.TAMANO_MAXIMO:
            raise forms.ValidationError("El archivo no puede superar los 10 MB.")

        encabezado = archivo.read(5)
        archivo.seek(0)
        if encabezado != b"%PDF-":
            raise forms.ValidationError("El contenido no corresponde a un PDF.")

        return archivo
# ===== Importar horarios desde PDF de aSc (M9) =====


def inicio_de_bloque(fecha, bloque):
    """Fecha y hora (con zona horaria) en que empieza un bloque ese día."""
    return timezone.make_aware(datetime.combine(fecha, bloque.hora_inicio))


# ===== Solicitud de reserva (docente) =====
# clean() revisa las reglas en orden y se detiene en la primera que falla:
# 1. día hábil   2. que no haya pasado   3. mínimo y máximo de anticipación
# 4. que el espacio esté libre (sin otra reserva y sin clases)
# 5. que el docente no tenga otra reserva a la misma hora
class SolicitudReservaForm(forms.Form):
    """Datos que envía un docente para pedir un espacio."""

    espacio = forms.ModelChoiceField(
        queryset=Sala.objects.filter(reservable=True, activa=True),
        error_messages={"invalid_choice": "Elige un espacio disponible para reservas."},
    )
    fecha = forms.DateField(input_formats=["%Y-%m-%d"])
    bloque = forms.ModelChoiceField(
        queryset=BloqueHorario.objects.filter(tipo="clase"),
    )
    motivo = forms.CharField(
        max_length=150,
        error_messages={"required": "Indica el motivo o el curso de la reserva."},
    )

    def __init__(self, *args, docente=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.docente = docente

    def clean(self):
        datos = super().clean()
        espacio = datos.get("espacio")
        fecha = datos.get("fecha")
        bloque = datos.get("bloque")

        if not (espacio and fecha and bloque):
            return datos

        ahora = timezone.localtime()

        if fecha.weekday() > 4:
            raise forms.ValidationError("Solo se puede reservar de lunes a viernes.")

        if fecha < ahora.date() or (
            fecha == ahora.date() and bloque.hora_fin <= ahora.time()
        ):
            raise forms.ValidationError("No puedes reservar un bloque que ya pasó.")

        horas = settings.RESERVA_ANTICIPACION_HORAS
        if inicio_de_bloque(fecha, bloque) - ahora < timedelta(hours=horas):
            raise forms.ValidationError(
                f"Debes reservar con al menos {horas} horas de anticipación."
            )

        dias = settings.RESERVA_ANTICIPACION_MAXIMA_DIAS
        if fecha > ahora.date() + timedelta(days=dias):
            raise forms.ValidationError(
                f"Solo puedes reservar hasta {dias} días antes de la fecha."
            )

        if ReservaEspacio.objects.filter(
            espacio=espacio, fecha=fecha, bloque=bloque, estado="aprobada",
        ).exists():
            raise forms.ValidationError(
                "Ese bloque ya está reservado por otro docente."
            )

        # El espacio no puede tener una clase del horario a esa hora
        en_la_sala = clases_a_la_hora(clases_de_la_sala(espacio), fecha, bloque)
        if en_la_sala:
            raise forms.ValidationError(
                f"{espacio} tiene clase a esa hora: {resumen_de_clases(en_la_sala)}."
            )

        if self.docente and ReservaEspacio.objects.filter(
            docente=self.docente,
            espacio=espacio,
            fecha=fecha,
            bloque=bloque,
            estado__in=["pendiente", "aprobada"],
        ).exists():
            raise forms.ValidationError("Ya tienes una solicitud para ese bloque.")

        if self.docente:
            # El docente no puede estar en dos espacios a la vez
            otra = otra_reserva_del_docente(self.docente, fecha, bloque)
            if otra:
                raise forms.ValidationError(
                    f"Ya tienes una reserva en {otra.espacio} a esa hora."
                )

            # Si está en clases a esa hora, la reserva queda para ese curso:
            # se anota al comienzo del motivo para que Administración lo vea.
            suyas = clases_a_la_hora(clases_del_docente(self.docente), fecha, bloque)
            if suyas and datos.get("motivo"):
                datos["motivo"] = f"{resumen_de_clases(suyas)}: {datos['motivo']}"[:150]

        return datos
# ===== Solicitud de reserva (docente) =====
