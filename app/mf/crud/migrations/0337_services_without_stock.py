from django.db import migrations


def zero_service_stock(apps, schema_editor):
    """Los servicios de taller no usan inventario: se deja en 0 la cantidad ficticia que tuvieran."""
    Product = apps.get_model('crud', 'Product')
    Product.objects.filter(category__is_workshop_service=True).update(quantity=0)


class Migration(migrations.Migration):

    dependencies = [
        ('crud', '0336_workshop_service'),
    ]

    operations = [
        migrations.RunPython(zero_service_stock, migrations.RunPython.noop),
    ]
