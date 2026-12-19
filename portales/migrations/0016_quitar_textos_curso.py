# M5: último paso. Quita los cursos escritos como texto (ya copiados a Curso)
# y deja las relaciones con su nombre definitivo.

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('portales', '0015_datos_cursos'),
    ]

    operations = [
        # Valor por defecto vacío: solo para poder revertir esta migración.
        migrations.AlterField(
            model_name='clasehorario',
            name='curso',
            field=models.CharField(default='', max_length=25),
        ),
        migrations.RemoveField(model_name='clasehorario', name='curso'),
        migrations.RemoveField(model_name='horarioarchivo', name='curso'),
        migrations.RenameField(model_name='clasehorario', old_name='curso_nuevo', new_name='curso'),
        migrations.RenameField(model_name='horarioarchivo', old_name='curso_nuevo', new_name='curso'),
        migrations.AlterField(
            model_name='clasehorario',
            name='curso',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='clases', to='portales.curso'),
        ),
        migrations.AlterField(
            model_name='horarioarchivo',
            name='curso',
            field=models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name='horario_archivo', to='portales.curso'),
        ),
        migrations.AlterModelOptions(
            name='clasehorario',
            options={'ordering': ['curso__codigo', 'dia', 'bloque__jornada', 'bloque__orden', 'segmento', 'grupo'], 'verbose_name': 'clase de horario', 'verbose_name_plural': 'clases de horario'},
        ),
        migrations.AlterModelOptions(
            name='horarioarchivo',
            options={'ordering': ['curso__codigo'], 'verbose_name': 'horario en archivo', 'verbose_name_plural': 'horarios en archivo'},
        ),
        migrations.AddConstraint(
            model_name='clasehorario',
            constraint=models.UniqueConstraint(fields=('curso', 'dia', 'bloque', 'grupo', 'segmento'), name='horario_unico_por_grupo_y_segmento_portales'),
        ),
    ]
