from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('crud', '0332_cashea'),
    ]

    operations = [
        migrations.AddField(
            model_name='sale',
            name='includes_workshop',
            field=models.BooleanField(default=False, verbose_name='Incluye servicio de taller'),
        ),
        migrations.AddField(
            model_name='sale',
            name='vehicle',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='sales', to='crud.vehicle', verbose_name='Vehículo'),
        ),
        migrations.CreateModel(
            name='SaleMechanic',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('pay_percentage', models.DecimalField(decimal_places=2, default=0.0, max_digits=5, verbose_name='% de pago (al momento de la venta)')),
                ('employee', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='sale_mechanics', to='crud.employee', verbose_name='Mecánico')),
                ('sale', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='sale_mechanics', to='crud.sale')),
            ],
            options={
                'verbose_name': 'Mecánico de la venta',
                'verbose_name_plural': 'Mecánicos de la venta',
                'ordering': ['id'],
            },
        ),
        migrations.AddConstraint(
            model_name='salemechanic',
            constraint=models.UniqueConstraint(fields=('sale', 'employee'), name='unique_mecanico_por_venta'),
        ),
    ]
