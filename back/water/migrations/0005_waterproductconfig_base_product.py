from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('water', '0004_alter_ticketlog_type_adexchangerule_adexchangerecord_and_more'),
        ('products', '0003_product_has_specs_goodsspectype_goodsspecvalue_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='waterproductconfig',
            name='base_product',
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                related_name='water_base_configs', to='products.product',
                verbose_name='归属基础水种',
                help_text='促销套餐必须归属一个水票类基础商品；水票/押金/配送/佣金按基础水种归集',
            ),
        ),
        migrations.AlterField(
            model_name='waterproductconfig',
            name='product',
            field=models.OneToOneField(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='water_config', to='products.product', verbose_name='销售商品',
            ),
        ),
    ]