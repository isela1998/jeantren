from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('crud', '0335_detsale_list_price'),
    ]

    operations = [
        migrations.AddField(
            model_name='category',
            name='is_workshop_service',
            field=models.BooleanField(default=False, verbose_name='Es servicio de taller'),
        ),
        migrations.AddField(
            model_name='detsale',
            name='is_service',
            field=models.BooleanField(default=False, verbose_name='Servicio de taller (al momento de la venta)'),
        ),
    ]
