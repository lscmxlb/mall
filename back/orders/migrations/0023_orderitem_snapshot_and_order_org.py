from django.db import migrations, models
import django.db.models.deletion


def backfill_order_org(apps, schema_editor):
    Order = apps.get_model('orders', 'Order')
    Org = apps.get_model('roles', 'Org')
    org = Org.objects.filter(is_default=True, status=True).first()
    if org is None:
        org = Org.objects.filter(status=True).order_by('sort_order', 'id').first()
    if org is not None:
        Order.objects.filter(org__isnull=True).update(org=org)


def backfill_order_user_by_phone(apps, schema_editor):
    """旧库订单 UID 缺失时，用收货手机号回收账号（迁移导入以手机号为登录名）。"""
    Order = apps.get_model('orders', 'Order')
    MallOrder = apps.get_model('orders', 'MallOrder')
    User = apps.get_model('auth', 'User')
    rows = MallOrder.objects.exclude(receiver_phone='').values_list(
        'order_id', 'receiver_phone',
    )
    for order_id, phone in rows.iterator():
        if Order.objects.filter(pk=order_id, user__isnull=False).exists():
            continue
        phone = (phone or '').strip()
        if not phone:
            continue
        user = User.objects.filter(username=phone).first()
        if user is None:
            continue
        Order.objects.filter(pk=order_id, user__isnull=True).update(user=user)


class Migration(migrations.Migration):

    dependencies = [
        ('orders', '0022_order_delivery_fee_order_deposit_amount'),
        ('roles', '0001_initial'),
        ('products', '0001_initial'),
    ]

    operations = [
        migrations.AlterField(
            model_name='orderitem',
            name='product',
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name='order_items', to='products.product', verbose_name='产品',
                help_text='历史订单可能已无对应现行商品，以快照字段为准',
            ),
        ),
        migrations.AlterField(
            model_name='orderitem',
            name='sku',
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name='order_items', to='products.sku', verbose_name='SKU',
            ),
        ),
        migrations.AddField(
            model_name='orderitem',
            name='base_product',
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name='base_order_items', to='products.product', verbose_name='基础水种',
                help_text='水票/押金/配送/佣金按基础水种归集；历史订单可为空',
            ),
        ),
        migrations.AddField(
            model_name='orderitem',
            name='water_snapshot',
            field=models.JSONField(
                blank=True, default=dict, verbose_name='水业务快照',
                help_text='下单时的水业务类型、买赠、有效期、押金等配置快照',
            ),
        ),
        migrations.RunPython(backfill_order_org, migrations.RunPython.noop),
        migrations.RunPython(backfill_order_user_by_phone, migrations.RunPython.noop),
    ]