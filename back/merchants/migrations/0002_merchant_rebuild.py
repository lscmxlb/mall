"""P4-2 入驻商档案重建（D8）：完整档案 + 状态机，全量清理本地生活遗留。

- Merchant 就地重建：新增 code（D20 取号，MT 前缀）/contact_name；owner 改可空（P4-5 指派）；
  commission_rate 改可空（空=按类目，P4-4 消费）；删除 slug/rating/review_count/order_count/
  tags/category 及全部本地生活字段
- 全量清理：删除 MerchantStaff / MerchantApplication / MerchantCategory
  （P4-4/P4-5 需要时按新设计重建）
- 存量数据 code 回填：MT + created_at 日期 + 4 位序号
- Product.merchant 归属数据由 listings.0003 搬运至 MallListing.merchant 后字段删除
"""
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def backfill_codes(apps, schema_editor):
    Merchant = apps.get_model('merchants', 'Merchant')
    for merchant in Merchant.objects.order_by('pk'):
        created = merchant.created_at
        date_part = created.strftime('%Y%m%d') if created else '00000000'
        Merchant.objects.filter(pk=merchant.pk).update(code=f'MT{date_part}{merchant.pk:04d}')


class Migration(migrations.Migration):

    dependencies = [
        ('merchants', '0001_initial'),
        ('content', '0002_mediafile_external_url_mediafile_storage_key_and_more'),
        # 删除 MerchantCategory 前，必须先让 settlement.0002 摘掉 CommissionRule.category
        # 外键（settlement.0001 建键 → 0002 摘键 → 本迁移删模型，租户库从零迁移顺序成立）
        ('settlement', '0002_remove_commissionrule_category'),
    ]

    operations = [
        # 1) code 三步落唯一约束（存量回填）
        migrations.AddField(
            model_name='merchant',
            name='code',
            field=models.CharField(max_length=32, null=True, blank=True, verbose_name='入驻商编码'),
        ),
        migrations.RunPython(backfill_codes, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='merchant',
            name='code',
            field=models.CharField(max_length=32, unique=True, verbose_name='入驻商编码'),
        ),
        # 2) 新字段与就地精简
        migrations.AddField(
            model_name='merchant',
            name='contact_name',
            field=models.CharField(blank=True, max_length=50, verbose_name='联系人'),
        ),
        migrations.AlterField(
            model_name='merchant',
            name='owner',
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name='owned_merchants', to=settings.AUTH_USER_MODEL,
                verbose_name='主理人账号（P4-5 预留）',
            ),
        ),
        migrations.AlterField(
            model_name='merchant',
            name='commission_rate',
            field=models.DecimalField(
                blank=True, decimal_places=4, max_digits=5, null=True,
                verbose_name='佣金率覆盖（空=按类目，P4-4 消费）',
            ),
        ),
        migrations.AlterField(
            model_name='merchant',
            name='status',
            field=models.CharField(
                choices=[('pending', '待审核'), ('approved', '已通过'), ('suspended', '已停用'), ('rejected', '已驳回')],
                default='pending', max_length=20, verbose_name='状态',
            ),
        ),
        migrations.AlterField(
            model_name='merchant',
            name='name',
            field=models.CharField(max_length=200, verbose_name='入驻商名称'),
        ),
        migrations.AlterModelOptions(
            name='merchant',
            options={'ordering': ['-created_at'], 'verbose_name': '入驻商', 'verbose_name_plural': '入驻商'},
        ),
        migrations.RemoveField(model_name='merchant', name='banner'),
        migrations.RemoveField(model_name='merchant', name='slug'),
        migrations.RemoveField(model_name='merchant', name='rating'),
        migrations.RemoveField(model_name='merchant', name='review_count'),
        migrations.RemoveField(model_name='merchant', name='order_count'),
        migrations.RemoveField(model_name='merchant', name='tags'),
        migrations.RemoveField(model_name='merchant', name='category'),
        migrations.RemoveField(model_name='merchant', name='address'),
        migrations.RemoveField(model_name='merchant', name='latitude'),
        migrations.RemoveField(model_name='merchant', name='longitude'),
        migrations.RemoveField(model_name='merchant', name='city'),
        migrations.RemoveField(model_name='merchant', name='district'),
        migrations.RemoveField(model_name='merchant', name='service_radius'),
        migrations.RemoveField(model_name='merchant', name='business_hours'),
        migrations.RemoveField(model_name='merchant', name='is_delivery'),
        migrations.RemoveField(model_name='merchant', name='delivery_fee'),
        migrations.RemoveField(model_name='merchant', name='min_order_amount'),
        # 3) 全量清理遗留模型
        migrations.DeleteModel(name='MerchantStaff'),
        migrations.DeleteModel(name='MerchantApplication'),
        migrations.DeleteModel(name='MerchantCategory'),
    ]
