import os
import re
import uuid

from django.conf import settings
from django.db import models
# Create your models here.

class BloqueHorario(models.Model):
    TIPOS = [
        ("clase", "Bloque de clases"),
        ("recreo", "Recreo"),
        ("almuerzo", "Almuerzo"),
    ]

    JORNADAS = [
        ("manana", "Mañana"),
        ("tarde", "Tarde"),
    ]

    numero = models.PositiveSmallIntegerField(
        unique=True,
        null=True,
        blank=True,
    )
    orden = models.PositiveSmallIntegerField(default=1)
    tipo = models.CharField(
        max_length=10,
        choices=TIPOS,
        default="clase",
    )
    jornada = models.CharField(
        max_length=10,
        choices=JORNADAS,
        default="manana",
    )
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()

    class Meta:
        ordering = ["jornada", "orden", "hora_inicio"]
        verbose_name = "bloque horario"
        verbose_name_plural = "bloques horarios"

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.hora_inicio and self.hora_fin and self.hora_fin <= self.hora_inicio:
            raise ValidationError(
                "La hora de término debe ser posterior a la de inicio."
            )

        if self.tipo == "clase" and not self.numero:
            raise ValidationError("Los bloques de clase deben tener un número.")

        # ===== Bloques superpuestos (M8) =====
        # En una misma jornada, dos bloques no pueden cruzarse en horario.
        # Bloques seguidos (uno termina 09:15 y el otro empieza 09:15) sí se permiten.
        if self.hora_inicio and self.hora_fin and self.jornada:
            superpuesto = (
                BloqueHorario.objects
                .filter(
                    jornada=self.jornada,
                    hora_inicio__lt=self.hora_fin,
                    hora_fin__gt=self.hora_inicio,
                )
                .exclude(pk=self.pk)
                .first()
            )

            if superpuesto:
                raise ValidationError(
                    f"Se superpone con {superpuesto} en la jornada "
                    f"{self.get_jornada_display()}."
                )
        # ===== Bloques superpuestos (M8) =====

    def __str__(self):
        if self.numero:
            etiqueta = f"Bloque {self.numero}"
        else:
            etiqueta = self.get_tipo_display()

        return (
            f"{etiqueta} "
            f"({self.hora_inicio:%H:%M}–{self.hora_fin:%H:%M})"
        )


class ClaseHorario(models.Model):
    DIAS = [
        (1, "Lunes"),
        (2, "Martes"),
        (3, "Miércoles"),
        (4, "Jueves"),
        (5, "Viernes"),
    ]

    TIPOS = [
        ("normal", "Clase normal"),
        ("electiva", "Electiva"),
        ("especialidad", "Especialidad"),
        ("taller", "Taller"),
    ]

    GRUPOS = [
        ("todos", "Curso completo"),
        ("A", "Grupo A"),
        ("B", "Grupo B"),
    ]

    SEGMENTOS = [
        ("completo", "Bloque completo"),
        ("primera_mitad", "Primera mitad"),
        ("segunda_mitad", "Segunda mitad"),
    ]

    curso = models.CharField(max_length=25)
    dia = models.PositiveSmallIntegerField(choices=DIAS)
    bloque = models.ForeignKey(
        BloqueHorario,
        on_delete=models.PROTECT,
        related_name="clases",
    )
    asignatura = models.CharField(max_length=100)
    # 200 caracteres: en aSc una clase puede tener muchos docentes ("SA / JBA / NXG / ...")
    docente = models.CharField(max_length=200)
    sala = models.CharField(max_length=50, blank=True)
    tipo = models.CharField(
        max_length=20,
        choices=TIPOS,
        default="normal",
    )
    grupo = models.CharField(
        max_length=10,
        choices=GRUPOS,
        default="todos",
    )
    segmento = models.CharField(
        max_length=20,
        choices=SEGMENTOS,
        default="completo",
    )

    class Meta:
        ordering = [
            "curso",
            "dia",
            "bloque__jornada",
            "bloque__orden",
            "segmento",
            "grupo",
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["curso", "dia", "bloque", "grupo", "segmento"],
                name='horario_unico_por_grupo_y_segmento_portales',
            ),
        ]
        verbose_name = "clase de horario"
        verbose_name_plural = "clases de horario"

    # ===== Grupos y segmentos que se pisan (M7) =====
    # Dos clases del mismo curso, día y bloque chocan si se cruzan en el
    # grupo Y en el tiempo a la vez:
    #   - grupo: "Curso completo" cruza con todos; A con A; A no cruza con B.
    #   - tiempo: "Bloque completo" cruza con todo; 1ª mitad no cruza con 2ª mitad.
    # Así se permite, por ejemplo, Grupo A y Grupo B en el mismo bloque.
    def clean(self):
        from django.core.exceptions import ValidationError

        if not (self.curso and self.dia and self.bloque_id):
            return

        grupos = (
            {"todos", "A", "B"} if self.grupo == "todos"
            else {"todos", self.grupo}
        )
        segmentos = (
            {"completo", "primera_mitad", "segunda_mitad"}
            if self.segmento == "completo"
            else {"completo", self.segmento}
        )

        choque = (
            ClaseHorario.objects
            .filter(
                curso__iexact=self.curso.strip(),
                dia=self.dia,
                bloque_id=self.bloque_id,
                grupo__in=grupos,
                segmento__in=segmentos,
            )
            .exclude(pk=self.pk)
            .first()
        )

        if choque:
            raise ValidationError(
                f"Choca con {choque.asignatura} "
                f"({choque.get_grupo_display()}, {choque.get_segmento_display()}) "
                f"del {choque.curso} el {choque.get_dia_display()} en este bloque."
            )
    # ===== Grupos y segmentos que se pisan (M7) =====

    def __str__(self):
        return f"{self.curso} - {self.get_dia_display()} - {self.asignatura}"

def ruta_horario(instance, filename):
    """Guarda el archivo dentro de horarios con un nombre único."""
    extension = os.path.splitext(filename)[1].lower()
    curso = re.sub(r"[^A-Za-z0-9]+", "-", instance.curso).strip("-") or "curso"
    return f"horarios/{curso}-{uuid.uuid4().hex[:8]}{extension}"


class HorarioArchivo(models.Model):
    """Horario de un curso subido como PDF o imagen."""

    curso = models.CharField(max_length=25, unique=True)
    archivo = models.FileField(upload_to=ruta_horario)
    actualizado = models.DateTimeField(auto_now=True)
    subido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        ordering = ["curso"]
        verbose_name = "horario en archivo"
        verbose_name_plural = "horarios en archivo"

    def __str__(self):
        return f"Horario {self.curso}"

    @property
    def extension(self):
        return os.path.splitext(self.archivo.name)[1].lower()

    @property
    def es_pdf(self):
        return self.extension == ".pdf"

    @property
    def es_imagen(self):
        return self.extension in {".png", ".jpg", ".jpeg"}

    @property
    def nombre_descarga(self):
        curso = re.sub(r"[^A-Za-z0-9]+", "-", self.curso).strip("-") or "curso"
        return f"horario-{curso}{self.extension}"

    def delete(self, *args, **kwargs):
        nombre = self.archivo.name
        almacenamiento = self.archivo.storage
        resultado = super().delete(*args, **kwargs)
        if nombre:
            almacenamiento.delete(nombre)
        return resultado


class ReservaEspacio(models.Model):
    """Solicitud de un docente para usar un espacio del liceo."""

    ESPACIOS = [
        ("biblioteca", "Biblioteca"),
        ("laboratorio", "Laboratorio"),
        ("gimnasio", "Gimnasio"),
        ("cancha", "Cancha"),
        ("patio_central", "Patio central"),
    ]

    ESTADOS = [
        ("pendiente", "Pendiente"),
        ("aprobada", "Aprobada"),
        ("rechazada", "Rechazada"),
        ("cancelada", "Cancelada"),
    ]

    docente = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reservas_espacios",
    )
    espacio = models.CharField(max_length=30, choices=ESPACIOS)
    fecha = models.DateField()
    bloque = models.ForeignKey(
        BloqueHorario,
        on_delete=models.PROTECT,
        related_name="reservas",
    )
    motivo = models.CharField(max_length=150)
    estado = models.CharField(
        max_length=10,
        choices=ESTADOS,
        default="pendiente",
    )
    creada = models.DateTimeField(auto_now_add=True)
    revisada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    revisada_en = models.DateTimeField(null=True, blank=True)
    comentario_admin = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-creada"]
        verbose_name = "reserva de espacio"
        verbose_name_plural = "reservas de espacios"
        constraints = [
            models.UniqueConstraint(
                fields=["espacio", "fecha", "bloque"],
                condition=models.Q(estado="aprobada"),
                name="reserva_aprobada_unica",
            ),
            models.UniqueConstraint(
                fields=["docente", "espacio", "fecha", "bloque"],
                condition=models.Q(estado__in=["pendiente", "aprobada"]),
                name="reserva_activa_unica_por_docente",
            ),
        ]

    def __str__(self):
        return (
            f"{self.get_espacio_display()} - "
            f"{self.fecha:%d/%m/%Y} - {self.get_estado_display()}"
        )

from django.conf import settings
from django.db import models


class SolicitudRecuperacion(models.Model):
    ESTADOS = [
        ("pendiente", "Pendiente"),
        ("atendida", "Atendida"),
        ("rechazada", "Rechazada"),
    ]

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="solicitudes_recuperacion",
    )
    correo_contacto = models.EmailField(blank=True)
    estado = models.CharField(max_length=20, choices=ESTADOS, default="pendiente")
    creada_en = models.DateTimeField(auto_now_add=True)
    actualizada_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-creada_en"]

    def __str__(self):
        return f"Solicitud #{self.pk} - {self.usuario} ({self.estado})"