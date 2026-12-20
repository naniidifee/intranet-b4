from django import forms

from .models import Noticia


# ===== Formulario de noticias =====
# Lo usa el administrador para crear y editar noticias.
# El slug, el autor y el estado (publicada/borrador) los completa la vista.
# (Antes estaba en portales/forms.py; se movió aquí porque Noticia es de intranet.)
class NoticiaForm(forms.ModelForm):
    class Meta:
        model = Noticia
        fields = [
            "titulo",
            "categoria",
            "descripcion",
            "contenido",
            "imagen",
            "fecha",
            "destacado",
        ]

        widgets = {
            "titulo": forms.TextInput(attrs={
                "placeholder": "Ej: Estudiantes de AVB ganan concurso regional",
            }),
            "descripcion": forms.Textarea(attrs={
                "rows": 4,
                "placeholder": "Resumen breve de la noticia...",
            }),
            "contenido": forms.Textarea(attrs={
                "rows": 6,
                "placeholder": "Desarrollo completo de la noticia...",
            }),
            "imagen": forms.ClearableFileInput(attrs={
                "accept": ".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp",
            }),
            "fecha": forms.DateInput(attrs={
                "type": "date",
            }),
        }
# ===== Formulario de noticias =====
