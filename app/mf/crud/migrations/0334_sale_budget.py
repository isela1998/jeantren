from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('crud', '0333_sale_workshop'),
    ]

    operations = [
        migrations.AddField(
            model_name='sale',
            name='budget',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='sales', to='crud.budget', verbose_name='Presupuesto de origen'),
        ),
    ]
