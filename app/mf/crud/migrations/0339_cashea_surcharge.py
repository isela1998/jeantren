from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('crud', '0338_services_without_cost'),
    ]

    operations = [
        migrations.AddField(
            model_name='method_pay',
            name='cashea_surcharge_percent',
            field=models.DecimalField(decimal_places=2, default=6, max_digits=5, verbose_name='Recargo Cashea (%)'),
        ),
        migrations.AddField(
            model_name='sale',
            name='cashea_percent',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=5, null=True, verbose_name='Recargo Cashea aplicado a los precios (%)'),
        ),
        migrations.AddField(
            model_name='budget',
            name='cashea_percent',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=5, null=True, verbose_name='Recargo Cashea incluido en los precios (%)'),
        ),
    ]
