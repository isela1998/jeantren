from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import datetime


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('crud', '0331_phase1_positions_employees_vehicles_warranty'),
    ]

    operations = [
        migrations.AddField(
            model_name='method_pay',
            name='es_cashea',
            field=models.BooleanField(default=False, verbose_name='Es Cashea'),
        ),
        migrations.AddConstraint(
            model_name='method_pay',
            constraint=models.UniqueConstraint(
                condition=models.Q(('es_cashea', True)),
                fields=('es_cashea',), name='unique_metodo_cashea',
            ),
        ),
        migrations.CreateModel(
            name='ConciliacionCashea',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('fecha_conciliacion', models.DateField(default=datetime.date.today, verbose_name='Fecha de conciliación')),
                ('fecha_deposito', models.DateField(verbose_name='Fecha de depósito')),
                ('monto_total_seleccionado', models.DecimalField(default=0.0, max_digits=30, decimal_places=2, verbose_name='Total seleccionado $')),
                ('moneda', models.CharField(max_length=3, choices=[('Bs', 'Bs'), ('$', '$')], default='$', verbose_name='Moneda recibida')),
                ('tasa_cambio', models.DecimalField(default=0.0, max_digits=30, decimal_places=2, verbose_name='Tasa $ usada')),
                ('monto_recibido', models.DecimalField(default=0.0, max_digits=30, decimal_places=2, verbose_name='Monto recibido (moneda)')),
                ('monto_recibido_usd', models.DecimalField(default=0.0, max_digits=30, decimal_places=2, verbose_name='Monto recibido $')),
                ('monto_recibido_bs', models.DecimalField(default=0.0, max_digits=30, decimal_places=2, verbose_name='Monto recibido Bs')),
                ('comision', models.DecimalField(default=0.0, max_digits=30, decimal_places=2, verbose_name='Comisión $')),
                ('porcentaje_comision', models.DecimalField(default=0.0, max_digits=10, decimal_places=2, verbose_name='% Comisión')),
                ('referencia', models.CharField(max_length=255, blank=True, verbose_name='Referencia del depósito')),
                ('observaciones', models.CharField(max_length=500, blank=True, verbose_name='Observaciones')),
                ('estatus', models.CharField(max_length=10, choices=[('procesada', 'Procesada'), ('anulada', 'Anulada')], default='procesada')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('metodo_pago', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='crud.method_pay', verbose_name='Método de pago (liquidación)')),
                ('usuario', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL, verbose_name='Conciliado por')),
            ],
            options={
                'verbose_name': 'Conciliación Cashea',
                'verbose_name_plural': 'Conciliaciones Cashea',
                'ordering': ['-id'],
                'permissions': [('anular_conciliacion_cashea', 'Puede anular conciliaciones Cashea')],
            },
        ),
        migrations.CreateModel(
            name='CuentaPorCobrarCashea',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('id_transaccion_cashea', models.CharField(max_length=100, unique=True, verbose_name='ID de transacción Cashea')),
                ('monto_financiado', models.DecimalField(default=0.0, max_digits=30, decimal_places=2, verbose_name='Monto financiado $')),
                ('fecha_venta', models.DateField(verbose_name='Fecha de venta')),
                ('estatus', models.CharField(max_length=12, choices=[('pendiente', 'Pendiente'), ('conciliado', 'Conciliado'), ('anulado', 'Anulado')], default='pendiente')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('venta', models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, to='crud.sale', verbose_name='Venta')),
                ('conciliacion', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='cuentas', to='crud.conciliacioncashea', verbose_name='Conciliación')),
            ],
            options={
                'verbose_name': 'Cuenta por Cobrar Cashea',
                'verbose_name_plural': 'Cuentas por Cobrar Cashea',
                'ordering': ['-id'],
            },
        ),
    ]
