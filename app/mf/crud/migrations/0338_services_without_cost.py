from django.db import migrations


def clear_service_costs(apps, schema_editor):
    """Los servicios de taller no tienen costo ni precio al mayor: se dejan en 0."""
    Product = apps.get_model('crud', 'Product')
    Product.objects.filter(category__is_workshop_service=True).update(
        cost=0, price_dl_wholesale=0, is_wholesale_enabled=False)


class Migration(migrations.Migration):

    dependencies = [
        ('crud', '0337_services_without_stock'),
    ]

    operations = [
        migrations.RunPython(clear_service_costs, migrations.RunPython.noop),
    ]
