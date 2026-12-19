# M5: crea el modelo Curso y los campos nuevos (todavía vacíos).
# Los textos antiguos se copian en 0015 y se quitan en 0016.

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('portales', '0013_quitar_textos_sala'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        # La restricción se vuelve a crear en 0016, ya con el curso nuevo.
        migrations.RemoveConstraint(
            model_name='clasehorario',
            name='horario_unico_por_grupo_y_segmento_portales',
        ),
        # El texto deja de ser único desde aquí: si no, al revertir fallaría
        # mientras los textos todavía están vacíos.
        migrations.AlterField(
            model_name='horarioarchivo',
            name='curso',
            field=models.CharField(default='', max_length=25),
        ),
        migrations.CreateModel(
            name='Curso',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('codigo', models.CharField(max_length=25, unique=True, verbose_name='código')),
                ('activo', models.BooleanField(default=True)),
            ],
            options={
                'verbose_name': 'curso',
                'verbose_name_plural': 'cursos',
                'ordering': ['codigo'],
            },
        ),
        migrations.AddField(
            model_name='clasehorario',
            name='docentes',
            field=models.ManyToManyField(blank=True, related_name='clases_docente', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='clasehorario',
            name='curso_nuevo',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name='+', to='portales.curso'),
        ),
        migrations.AddField(
            model_name='horarioarchivo',
            name='curso_nuevo',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name='+', to='portales.curso'),
        ),
    ]
