# M5: quita el curso escrito como texto y deja la relación con Curso.

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('usuarios', '0007_perfil_curso'),
    ]

    operations = [
        # Valor por defecto vacío: solo para poder revertir esta migración.
        migrations.AlterField(
            model_name='perfil',
            name='curso',
            field=models.CharField(default='', max_length=25),
        ),
        migrations.RemoveField(model_name='perfil', name='curso'),
        migrations.RenameField(model_name='perfil', old_name='curso_nuevo', new_name='curso'),
        migrations.AlterField(
            model_name='perfil',
            name='curso',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='perfiles', to='portales.curso'),
        ),
    ]
