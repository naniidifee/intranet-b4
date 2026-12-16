from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("portales", "0008_clasehorario_docente_200"),
    ]

    operations = [
        migrations.DeleteModel(name="SolicitudRecuperacion"),
    ]
