# M4: último paso. Quita los campos de texto antiguos (ya copiados a Sala)
# y deja ReservaEspacio.espacio como ForeignKey a Sala.

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('portales', '0012_datos_salas'),
    ]

    operations = [
        # Valor por defecto vacío: solo para poder revertir esta migración
        # (al volver atrás, Django necesita con qué llenar la columna de texto).
        migrations.AlterField(
            model_name='reservaespacio',
            name='espacio',
            field=models.CharField(default='', max_length=30),
        ),
        migrations.RemoveField(
            model_name='reservaespacio',
            name='espacio',
        ),
        migrations.RemoveField(
            model_name='clasehorario',
            name='sala',
        ),
        migrations.RenameField(
            model_name='reservaespacio',
            old_name='espacio_sala',
            new_name='espacio',
        ),
        migrations.AlterField(
            model_name='reservaespacio',
            name='espacio',
            field=models.ForeignKey(limit_choices_to={'reservable': True}, on_delete=django.db.models.deletion.PROTECT, related_name='reservas', to='portales.sala'),
        ),
        migrations.AddConstraint(
            model_name='reservaespacio',
            constraint=models.UniqueConstraint(condition=models.Q(('estado', 'aprobada')), fields=('espacio', 'fecha', 'bloque'), name='reserva_aprobada_unica'),
        ),
        migrations.AddConstraint(
            model_name='reservaespacio',
            constraint=models.UniqueConstraint(condition=models.Q(('estado__in', ['pendiente', 'aprobada'])), fields=('docente', 'espacio', 'fecha', 'bloque'), name='reserva_activa_unica_por_docente'),
        ),
    ]
