from django.conf import settings
from django.db import models
from django.db.models import Q


class BrokerageMode(models.IntegerChoices):
    UNIFORM = 1, '统一每桶'
    NEW_REPEAT = 2, '新购/复购'
    PERCENT = 3, '按比例'


class BrokerageLogStatus(models.IntegerChoices):
    PENDING = 0, '待确定'
    VALID = 1, '有效'
    INVALID = -1, '无效'


class BrokerageLogType(models.IntegerChoices):
    WATER_ORDER = 1, '水票订单'
    STORED_CARD = 2, '储值卡'
    MANUAL = 3, '手工调整'
    REFUND = 4, '退款扣回'
    DEBT_REPAY = 5, '欠款偿还'


class SalesmanRecordType(models.IntegerChoices):
    GIFT = 1, '赠品单支出'
    RECOVERY = 2, '欠押金桶回收核减'


class ApplyStatus(models.IntegerChoices):
    PENDING = 0, '待审核'
    APPROVED = 1, '已通过'
    REJECTED = 2, '已驳回'


class GroupLeaderApplyType(models.IntegerChoices):
    OPEN = 1, '开设网点'
    CLOSE = 2, '关闭网点'


class BrokerageRule(models.Model):
    division_uid = models.PositiveIntegerField(default=0, verbose_name='事业部UID')
    target_type = models.SmallIntegerField(default=1, verbose_name='对象类型')
    target_id = models.PositiveIntegerField(default=0, verbose_name='对象ID')
    base_product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.CASCADE,
        related_name='brokerage_rules', verbose_name='基础商品',
    )
    brokerage_mode = models.SmallIntegerField(choices=BrokerageMode.choices, default=BrokerageMode.UNIFORM, verbose_name='佣金模式')
    brokerage_per_bucket = models.DecimalField(max_digits=10, decimal_places=4, default=0, verbose_name='每桶佣金')
    brokerage_new = models.DecimalField(max_digits=10, decimal_places=4, default=0, verbose_name='新购每桶')
    brokerage_repeat = models.DecimalField(max_digits=10, decimal_places=4, default=0, verbose_name='复购每桶')
    brokerage_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0, verbose_name='百分比%')
    status = models.SmallIntegerField(default=1, verbose_name='状态')
    remark = models.CharField(max_length=255, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('division_uid', 'target_type', 'target_id', '-id')
        indexes = [
            models.Index(fields=['division_uid', 'target_type', 'target_id']),
            models.Index(fields=['base_product']),
        ]
        verbose_name = '事业部佣金规则'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.division_uid}/{self.target_type}/{self.target_id}'


class SpreadRelation(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='spread_relation', verbose_name='用户',
    )
    spreader = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='spread_children', verbose_name='推广人',
    )
    source = models.CharField(max_length=32, blank=True, verbose_name='绑定来源')
    bound_at = models.DateTimeField(auto_now_add=True, verbose_name='绑定时间')

    class Meta:
        ordering = ('-id',)
        indexes = [models.Index(fields=['spreader'])]
        verbose_name = '用户推广关系'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.user_id}<-{self.spreader_id}'


class BrokerageLog(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='brokerage_logs', verbose_name='用户',
    )
    link_id = models.CharField(max_length=32, blank=True, default='', verbose_name='关联ID')
    log_type = models.SmallIntegerField(choices=BrokerageLogType.choices, default=BrokerageLogType.WATER_ORDER, verbose_name='明细类型')
    title = models.CharField(max_length=64, blank=True, verbose_name='账单标题')
    number = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='明细金额')
    balance = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='剩余')
    pm = models.SmallIntegerField(default=1, verbose_name='收支方向')
    mark = models.CharField(max_length=512, blank=True, verbose_name='备注')
    status = models.SmallIntegerField(choices=BrokerageLogStatus.choices, default=BrokerageLogStatus.VALID, verbose_name='状态')
    take = models.BooleanField(default=False, verbose_name='已收货')
    frozen_time = models.DateTimeField(null=True, blank=True, verbose_name='冻结到期时间')
    source_type = models.CharField(max_length=32, blank=True, default='', verbose_name='来源类型')
    source_id = models.BigIntegerField(default=0, verbose_name='来源ID')
    order_sn = models.CharField(max_length=64, blank=True, default='', verbose_name='订单号')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-id',)
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['user', 'created_at']),
            models.Index(fields=['source_type', 'source_id']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=('user', 'source_type', 'source_id', 'log_type'),
                condition=~Q(source_type=''),
                name='uniq_brokerage_source',
            ),
        ]
        verbose_name = '用户佣金账单'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.user_id} {self.number}'


class BrokerageFrozen(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='brokerage_frozen', verbose_name='用户',
    )
    log = models.OneToOneField(BrokerageLog, on_delete=models.CASCADE, related_name='frozen', verbose_name='佣金账单')
    price = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='冻结金额')
    frozen_time = models.DateTimeField(verbose_name='冻结到期时间')
    status = models.SmallIntegerField(default=0, verbose_name='状态')
    order_sn = models.CharField(max_length=64, blank=True, default='', verbose_name='订单号')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('frozen_time', 'id')
        indexes = [models.Index(fields=['user', 'status'])]
        verbose_name = '佣金冻结记录'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.user_id} {self.price}'


class BrokerageDebt(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='brokerage_debts', verbose_name='推广人',
    )
    order_sn = models.CharField(max_length=64, blank=True, default='', verbose_name='订单号')
    refund_ref = models.CharField(max_length=64, blank=True, default='', verbose_name='退款单号')
    debt_amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='欠款金额')
    repaid_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='已还金额')
    status = models.SmallIntegerField(default=0, verbose_name='状态')
    remark = models.CharField(max_length=255, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-id',)
        indexes = [models.Index(fields=['user', 'status'])]
        constraints = [
            models.UniqueConstraint(
                fields=('user', 'order_sn', 'refund_ref'),
                name='uniq_brokerage_debt_ref',
            ),
        ]
        verbose_name = '佣金欠款'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.user_id} {self.debt_amount}'


class SalesmanSetting(models.Model):
    key = models.CharField(max_length=64, unique=True, verbose_name='配置键')
    value = models.JSONField(default=dict, verbose_name='配置值')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('key',)
        verbose_name = '业务员端配置'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.key


class SalesmanCustomer(models.Model):
    salesman = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='salesman_customers', verbose_name='业务员',
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='salesman_relations', verbose_name='客户',
    )
    customer_name = models.CharField(max_length=50, blank=True, verbose_name='客户名称')
    customer_phone = models.CharField(max_length=20, verbose_name='客户手机号')
    follow_status = models.SmallIntegerField(default=0, verbose_name='跟进状态')
    bind_status = models.SmallIntegerField(default=0, verbose_name='绑定状态')
    is_history = models.BooleanField(default=False, verbose_name='历史客户')
    first_visit_time = models.DateTimeField(null=True, blank=True, verbose_name='首次拜访时间')
    last_visit_time = models.DateTimeField(null=True, blank=True, verbose_name='最近拜访时间')
    last_revisit_time = models.DateTimeField(null=True, blank=True, verbose_name='最近回访时间')
    next_revisit_time = models.DateField(null=True, blank=True, verbose_name='下次回访日期')
    visit_count = models.PositiveIntegerField(default=0, verbose_name='拜访次数')
    revisit_count = models.PositiveIntegerField(default=0, verbose_name='回访次数')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-updated_at', '-id')
        constraints = [
            models.UniqueConstraint(
                fields=('salesman', 'customer_phone', 'customer_name'),
                name='uniq_salesman_customer',
            ),
        ]
        indexes = [
            models.Index(fields=['salesman', 'follow_status']),
            models.Index(fields=['customer']),
        ]
        verbose_name = '业务员客户关系'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.salesman_id}-{self.customer_phone}'


class SalesmanAccount(models.Model):
    record_type = models.SmallIntegerField(choices=SalesmanRecordType.choices, default=SalesmanRecordType.GIFT, verbose_name='记账类型')
    salesman = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='salesman_accounts', verbose_name='业务员',
    )
    division_uid = models.PositiveIntegerField(default=0, verbose_name='事业部UID')
    source_type = models.CharField(max_length=32, blank=True, default='', verbose_name='来源类型')
    source_id = models.BigIntegerField(default=0, verbose_name='来源ID')
    order_sn = models.CharField(max_length=64, blank=True, default='', verbose_name='订单号')
    refund_ref = models.CharField(max_length=64, blank=True, default='', verbose_name='退桶工单号')
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='salesman_account_records', verbose_name='客户',
    )
    customer_name = models.CharField(max_length=50, blank=True, verbose_name='客户名称')
    bucket_num = models.IntegerField(default=0, verbose_name='送出桶数')
    debt_bucket = models.IntegerField(default=0, verbose_name='欠押金桶数')
    promo_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='促销费用')
    is_manual = models.BooleanField(default=False, verbose_name='已手工修改')
    remark = models.CharField(max_length=255, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-id',)
        constraints = [
            models.UniqueConstraint(
                fields=('record_type', 'source_type', 'source_id'),
                condition=~Q(source_type=''),
                name='uniq_salesman_account_source',
            ),
        ]
        indexes = [
            models.Index(fields=['salesman', 'created_at']),
            models.Index(fields=['order_sn']),
        ]
        verbose_name = '业务员记账流水'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.salesman_id} {self.record_type} {self.debt_bucket}'


class SpreadApply(models.Model):
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='spread_applies', verbose_name='申请人',
    )
    nickname = models.CharField(max_length=255, blank=True, verbose_name='用户昵称')
    real_name = models.CharField(max_length=255, blank=True, verbose_name='真实姓名')
    phone = models.CharField(max_length=32, blank=True, verbose_name='联系电话')
    content = models.CharField(max_length=1000, blank=True, verbose_name='自荐内容')
    status = models.SmallIntegerField(choices=ApplyStatus.choices, default=ApplyStatus.PENDING, verbose_name='状态')
    refusal_reason = models.CharField(max_length=1000, blank=True, verbose_name='拒绝理由')
    apply_leader = models.BooleanField(default=False, verbose_name='同时申请团长')
    leader_supervisor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='supervised_spread_applies', verbose_name='团长负责人',
    )
    leader_area = models.CharField(max_length=100, blank=True, verbose_name='团长意向区域')
    audit_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='audited_spread_applies', verbose_name='审核人',
    )
    audit_time = models.DateTimeField(null=True, blank=True, verbose_name='审核时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-id',)
        indexes = [models.Index(fields=['applicant', 'status'])]
        verbose_name = '分销员申请'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.applicant_id} {self.status}'


class LeaderApply(models.Model):
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='leader_applies', verbose_name='申请人',
    )
    name = models.CharField(max_length=50, blank=True, verbose_name='申请人姓名')
    phone = models.CharField(max_length=20, blank=True, verbose_name='申请人手机号')
    area = models.CharField(max_length=100, blank=True, verbose_name='意向区域')
    remark = models.CharField(max_length=255, blank=True, verbose_name='申请人备注')
    supervisor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='supervised_leader_applies', verbose_name='团长负责人',
    )
    status = models.SmallIntegerField(choices=ApplyStatus.choices, default=ApplyStatus.PENDING, verbose_name='状态')
    source = models.SmallIntegerField(default=0, verbose_name='来源')
    spread_apply = models.ForeignKey(
        SpreadApply, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='leader_applies', verbose_name='关联分销申请',
    )
    audit_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='audited_leader_applies', verbose_name='审批人',
    )
    audit_remark = models.CharField(max_length=255, blank=True, verbose_name='审批备注')
    audit_time = models.DateTimeField(null=True, blank=True, verbose_name='审批时间')
    store = models.ForeignKey(
        'store.Store', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='leader_applies', verbose_name='通过后网点',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-id',)
        indexes = [
            models.Index(fields=['applicant', 'status']),
            models.Index(fields=['phone']),
            models.Index(fields=['supervisor', 'status']),
        ]
        verbose_name = '团长招募申请'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.applicant_id} {self.status}'


class GroupLeaderApply(models.Model):
    apply_type = models.SmallIntegerField(choices=GroupLeaderApplyType.choices, default=GroupLeaderApplyType.OPEN, verbose_name='申请类型')
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='group_leader_applies', verbose_name='申请人',
    )
    store = models.ForeignKey(
        'store.Store', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='group_leader_applies', verbose_name='网点',
    )
    payload = models.JSONField(default=dict, blank=True, verbose_name='开店申请快照')
    status = models.SmallIntegerField(choices=ApplyStatus.choices, default=ApplyStatus.PENDING, verbose_name='状态')
    audit_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='audited_group_leader_applies', verbose_name='审批人',
    )
    audit_remark = models.CharField(max_length=255, blank=True, verbose_name='审批备注')
    audit_time = models.DateTimeField(null=True, blank=True, verbose_name='审批时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-id',)
        indexes = [
            models.Index(fields=['applicant', 'status']),
            models.Index(fields=['store']),
        ]
        verbose_name = '团长网点申请'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.applicant_id} {self.apply_type} {self.status}'

class WithdrawalStatus(models.IntegerChoices):
    PENDING = 0, '待审核'
    APPROVED = 1, '已通过'
    REJECTED = 2, '已拒绝'


class Withdrawal(models.Model):
    """佣金/余额提现申请：申请时冻结扣减，拒绝时退回。"""

    METHOD_CHOICES = (
        ('bank', '银行卡'),
        ('alipay', '支付宝'),
        ('weixin', '微信'),
        ('balance', '余额'),
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='withdrawals', verbose_name='用户',
    )
    amount = models.DecimalField('申请金额', max_digits=12, decimal_places=2)
    fee = models.DecimalField('手续费', max_digits=12, decimal_places=2, default=0)
    net_amount = models.DecimalField('到账金额', max_digits=12, decimal_places=2, default=0)
    method = models.CharField('提现方式', max_length=16, choices=METHOD_CHOICES, default='bank')
    real_name = models.CharField('真实姓名', max_length=50, blank=True, default='')
    bank_name = models.CharField('开户行', max_length=100, blank=True, default='')
    bank_account = models.CharField('银行卡号', max_length=64, blank=True, default='')
    alipay_account = models.CharField('支付宝账号', max_length=64, blank=True, default='')
    status = models.SmallIntegerField('状态', choices=WithdrawalStatus.choices, default=WithdrawalStatus.PENDING)
    remark = models.CharField('备注', max_length=255, blank=True, default='')
    audit_remark = models.CharField('审核备注', max_length=255, blank=True, default='')
    audit_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='withdrawal_audits', verbose_name='审核人',
    )
    audit_at = models.DateTimeField('审核时间', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-id',)
        indexes = [models.Index(fields=['user', 'status'])]
        verbose_name = '提现申请'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.user_id} {self.amount}'
