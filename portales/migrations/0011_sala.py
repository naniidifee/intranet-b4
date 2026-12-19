# M4: modelo Sala. Primer paso: crear la tabla y los campos nuevos
# (los campos de texto antiguos se quitan en 0013, después de copiar los datos).

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('portales', '0010_solicitudrecuperacion'),
    ]

    operations = [
        # Las restricciones de reservas usan el campo espacio: se quitan aquí
        # y se vuelven a crear en 0013 con el espacio ya convertido a Sala.
        migrations.RemoveConstraint(
            model_name='reservaespacio',
            name='reserva_aprobada_unica',
        ),
        migrations.RemoveConstraint(
            model_name='reservaespacio',
            name='reserva_activa_unica_por_docente',
        ),
        migrations.CreateModel(
            name='Sala',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('nombre', models.CharField(max_length=50, unique=True)),
                ('tipo', models.CharField(choices=[('sala', 'Sala de clases'), ('laboratorio', 'Laboratorio'), ('taller', 'Taller'), ('gimnasio', 'Gimnasio'), ('biblioteca', 'Biblioteca'), ('exterior', 'Espacio exterior'), ('otro', 'Otro')], default='sala', max_length=20)),
                ('pabellon', models.CharField(blank=True, max_length=50, verbose_name='pabellón')),
                ('capacidad', models.PositiveSmallIntegerField(blank=True, null=True)),
                ('reservable', models.BooleanField(default=False)),
                ('activa', models.BooleanField(default=True)),
            ],
            options={
                'verbose_name': 'sala o espacio',
                'verbose_name_plural': 'salas y espacios',
                'ordering': ['nombre'],
            },
        ),
        migrations.AddField(
            model_name='clasehorario',
            name='salas',
            field=models.ManyToManyField(blank=True, related_name='clases', to='portales.sala'),
        ),
        migrations.AddField(
            model_name='reservaespacio',
            name='espacio_sala',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name='+', to='portales.sala'),
        ),
    ]
