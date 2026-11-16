"""M2-1 库存维度底座：库位/批次/属性集 + WarehouseGoods 维度扩展 + 存量回填。"""
import django.db.models.deletion
from django.db import migrations, models


def backfill_dimensions(apps, schema_editor):
    Warehouse = apps.get_model('warehouse', 'Warehouse')
    Locator = apps.get_model('warehouse', 'Locator')
    WarehouseGoods = apps.get_model('warehouse', 'WarehouseGoods')
    StockMovement = apps.get_model('warehouse', 'StockMovement')

    defaults = {}
    for warehouse in Warehouse.objects.all().iterator():
        locator = Locator.objects.filter(warehouse=warehouse).order_by('-is_default', 'id').first()
        if locator is None:
            locator = Locator.objects.create(
                warehouse=warehouse, code='DEFAULT', name='默认库位', is_default=True,
            )
        defaults[warehouse.pk] = locator.pk

    for goods in WarehouseGoods.objects.filter(locator__isnull=True).iterator():
        goods.locator_id = defaults.get(goods.warehouse_id)
        if goods.locator_id:
            goods.save(update_fields=['locator'])

    for movement in StockMovement.objects.filter(locator__isnull=True).iterator():
        movement.locator_id = defaults.get(movement.warehouse_id)
        if movement.locator_id:
            movement.save(update_fields=['locator'])


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('warehouse', '0006_backfill_stock_scope'),
        ('products', '0012_product_uom'),
    ]

    operations = [
        migrations.CreateModel(
            name='AttributeSet',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.CharField(max_length=50, unique=True, verbose_name='编码')),
                ('name', models.CharField(max_length=100, verbose_name='名称')),
                ('attributes', models.JSONField(blank=True, default=list, help_text='["批号","生产日期","有效期"] 形式，仅作录入约束与展示', verbose_name='属性定义')),
                ('is_active', models.BooleanField(default=True, verbose_name='是否启用')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'verbose_name': '属性集',
                'verbose_name_plural': '属性集',
                'ordering': ['id'],
            },
        ),
        migrations.CreateModel(
            name='Locator',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.CharField(max_length=50, verbose_name='库位编码')),
                ('name', models.CharField(blank=True, max_length=100, verbose_name='库位名称')),
                ('area', models.CharField(blank=True, max_length=50, verbose_name='库区')),
                ('aisle', models.CharField(blank=True, max_length=50, verbose_name='货架')),
                ('rack', models.CharField(blank=True, max_length=50, verbose_name='层')),
                ('bin', models.CharField(blank=True, max_length=50, verbose_name='位')),
                ('capacity', models.PositiveIntegerField(default=0, help_text='0 表示不限', verbose_name='容量')),
                ('is_default', models.BooleanField(default=False, verbose_name='是否默认库位')),
                ('is_active', models.BooleanField(default=True, verbose_name='是否启用')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('warehouse', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='locators', to='warehouse.warehouse', verbose_name='仓库')),
            ],
            options={
                'verbose_name': '库位',
                'verbose_name_plural': '库位',
                'ordering': ['-is_default', 'id'],
            },
        ),
        migrations.CreateModel(
            name='Lot',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.CharField(max_length=64, verbose_name='批次号')),
                ('produced_at', models.DateField(blank=True, null=True, verbose_name='生产日期')),
                ('expiry_date', models.DateField(blank=True, null=True, verbose_name='有效期至')),
                ('status', models.CharField(choices=[('active', '正常'), ('blocked', '冻结')], default='active', max_length=20, verbose_name='状态')),
                ('note', models.CharField(blank=True, max_length=255, verbose_name='备注')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('sku', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='lots', to='products.sku', verbose_name='SKU')),
            ],
            options={
                'verbose_name': '批次',
                'verbose_name_plural': '批次',
                'ordering': ['-created_at', '-id'],
            },
        ),
        migrations.CreateModel(
            name='LotControl',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('prefix', models.CharField(default='LOT', max_length=20, verbose_name='前缀')),
                ('next_seq', models.PositiveIntegerField(default=1, verbose_name='下一个序号')),
                ('is_active', models.BooleanField(default=True, verbose_name='是否启用')),
                ('product', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='lot_control', to='products.product', verbose_name='商品')),
            ],
            options={
                'verbose_name': '批次规则',
                'verbose_name_plural': '批次规则',
            },
        ),
        migrations.CreateModel(
            name='SerialControl',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('prefix', models.CharField(default='SN', max_length=20, verbose_name='前缀')),
                ('next_seq', models.PositiveIntegerField(default=1, verbose_name='下一个序号')),
                ('is_active', models.BooleanField(default=True, verbose_name='是否启用')),
                ('product', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='serial_control', to='products.product', verbose_name='商品')),
            ],
            options={
                'verbose_name': '序列号规则',
                'verbose_name_plural': '序列号规则',
            },
        ),
        migrations.CreateModel(
            name='AttributeSetInstance',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.CharField(blank=True, max_length=64, verbose_name='实例编码')),
                ('attributes', models.JSONField(blank=True, default=dict, verbose_name='属性值')),
                ('description', models.CharField(blank=True, max_length=255, verbose_name='描述')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('attribute_set', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='instances', to='warehouse.attributeset', verbose_name='属性集')),
                ('sku', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='attribute_instances', to='products.sku', verbose_name='SKU')),
            ],
            options={
                'verbose_name': '属性集实例',
                'verbose_name_plural': '属性集实例',
                'ordering': ['-created_at', '-id'],
            },
        ),
        migrations.AddField(
            model_name='warehousegoods',
            name='locator',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name='goods', to='warehouse.locator', verbose_name='库位'),
        ),
        migrations.AddField(
            model_name='warehousegoods',
            name='lot',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='goods', to='warehouse.lot', verbose_name='批次'),
        ),
        migrations.AddField(
            model_name='warehousegoods',
            name='attribute_instance',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='goods', to='warehouse.attributesetinstance', verbose_name='属性集实例'),
        ),
        migrations.AddField(
            model_name='stockmovement',
            name='locator',
            field=models.ForeignKey(blank=True, help_text='历史流水为空（M2 前未记录库位维度）', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='stock_movements', to='warehouse.locator', verbose_name='库位'),
        ),
        migrations.AddField(
            model_name='stockmovement',
            name='lot',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='stock_movements', to='warehouse.lot', verbose_name='批次'),
        ),
        migrations.AddField(
            model_name='stockmovement',
            name='attribute_instance',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='stock_movements', to='warehouse.attributesetinstance', verbose_name='属性集实例'),
        ),
        migrations.AddField(
            model_name='stockmovement',
            name='serial_no',
            field=models.CharField(blank=True, max_length=64, verbose_name='序列号'),
        ),
        migrations.AlterField(
            model_name='warehousegoods',
            name='quantity',
            field=models.IntegerField(default=0, verbose_name='库存数量'),
        ),
        migrations.AlterField(
            model_name='warehousegoods',
            name='locked_quantity',
            field=models.IntegerField(default=0, verbose_name='锁定数量'),
        ),
        migrations.AlterUniqueTogether(
            name='warehousegoods',
            unique_together=set(),
        ),
        migrations.RunPython(backfill_dimensions, noop),
        migrations.AlterField(
            model_name='warehousegoods',
            name='locator',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='goods', to='warehouse.locator', verbose_name='库位'),
        ),
        migrations.AlterUniqueTogether(
            name='warehousegoods',
            unique_together={('warehouse', 'locator', 'sku', 'lot', 'attribute_instance')},
        ),
        migrations.AlterUniqueTogether(
            name='locator',
            unique_together={('warehouse', 'code')},
        ),
        migrations.AlterUniqueTogether(
            name='lot',
            unique_together={('sku', 'code')},
        ),
        migrations.AlterUniqueTogether(
            name='attributesetinstance',
            unique_together={('sku', 'code')},
        ),
        migrations.AddIndex(
            model_name='warehousegoods',
            index=models.Index(fields=['sku', 'locator'], name='warehouse_w_sku_id_e0f70b_idx'),
        ),
    ]
