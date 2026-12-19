# M5: nombres o iniciales con que cada docente aparece en el horario.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('usuarios', '0008_quitar_texto_curso'),
    ]

    operations = [
        migrations.AddField(
            model_name='perfil',
            name='nombres_horario',
            field=models.CharField(blank=True, default='', max_length=200),
        ),
    ]
