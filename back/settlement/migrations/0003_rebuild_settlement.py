"""P4-4 结算重建（D8）：遗留 CommissionRule/Settlement/Transaction 全量清理，
按「类目抽佣规则 + 结算台账 + 结算单（D20 编号）」重建。

背景：遗留三表为占位实现（CommissionRule.category 曾指向已删除的 MerchantCategory 又被摘除、
Transaction 为旧确认式流水），无有效存量数据，直接删除重建。
"""
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('settlement', '0002_remove_commissionrule_category'),
        ('merchants', '0002_merchant_rebuild'),
        ('orders', '0015_order_parent_order'),
        ('content', '0002_mediafile_external_url_mediafile_storage_key_and_more'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        # 1) 遗留占位模型全量清理
        migrations.DeleteModel(name='Transaction'),
        migrations.DeleteModel(name='Settlement'),
        migrations.DeleteModel(name='CommissionRule'),
        # 2) 类目抽佣规则（category 为空 = 默认规则）
        migrations.CreateModel(
            name='CommissionRule',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100, verbose_name='规则名称')),
                ('rate', models.DecimalField(decimal_places=4, max_digits=5, verbose_name='抽佣比例（0.05=5%）')),
                ('is_active', models.BooleanField(default=True, verbose_name='是否启用')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='创建时间')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='更新时间')),
                ('category', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='commission_rules', to='content.category', verbose_name='商品类目（空=默认规则）')),
            ],
            options={
                'verbose_name': '抽佣规则',
                'verbose_name_plural': '抽佣规则',
                'ordering': ['category_id', 'id'],
            },
        ),
        # 3) 结算单（D20 ST 编号 + 三态状态机）
        migrations.CreateModel(
            name='Settlement',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('number', models.CharField(max_length=50, unique=True, verbose_name='结算单号')),
                ('period_start', models.DateField(verbose_name='结算周期起始')),
                ('period_end', models.DateField(verbose_name='结算周期结束')),
                ('total_sales', models.DecimalField(decimal_places=2, default=0, max_digits=12, verbose_name='总销售额')),
                ('platform_commission', models.DecimalField(decimal_places=2, default=0, max_digits=12, verbose_name='平台抽佣（净额）')),
                ('refund_amount', models.DecimalField(decimal_places=2, default=0, max_digits=12, verbose_name='退款金额')),
                ('settlement_amount', models.DecimalField(decimal_places=2, default=0, max_digits=12, verbose_name='实际结算金额（= 销售额 - 抽佣 - 退款）')),
                ('status', models.CharField(choices=[('pending', '待确认'), ('confirmed', '已确认'), ('paid', '已打款')], default='pending', max_length=20, verbose_name='状态')),
                ('confirmed_at', models.DateTimeField(blank=True, null=True, verbose_name='确认时间')),
                ('paid_at', models.DateTimeField(blank=True, null=True, verbose_name='打款时间')),
                ('notes', models.TextField(blank=True, verbose_name='备注')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='创建时间')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='更新时间')),
                ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='created_settlements', to=settings.AUTH_USER_MODEL, verbose_name='创建人')),
                ('merchant', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='settlements', to='merchants.merchant', verbose_name='入驻商')),
            ],
            options={
                'verbose_name': '结算单',
                'verbose_name_plural': '结算单',
                'ordering': ['-period_end', '-id'],
                'unique_together': {('merchant', 'period_start', 'period_end')},
            },
        ),
        # 4) 结算台账（有符号金额与佣金，order+type 幂等唯一约束）
        migrations.CreateModel(
            name='SettlementEntry',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('order_number', models.CharField(max_length=50, verbose_name='订单号快照')),
                ('type', models.CharField(choices=[('sale', '销售'), ('refund', '退款冲销')], max_length=20, verbose_name='类型')),
                ('amount', models.DecimalField(decimal_places=2, max_digits=12, verbose_name='金额（有符号）')),
                ('commission', models.DecimalField(decimal_places=2, default=0, max_digits=12, verbose_name='平台佣金（有符号）')),
                ('rate_snapshot', models.DecimalField(decimal_places=4, default=0, max_digits=5, verbose_name='费率快照')),
                ('description', models.CharField(blank=True, max_length=200, verbose_name='描述')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='记账时间')),
                ('merchant', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='settlement_entries', to='merchants.merchant', verbose_name='入驻商')),
                ('order', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='settlement_entries', to='orders.order', verbose_name='订单')),
                ('settlement', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='entries', to='settlement.settlement', verbose_name='结算单')),
            ],
            options={
                'verbose_name': '结算台账',
                'verbose_name_plural': '结算台账',
                'ordering': ['-created_at', '-id'],
                'indexes': [
                    models.Index(fields=['merchant', '-created_at'], name='settlement__merchan_9c416d_idx'),
                    models.Index(fields=['type', '-created_at'], name='settlement__type_55b4ff_idx'),
                ],
                'constraints': [
                    models.UniqueConstraint(fields=('order', 'type'), name='uniq_settlement_entry_order_type'),
                ],
            },
        ),
    ]
