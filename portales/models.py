import os
import re
import uuid

from django.conf import settings
from django.db import models

from .cursos import etiqueta_curso, nivel_de_curso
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


# ===== Salas y espacios del liceo (M4) =====
# Reemplaza las dos listas fijas que había (salas del horario y espacios
# de reservas). Se edita desde el admin de Django.
# "reservable" indica si los docentes pueden pedirla en Reservar espacios.
class Sala(models.Model):
    TIPOS = [
        ("sala", "Sala de clases"),
        ("laboratorio", "Laboratorio"),
        ("taller", "Taller"),
        ("gimnasio", "Gimnasio"),
        ("biblioteca", "Biblioteca"),
        ("exterior", "Espacio exterior"),
        ("otro", "Otro"),
    ]

    nombre = models.CharField(max_length=50, unique=True)
    tipo = models.CharField(max_length=20, choices=TIPOS, default="sala")
    pabellon = models.CharField("pabellón", max_length=50, blank=True)
    capacidad = models.PositiveSmallIntegerField(null=True, blank=True)
    reservable = models.BooleanField(default=False)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "sala o espacio"
        verbose_name_plural = "salas y espacios"

    def __str__(self):
        return self.nombre

    @staticmethod
    def clave(nombre):
        """Clave para comparar nombres: "MAT 1", "mat1" y "MAT1" son la misma sala."""
        return "".join((nombre or "").split()).upper()

    @classmethod
    def buscar_o_crear(cls, nombre):
        """Devuelve la sala con ese nombre (sin importar espacios ni mayúsculas)
        o la crea si no existe."""
        clave = cls.clave(nombre)
        for sala in cls.objects.all():
            if cls.clave(sala.nombre) == clave:
                return sala
        return cls.objects.create(nombre=nombre.strip())
# ===== Salas y espacios del liceo (M4) =====


# ===== Cursos del liceo (M5) =====
# Reemplaza la lista fija que estaba en cursos.py. Se edita desde el admin.
# Lo usan las clases, los usuarios y los horarios subidos como archivo, así
# "1c510" y "1C 510" ya no pueden quedar como dos cursos distintos.
class Curso(models.Model):
    codigo = models.CharField("código", max_length=25, unique=True)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["codigo"]
        verbose_name = "curso"
        verbose_name_plural = "cursos"

    def __str__(self):
        return self.codigo

    @property
    def nivel(self):
        return nivel_de_curso(self.codigo)

    @property
    def nombre_largo(self):
        """Nombre para las listas: "3° Medio B — Turismo (510)"."""
        if not self.nivel:
            return self.codigo
        return f"{self.nivel}° Medio {etiqueta_curso(self.codigo)}"

    @staticmethod
    def clave(codigo):
        """Clave para comparar: "1c510" y "1C 510" son el mismo curso."""
        return "".join((codigo or "").split()).upper()

    @classmethod
    def buscar(cls, codigo):
        """Devuelve el curso con ese código (sin importar espacios ni
        mayúsculas) o None si no existe."""
        clave = cls.clave(codigo)
        for curso in cls.objects.all():
            if cls.clave(curso.codigo) == clave:
                return curso
        return None

    def clean(self):
        from django.core.exceptions import ValidationError

        repetido = Curso.buscar(self.codigo)
        if repetido and repetido.pk != self.pk:
            raise ValidationError({"codigo": f"Ya existe el curso {repetido}."})
# ===== Cursos del liceo (M5) =====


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

    curso = models.ForeignKey(
        Curso,
        on_delete=models.PROTECT,
        related_name="clases",
    )
    dia = models.PositiveSmallIntegerField(choices=DIAS)
    bloque = models.ForeignKey(
        BloqueHorario,
        on_delete=models.PROTECT,
        related_name="clases",
    )
    asignatura = models.CharField(max_length=100)
    # Docentes con cuenta en la intranet (M5): con esto se arma "Mi horario".
    docentes = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="clases_docente",
    )
    # Nombre que se muestra en el horario, tal como viene del PDF de aSc.
    # 200 caracteres: en aSc una clase puede tener muchos docentes ("SA / JBA / NXG / ...")
    docente = models.CharField(max_length=200)
    # Una clase puede usar varias salas a la vez (ej. "MAT4, MAT9" en aSc)
    salas = models.ManyToManyField(Sala, blank=True, related_name="clases")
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
            "curso__codigo",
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

    @property
    def sala(self):
        """Nombres de las salas separados por coma (para mostrar en plantillas).
        Usa prefetch_related("salas") en las consultas para no repetir consultas."""
        return ", ".join(sala.nombre for sala in self.salas.all())

    # ===== Grupos y segmentos que se pisan (M7) =====
    # Dos clases del mismo curso, día y bloque chocan si se cruzan en el
    # grupo Y en el tiempo a la vez:
    #   - grupo: "Curso completo" cruza con todos; A con A; A no cruza con B.
    #   - tiempo: "Bloque completo" cruza con todo; 1ª mitad no cruza con 2ª mitad.
    # Así se permite, por ejemplo, Grupo A y Grupo B en el mismo bloque.
    def clean(self):
        from django.core.exceptions import ValidationError

        if not (self.curso_id and self.dia and self.bloque_id):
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
                curso_id=self.curso_id,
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
    curso = re.sub(r"[^A-Za-z0-9]+", "-", instance.curso.codigo).strip("-") or "curso"
    return f"horarios/{curso}-{uuid.uuid4().hex[:8]}{extension}"


class HorarioArchivo(models.Model):
    """Horario de un curso subido como PDF o imagen."""

    curso = models.OneToOneField(
        Curso,
        on_delete=models.PROTECT,
        related_name="horario_archivo",
    )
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
        ordering = ["curso__codigo"]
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
        curso = re.sub(r"[^A-Za-z0-9]+", "-", self.curso.codigo).strip("-") or "curso"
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
    espacio = models.ForeignKey(
        Sala,
        on_delete=models.PROTECT,
        related_name="reservas",
        limit_choices_to={"reservable": True},
    )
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
            f"{self.espacio} - "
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