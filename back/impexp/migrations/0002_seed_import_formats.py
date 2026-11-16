"""M4-14 数据导入导出：菜单 + 预置格式。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    (5900, None, '数据导入导出', 1, '', None, 27, 'ImportOutlined'),
    (5910, 5900, '导入格式', 2, '/impexp/formats', 'impexp:format:view', 1,
     'SettingOutlined'),
    (5911, 5910, '维护格式', 3, '', 'impexp:format:manage', 1, ''),
    (5920, 5900, '导入记录', 2, '/impexp/runs', 'impexp:run:view', 2,
     'FieldTimeOutlined'),
    (5921, 5920, '执行导入', 3, '', 'impexp:run:execute', 1, ''),
    (5930, 5900, '数据导出', 2, '/impexp/export', 'impexp:export:view', 3,
     'ShareAltOutlined'),
]

MENU_IDS = [row[0] for row in MENUS]

FORMATS = [
    {
        'code': 'PARTNER_STD',
        'name': '往来单位标准模板',
        'target': 'partner',
        'mapping': {
            'code': '编码', 'name': '名称', 'type': '类型',
            'tax_no': '税号', 'contact_person': '联系人', 'phone': '电话',
            'address': '地址', 'credit_days': '账期',
            'bank_name': '开户行', 'bank_account': '银行账号',
        },
        'defaults': {'type': 'supplier'},
        'description': '表头：编码,名称,类型,税号,联系人,电话,地址,账期,开户行,银行账号',
    },
    {
        'code': 'PRODUCT_STD',
        'name': '商品标准模板',
        'target': 'product',
        'mapping': {
            'title': '名称', 'sku_code': 'SKU编码', 'price': '价格',
            'cost': '成本', 'material_type': '物料类型',
        },
        'defaults': {'material_type': 'finished'},
        'description': '表头：名称,SKU编码,价格,成本,物料类型；自动建 SPU + SKU',
    },
    {
        'code': 'OPENING_STOCK_STD',
        'name': '期初库存模板',
        'target': 'opening_stock',
        'mapping': {
            'sku_code': 'SKU编码', 'warehouse_code': '仓库编码',
            'quantity': '数量', 'unit_cost': '单位成本', 'note': '备注',
        },
        'defaults': {},
        'description': '表头：SKU编码,仓库编码,数量,单位成本,备注；按期初建账流水入库',
    },
]


def seed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    ImportFormat = apps.get_model('impexp', 'ImportFormat')
    for row in FORMATS:
        ImportFormat.objects.update_or_create(
            code=row['code'],
            defaults={
                'name': row['name'], 'target': row['target'],
                'mapping': row['mapping'], 'defaults': row['defaults'],
                'description': row['description'], 'is_active': True,
            },
        )
    Menu = apps.get_model('roles', 'Menu')
    Role = apps.get_model('roles', 'Role')
    RoleMenu = apps.get_model('roles', 'RoleMenu')
    for menu_id, parent_id, name, menu_type, route, key, sort_order, icon in MENUS:
        Menu.objects.update_or_create(
            id=menu_id,
            defaults={
                'parent_id': parent_id, 'menu_name': name, 'menu_type': menu_type,
                'route_path': route, 'icon': icon,
                'permission_key': key, 'sort_order': sort_order,
                'visible': True, 'status': True,
            },
        )
    tenant_admin = Role.objects.filter(id=1).first()
    if tenant_admin is not None:
        for menu_id in MENU_IDS:
            RoleMenu.objects.get_or_create(
                role=tenant_admin, menu_id=menu_id, defaults={'actions': []},
            )


def unseed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    ImportFormat = apps.get_model('impexp', 'ImportFormat')
    ImportFormat.objects.filter(code__in=[row['code'] for row in FORMATS]).delete()
    Menu = apps.get_model('roles', 'Menu')
    Menu.objects.filter(id__in=MENU_IDS).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('impexp', '0001_initial'),
        ('roles', '0046_request_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
