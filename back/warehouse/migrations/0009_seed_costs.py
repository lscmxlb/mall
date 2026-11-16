"""M2-3 期初成本初始化：成本类型/要素种子 + 存量库存按 SKU 成本建 Cost 主档。"""
from django.db import migrations

COST_TYPES = [
    ('actual', '实际成本', False),
    ('standard', '标准成本', True),
]
COST_ELEMENTS = [
    ('MAT', '材料', 'material'),
    ('LAB', '人工', 'labor'),
    ('OH', '制造费用', 'overhead'),
]


def seed_and_backfill(apps, schema_editor):
    CostType = apps.get_model('warehouse', 'CostType')
    CostElement = apps.get_model('warehouse', 'CostElement')
    Cost = apps.get_model('warehouse', 'Cost')
    WarehouseGoods = apps.get_model('warehouse', 'WarehouseGoods')
    Sku = apps.get_model('products', 'Sku')

    for code, name, is_standard in COST_TYPES:
        CostType.objects.update_or_create(
            code=code, defaults={'name': name, 'is_standard': is_standard, 'is_active': True},
        )
    for code, name, element_type in COST_ELEMENTS:
        CostElement.objects.update_or_create(
            code=code, defaults={'name': name, 'element_type': element_type, 'is_active': True},
        )

    sku_costs = dict(Sku.objects.values_list('id', 'cost'))
    aggregates = {}
    for row in WarehouseGoods.objects.values(
        'warehouse_id', 'sku_id', 'lot_id', 'quantity',
    ):
        if not row['sku_id']:
            continue
        key = (row['warehouse_id'], row['sku_id'], row['lot_id'])
        aggregates[key] = aggregates.get(key, 0) + (row['quantity'] or 0)

    for (warehouse_id, sku_id, lot_id), quantity in aggregates.items():
        unit_cost = sku_costs.get(sku_id) or 0
        Cost.objects.update_or_create(
            warehouse_id=warehouse_id, sku_id=sku_id, lot_id=lot_id,
            defaults={
                'method': 'moving_average',
                'quantity': quantity,
                'total_value': (unit_cost * quantity),
                'unit_cost': unit_cost,
            },
        )


def unseed(apps, schema_editor):
    apps.get_model('warehouse', 'Cost').objects.all().delete()
    apps.get_model('warehouse', 'CostElement').objects.filter(
        code__in=[row[0] for row in COST_ELEMENTS]).delete()
    apps.get_model('warehouse', 'CostType').objects.filter(
        code__in=[row[0] for row in COST_TYPES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('warehouse', '0008_costelement_costtype_alter_stockmovement_biz_type_and_more'),
        ('products', '0013_m2_inventory_flags'),
    ]

    operations = [
        migrations.RunPython(seed_and_backfill, unseed),
    ]
