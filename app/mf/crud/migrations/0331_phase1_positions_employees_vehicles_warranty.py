from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('crud', '0330_add_indexes'),
    ]

    operations = [
        migrations.AddField(
            model_name='product',
            name='warranty_days',
            field=models.PositiveIntegerField(default=0, verbose_name='Garantía (días)'),
        ),
        migrations.CreateModel(
            name='Position',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=150, unique=True, verbose_name='Cargo')),
                ('works_in_workshop', models.BooleanField(default=False, verbose_name='Atiende servicios de taller')),
            ],
            options={
                'verbose_name': 'Cargo',
                'verbose_name_plural': 'Cargos',
                'ordering': ['id'],
            },
        ),
        migrations.CreateModel(
            name='Employee',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('names', models.CharField(max_length=150, verbose_name='Nombres y apellidos')),
                ('ci', models.CharField(max_length=50, unique=True, verbose_name='Cédula')),
                ('phone', models.CharField(blank=True, max_length=50, verbose_name='Teléfono')),
                ('pay_percentage', models.DecimalField(decimal_places=2, default=0.0, max_digits=5, verbose_name='% de pago')),
                ('is_active', models.BooleanField(default=True, verbose_name='Activo')),
                ('position', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='crud.position', verbose_name='Cargo')),
            ],
            options={
                'verbose_name': 'Empleado',
                'verbose_name_plural': 'Empleados',
                'ordering': ['id'],
            },
        ),
        migrations.CreateModel(
            name='Vehicle',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('plate', models.CharField(max_length=20, unique=True, verbose_name='Placa')),
                ('brand', models.CharField(max_length=100, verbose_name='Marca')),
                ('model', models.CharField(max_length=100, verbose_name='Modelo')),
                ('features', models.TextField(blank=True, verbose_name='Características')),
                ('clients', models.ManyToManyField(blank=True, related_name='vehicles', to='crud.Client')),
            ],
            options={
                'verbose_name': 'Vehículo',
                'verbose_name_plural': 'Vehículos',
                'ordering': ['id'],
            },
        ),
    ]
