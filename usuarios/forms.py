from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.db import transaction
from django.core.exceptions import ValidationError

from portales.docentes import asociar_clases, claves_del_docente, nombres_disponibles
from portales.forms import CursoField
from .models import Rol, perfil, SolicitudRecuperacion
from .validators import MENSAJE_FORMATO_RUT, PATRON_RUT_HTML, validar_nombre, validar_rut


ROLES = [
    ("Administrador", "Administrador"),
    ("Estudiante", "Estudiante"),
    ("Docente", "Docente"),
    ("Inspectoría", "Inspectoría"),
]


# ===== Nombre del docente en el horario =====
# Lista con los nombres e iniciales guardados en el horario. Se usa al crear y
# al editar un usuario. Devuelve un solo texto: "CASTILLO, CRISSELL / CC".
class NombresHorarioField(forms.MultipleChoiceField):
    def __init__(self, **kwargs):
        kwargs.setdefault("required", False)
        kwargs.setdefault("label", "Nombre en el horario (docentes)")
        kwargs.setdefault("widget", forms.SelectMultiple(attrs={
            "data-desplegable": "",
            "data-vacio": "Selecciona un nombre del horario",
            "data-agregar": "Agregar otro nombre o iniciales",
        }))
        super().__init__(**kwargs)

    def cargar(self, perfil_docente):
        """Ofrece los nombres que no ha elegido otro docente."""
        self.choices = [
            (nombre, nombre) for nombre in nombres_disponibles(perfil_docente)
        ]

    def clean(self, value):
        nombres = " / ".join(super().clean(value))
        if len(nombres) > 200:
            raise ValidationError("Elegiste demasiados nombres.")
        return nombres
# ===== Nombre del docente en el horario =====


class CrearUsuarioForm(UserCreationForm):
    field_order = ("username", "nombre_completo", "email", "rol", "curso", "nombres_horario")
    nombre_completo = forms.CharField(
        max_length=25,
        label="Nombre completo",
    )
    email = forms.EmailField(label="Correo")
    rol = forms.ChoiceField(
        choices=ROLES,
        label="Rol",
    )
    curso = CursoField(required=False)
    nombres_horario = NombresHorarioField(
        help_text="Elige cómo aparece en el horario para asociarle sus clases.",
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "nombre_completo", "email", "rol", "curso")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nombres_horario"].cargar(perfil())
        self.fields["username"].label = "RUT (será el usuario de acceso)"
        self.fields["username"].help_text = (
            "Ingresa el RUT sin puntos y con guion. Ejemplo: 12345678-5."
        )
        self.fields["username"].widget.attrs.update({
            "maxlength": "10",
            "placeholder": "12345678-5",
            "pattern": PATRON_RUT_HTML,
            "title": MENSAJE_FORMATO_RUT,
            "autocomplete": "off",
        })

    def clean_username(self):
        # Valida el formato y el dígito verificador antes de revisar si ya existe.
        self.cleaned_data["username"] = validar_rut(
            self.cleaned_data.get("username")
        )
        if perfil.objects.filter(rut=self.cleaned_data["username"]).exists():
            raise ValidationError("Ya existe un usuario con ese RUT.")
        return super().clean_username()

    def clean_nombre_completo(self):
        return validar_nombre(self.cleaned_data["nombre_completo"])

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("Ya existe una cuenta con ese correo.")
        return email

    def clean(self):
        datos = super().clean()

        if (
            datos.get("rol") == "Estudiante"
            and not datos.get("curso")
        ):
            self.add_error("curso", "Indica el curso del estudiante.")

        return datos

    @transaction.atomic
    def save(self, commit=True):
        usuario = super().save(commit=False)
        rol_nombre = self.cleaned_data["rol"]
        usuario.is_staff = rol_nombre == "Administrador"

        if commit:
            usuario.save()

            rol, _ = Rol.objects.get_or_create(nombre=rol_nombre)

            usuario.perfil = perfil.objects.create(
                usuario=usuario,
                nombre_completo=self.cleaned_data["nombre_completo"],
                rut=usuario.username,
                curso=(
                    self.cleaned_data.get("curso")
                    if rol_nombre == "Estudiante"
                    else None
                ),
                nombres_horario=(
                    self.cleaned_data["nombres_horario"]
                    if rol_nombre == "Docente"
                    else ""
                ),
                rol=rol,
            )

            # M5: se le asocian las clases de los nombres elegidos y las que
            # tengan su mismo nombre completo
            if rol_nombre == "Docente":
                asociar_clases(usuario)

        return usuario

class SolicitudRecuperacionForm(forms.ModelForm):
    class Meta:
        model = SolicitudRecuperacion
        fields = (
            "rut",
            "nombre_completo",
            "curso",
            
        )
        labels = {
            "rut": "RUT",
            "nombre_completo": "Nombre completo",
            "curso": "Curso (si corresponde)",
            
        }
        widgets = {
            "rut": forms.TextInput(attrs={
                "placeholder": "12345678-5",
                "maxlength": "10",
                "pattern": PATRON_RUT_HTML,
                "title": MENSAJE_FORMATO_RUT,
                "autocomplete": "off",
            }),
            "nombre_completo": forms.TextInput(attrs={
                "placeholder": "Nombre y apellidos",
            }),
            "curso": forms.TextInput(attrs={
                "placeholder": "Por ejemplo: 4°A",
            }),
            
        }

    def clean_rut(self):
        return validar_rut(self.cleaned_data["rut"])

    def clean_nombre_completo(self):
        return self.cleaned_data["nombre_completo"].strip()

    def clean_curso(self):
        return self.cleaned_data["curso"].strip()

# ===== Editar usuario =====
# El curso se elige de la lista de cursos (modelo Curso, M5). Si el curso
# guardado está inactivo, igual aparece para no perderlo.
# Para los docentes, "Nombre en el horario" ofrece los nombres e iniciales que
# están guardados en el horario; con eso se le asocian todas sus clases.
# "editor" es quien está usando el formulario: nadie puede cambiar su propio
# rol, así el administrador no pierde el acceso por error.
class EditarPerfilUsuarioForm(forms.ModelForm):
    email = forms.EmailField(required=False, label="Correo")
    field_order = ("nombre_completo", "email", "rol", "curso", "nombres_horario")
    curso = CursoField(required=False)
    nombres_horario = NombresHorarioField()

    class Meta:
        model = perfil
        fields = ("nombre_completo", "rol", "curso", "nombres_horario")
        labels = {
            "nombre_completo": "Nombre completo",
            "rol": "Rol",
        }

    def __init__(self, *args, editor=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Con disabled=True Django ignora el valor que llegue del navegador,
        # aunque alguien modifique la página para enviarlo.
        if editor and editor.pk == self.instance.usuario_id:
            self.fields["rol"].disabled = True
            self.fields["rol"].help_text = "No puedes cambiar tu propio rol."
        self.initial["email"] = self.instance.usuario.email
        if self.instance.curso:
            self.initial["curso"] = self.instance.curso
            self.fields["curso"].incluir(self.instance.curso)

        self.fields["nombres_horario"].cargar(self.instance)
        self.initial["nombres_horario"] = [
            nombre for nombre in self.instance.nombres_horario.split(" / ") if nombre
        ]
        # Se guarda antes de validar, porque al validar cambia self.instance
        self.claves_antes = claves_del_docente(self.instance.usuario)

    def clean_nombre_completo(self):
        return validar_nombre(self.cleaned_data["nombre_completo"])

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip().lower()
        repetido = (
            User.objects.filter(email__iexact=email)
            .exclude(pk=self.instance.usuario_id)
            .exists()
        )
        if email and repetido:
            raise ValidationError("Ya existe otra cuenta con ese correo.")
        return email

    def clean(self):
        datos = super().clean()
        rol = datos.get("rol")
        if rol and rol.nombre == "Estudiante" and not datos.get("curso"):
            self.add_error("curso", "Indica el curso del estudiante.")
        elif rol and rol.nombre != "Estudiante":
            datos["curso"] = None  # es un modelo Curso (M5), no un texto
        if rol and rol.nombre != "Docente":
            datos["nombres_horario"] = ""
        return datos

    @transaction.atomic
    def save(self, commit=True):
        perfil_guardado = super().save(commit)
        # M5: las clases del docente siguen a los nombres elegidos
        if commit:
            asociar_clases(perfil_guardado.usuario, antes=self.claves_antes)
        return perfil_guardado
# ===== Editar usuario =====