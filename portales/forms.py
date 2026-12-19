import os
from datetime import datetime, timedelta

from django import forms
from django.conf import settings
from django.utils import timezone

from usuarios.models import perfil

from .cursos import CURSOS_CHOICES, codigo_de_curso
from .models import BloqueHorario, ClaseHorario, HorarioArchivo, ReservaEspacio, Sala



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
    class Meta:
        model = ClaseHorario
        fields = [
            "curso",
            "dia",
            "bloque",
            "asignatura",
            "docente",
            "salas",
            "tipo",
            "grupo",
            "segmento",
        ]
        labels = {
            "curso": "Curso",
            "dia": "Día",
            "bloque": "Bloque de clase",
            "asignatura": "Asignatura",
            "docente": "Profesor/a",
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
        self.fields["salas"].widget.attrs["data-desplegable"] = ""
        # ===== Salas desde el modelo Sala (M4) =====

        # ===== Curso y docente desde listas =====
        # Curso: lista de cursos del liceo. Docente: docentes registrados.
        # Si la clase ya tenía un valor que no está en la lista (por ejemplo
        # las iniciales que vienen del PDF de aSc), se agrega como opción para
        # no perderlo al editar.
        curso_actual = (self.instance.curso or "").strip()
        opciones_curso = list(CURSOS_CHOICES)
        if curso_actual:
            codigo = codigo_de_curso(curso_actual)
            if codigo:
                self.initial.setdefault("curso", codigo)
            else:
                opciones_curso.append((curso_actual, f"{curso_actual} (nombre actual)"))

        self.fields["curso"] = forms.ChoiceField(
            choices=opciones_curso,
            label="Curso",
        )

        docentes = (
            perfil.objects
            .filter(rol__nombre="Docente", usuario__is_active=True)
            .exclude(nombre_completo="")
            .order_by("nombre_completo")
            .values_list("nombre_completo", flat=True)
            .distinct()
        )
        opciones_docente = [("", "Selecciona un docente")] + [
            (nombre, nombre) for nombre in docentes
        ]
        docente_actual = (self.instance.docente or "").strip()
        if docente_actual and docente_actual not in dict(opciones_docente):
            opciones_docente.insert(
                1,
                (docente_actual, f"{docente_actual} (nombre actual)"),
            )

        self.fields["docente"] = forms.ChoiceField(
            choices=opciones_docente,
            label="Profesor/a",
        )
        # ===== Curso y docente desde listas =====

    def clean_curso(self):
        return self.cleaned_data["curso"].strip()

    # ===== Cruces de docente y sala (M6 / HU08) =====
    # Un docente o una sala no puede estar en dos cursos distintos el mismo
    # día y bloque. Si es la misma asignatura se permite: es una clase
    # conjunta (ej. TALLER ELECTIVO con varios cursos y los mismos docentes).
    # El docente puede traer varios nombres ("SA / JBA"): se compara cada
    # nombre por separado. Las salas se comparan por el modelo Sala (M4).
    def clean(self):
        datos = super().clean()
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
        docentes = _nombres(datos.get("docente"), "/")
        salas = {sala.pk: sala.nombre for sala in datos.get("salas") or []}

        otras_clases = (
            ClaseHorario.objects
            .filter(dia=dia, bloque=bloque, segmento__in=segmentos)
            .exclude(curso__iexact=curso)
            .exclude(pk=self.instance.pk)
            .prefetch_related("salas")
        )

        for otra in otras_clases:
            if otra.asignatura.strip().casefold() == asignatura:
                continue  # clase conjunta

            docente_comun = docentes.keys() & _nombres(otra.docente, "/").keys()
            if docente_comun:
                nombres = ", ".join(sorted(docentes[n] for n in docente_comun))
                self.add_error(
                    "docente",
                    f"{nombres} ya tiene clase con "
                    f"{otra.curso} ({otra.asignatura}) el {otra.get_dia_display()} "
                    f"en este bloque.",
                )
                break

            sala_comun = salas.keys() & {sala.pk for sala in otra.salas.all()}
            if sala_comun:
                nombres = ", ".join(sorted(salas[n] for n in sala_comun))
                self.add_error(
                    "salas",
                    f"La sala {nombres} ya está ocupada por "
                    f"{otra.curso} ({otra.asignatura}) el {otra.get_dia_display()} "
                    f"en este bloque.",
                )
                break

        return datos


def _nombres(texto, separadores):
    """Separa "SA / JBA" en {"SA": "SA", "JBA": "JBA"}.
    La clave va en mayúsculas para comparar; el valor es el nombre original."""
    texto = texto or ""
    for separador in separadores:
        texto = texto.replace(separador, "|")
    return {parte.strip().upper(): parte.strip() for parte in texto.split("|") if parte.strip()}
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

    curso = forms.ChoiceField(choices=CURSOS_CHOICES, label="Curso")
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

        if ReservaEspacio.objects.filter(
            espacio=espacio, fecha=fecha, bloque=bloque, estado="aprobada",
        ).exists():
            raise forms.ValidationError(
                "Ese bloque ya está reservado por otro docente."
            )

        if self.docente and ReservaEspacio.objects.filter(
            docente=self.docente,
            espacio=espacio,
            fecha=fecha,
            bloque=bloque,
            estado__in=["pendiente", "aprobada"],
        ).exists():
            raise forms.ValidationError("Ya tienes una solicitud para ese bloque.")

        return datos
