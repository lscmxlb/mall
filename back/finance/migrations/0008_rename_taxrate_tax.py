from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0007_payable_conversion_rate_payable_currency_allocation_and_more'),
    ]

    operations = [
        migrations.RenameModel(old_name='TaxRate', new_name='Tax'),
    ]
