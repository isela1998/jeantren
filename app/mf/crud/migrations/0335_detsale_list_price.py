from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('crud', '0334_sale_budget'),
    ]

    operations = [
        migrations.AddField(
            model_name='detsale',
            name='list_price',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=30, null=True, verbose_name='Precio de lista $ (al momento de la venta)'),
        ),
    ]
