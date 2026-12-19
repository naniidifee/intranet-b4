# M5: perfil.curso pasa de texto al modelo Curso de portales.
# Este paso crea el campo nuevo y copia los datos; 0008 quita el texto.

import django.db.models.deletion
from django.db import migrations, models


def _clave(texto):
    return "".join((texto or "").split()).upper()


# ===== Texto a Curso =====
# "1c510" y "1C 510" quedan en el mismo curso. Un curso que no existía se
# conserva como inactivo, para no perder el dato del estudiante.
def copiar_cursos(apps, schema_editor):
    Curso = apps.get_model("portales", "Curso")
    Perfil = apps.get_model("usuarios", "perfil")

    cursos = {_clave(curso.codigo): curso for curso in Curso.objects.all()}
    for texto in set(Perfil.objects.values_list("curso", flat=True)):
        clave = _clave(texto)
        if not clave:
            continue  # sin curso (docentes, administradores...)
        if clave not in cursos:
            cursos[clave] = Curso.objects.create(codigo=texto.strip(), activo=False)
        Perfil.objects.filter(curso=texto).update(curso_nuevo=cursos[clave])


def volver_a_texto(apps, schema_editor):
    Curso = apps.get_model("portales", "Curso")
    Perfil = apps.get_model("usuarios", "perfil")
    for curso in Curso.objects.all():
        Perfil.objects.filter(curso_nuevo=curso).update(curso=curso.codigo)
# ===== Texto a Curso =====


class Migration(migrations.Migration):

    dependencies = [
        ('usuarios', '0006_alter_perfil_rut'),
        ('portales', '0015_datos_cursos'),
    ]

    operations = [
        migrations.AddField(
            model_name='perfil',
            name='curso_nuevo',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name='+', to='portales.curso'),
        ),
        migrations.RunPython(copiar_cursos, volver_a_texto),
    ]
