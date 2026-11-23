from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone


class AccountType:
    COMPANY = 1
    PERSON = 2
    DIVISION = 3
    CHOICES = [(COMPANY, '公司'), (PERSON, '个人'), (DIVISION, '事业部')]


class SplitOrderStatus:
    PENDING = 0
    SETTLED = 1
    REFUNDED = 2
    CHOICES = [(PENDING, '待结算'), (SETTLED, '已结算'), (REFUNDED, '已退款')]


class SplitRecordStatus:
    PENDING = 0
    SETTLED = 1
    FAILED = 2
    CHOICES = [(PENDING, '待结算'), (SETTLED, '已结算'), (FAILED, '结算失败')]


class AmountMode:
    FIXED = 1
    PERCENT = 2
    CHOICES = [(FIXED, '固定金额'), (PERCENT, '百分比')]


class PoolType:
    INCOME = 1
    CUSTODY = 2
    CHOICES = [(INCOME, '可分配收入'), (CUSTODY, '代管资金')]


class YsepayTradeStatus:
    PENDING = 0
    PAID = 1
    CLOSED = 2
    REFUNDED = 3
    CHOICES = [(PENDING, '待支付'), (PAID, '已支付'), (CLOSED, '已关闭'), (REFUNDED, '已退款')]


class YsepayDivStatus:
    PENDING = 0
    ACCEPTED = 1
    PRE_SPLIT = 2
    SUCCESS = 3
    SKIPPED = 4
    FAILED = 9
    CHOICES = [
        (PENDING, '待提交'), (ACCEPTED, '已受理'), (PRE_SPLIT, '预分账成功'),
        (SUCCESS, '分账成功'), (SKIPPED, '无需分账'), (FAILED, '失败'),
    ]


class SplitAccount(models.Model):
    account_type = models.PositiveSmallIntegerField(choices=AccountType.CHOICES, default=AccountType.COMPANY, verbose_name='分账方类型')
    ref_id = models.PositiveIntegerField(default=0, verbose_name='关联ID')
    account_name = models.CharField(max_length=100, verbose_name='账户名称')
    contact_name = models.CharField(max_length=50, blank=True, default='', verbose_name='联系人')
    phone = models.CharField(max_length=20, blank=True, default='', verbose_name='联系电话')
    bank_name = models.CharField(max_length=100, blank=True, default='', verbose_name='开户行')
    bank_account = models.CharField(max_length=50, blank=True, default='', verbose_name='银行账号')
    withdraw_fee_rate = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal('0.0100'), verbose_name='默认提现费率')
    status = models.BooleanField(default=True, verbose_name='是否启用')

    ysepay_onboard_status = models.PositiveSmallIntegerField(
        default=0, verbose_name='银盛进件状态',
        help_text='0未进件 1草稿 2已上送 3审核中 4审核拒绝 5入网成功 6签约中 7签约完成 8签约拒绝',
    )
    ysepay_remote_status = models.CharField(max_length=8, blank=True, default='', verbose_name='银盛侧状态原值')
    ysepay_third_flow_id = models.CharField(max_length=32, blank=True, default='', verbose_name='业务流水号')
    ysepay_sys_flow_id = models.CharField(max_length=32, blank=True, default='', verbose_name='入网申请流水号')
    ysepay_cust_id = models.CharField(max_length=32, blank=True, default='', verbose_name='银盛客户号')
    ysepay_sign_id = models.CharField(max_length=32, blank=True, default='', verbose_name='合同签约ID')
    ysepay_auth_id = models.CharField(max_length=32, blank=True, default='', verbose_name='银盛权限ID')
    ysepay_merc_id = models.CharField(max_length=32, blank=True, default='', db_index=True, verbose_name='银盛商户号')
    ysepay_last_error = models.CharField(max_length=500, blank=True, default='', verbose_name='最近错误')
    ysepay_onboard_time = models.DateTimeField(null=True, blank=True, verbose_name='入网成功时间')
    ysepay_sign_time = models.DateTimeField(null=True, blank=True, verbose_name='签约完成时间')
    onboard_profile = models.JSONField(default=dict, blank=True, verbose_name='进件资料快照')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '分账账户'
        verbose_name_plural = '分账账户'
        ordering = ['id']
        indexes = [
            models.Index(fields=['account_type', 'ref_id']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return self.account_name


class FundPool(models.Model):
    pool_name = models.CharField(max_length=50, verbose_name='资金池名称')
    pool_code = models.CharField(max_length=30, unique=True, verbose_name='资金池编码')
    pool_type = models.PositiveSmallIntegerField(choices=PoolType.CHOICES, default=PoolType.INCOME, verbose_name='资金池类型')
    sort = models.IntegerField(default=0, verbose_name='显示排序')
    status = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '资金池'
        verbose_name_plural = '资金池'
        ordering = ['sort', 'id']

    def __str__(self):
        return f'{self.pool_name}({self.pool_code})'


class SplitRule(models.Model):
    rule_name = models.CharField(max_length=100, verbose_name='规则名称')
    product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.CASCADE,
        related_name='split_rules', verbose_name='关联商品',
        help_text='空表示全局默认规则',
    )
    region = models.ForeignKey(
        'regions.Region', null=True, blank=True, on_delete=models.CASCADE,
        related_name='split_rules', verbose_name='适用地区',
    )
    status = models.BooleanField(default=True, verbose_name='是否启用')
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '分账规则'
        verbose_name_plural = '分账规则'
        ordering = ['id']
        indexes = [models.Index(fields=['product', 'region', 'status'])]

    def __str__(self):
        return self.rule_name


class SplitRuleItem(models.Model):
    rule = models.ForeignKey(
        SplitRule, on_delete=models.CASCADE,
        related_name='items', verbose_name='规则',
    )
    account = models.ForeignKey(
        SplitAccount, on_delete=models.PROTECT,
        related_name='rule_items', verbose_name='分账方',
    )
    fund_pool_code = models.CharField(max_length=30, verbose_name='资金池编码')
    amount_mode = models.PositiveSmallIntegerField(choices=AmountMode.CHOICES, default=AmountMode.FIXED, verbose_name='金额模式')
    amount_value = models.DecimalField(max_digits=10, decimal_places=4, default=0, verbose_name='金额/百分比')
    withdraw_fee_rate = models.DecimalField(
        max_digits=5, decimal_places=4, null=True, blank=True,
        verbose_name='覆盖提现费率', help_text='空表示使用账户默认费率',
    )
    is_custody = models.BooleanField(default=False, verbose_name='代管')
    is_subsidy = models.BooleanField(default=False, verbose_name='补贴项')
    sort = models.IntegerField(default=0, verbose_name='分配优先级')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '分账规则明细'
        verbose_name_plural = '分账规则明细'
        ordering = ['sort', 'id']
        indexes = [models.Index(fields=['rule', 'fund_pool_code'])]

    def __str__(self):
        return f'{self.rule.rule_name}/{self.account.account_name}/{self.fund_pool_code}'


class SplitOrder(models.Model):
    order = models.OneToOneField(
        'orders.Order', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='split_order', verbose_name='商城订单',
    )
    legacy_order_id = models.PositiveIntegerField(default=0, db_index=True, verbose_name='旧订单ID')
    region = models.ForeignKey(
        'regions.Region', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='split_orders', verbose_name='地区',
    )
    region_key = models.PositiveIntegerField(default=0, verbose_name='地区键')
    rule = models.ForeignKey(
        SplitRule, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='split_orders', verbose_name='使用规则',
    )
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='订单总金额')
    pool_amounts = models.JSONField(default=dict, blank=True, verbose_name='各资金池金额快照')
    split_detail = models.JSONField(default=dict, blank=True, verbose_name='分账明细快照')
    status = models.PositiveSmallIntegerField(choices=SplitOrderStatus.CHOICES, default=SplitOrderStatus.PENDING, verbose_name='状态')
    settle_time = models.DateTimeField(null=True, blank=True, verbose_name='结算时间')
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '分账单'
        verbose_name_plural = '分账单'
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['status', 'created_at'])]

    def __str__(self):
        return f'分账单#{self.pk} {self.total_amount} {self.get_status_display()}'


class SplitRecord(models.Model):
    split_order = models.ForeignKey(
        SplitOrder, on_delete=models.CASCADE,
        related_name='records', verbose_name='分账单',
    )
    account = models.ForeignKey(
        SplitAccount, on_delete=models.PROTECT,
        related_name='split_records', verbose_name='分账方',
    )
    account_type = models.PositiveSmallIntegerField(choices=AccountType.CHOICES, default=AccountType.COMPANY, verbose_name='分账方类型')
    fund_pool_code = models.CharField(max_length=30, verbose_name='资金池编码')
    gross_amount = models.DecimalField(max_digits=10, decimal_places=4, default=0, verbose_name='应分金额')
    fee_rate = models.DecimalField(max_digits=5, decimal_places=4, default=0, verbose_name='费率')
    fee_amount = models.DecimalField(max_digits=10, decimal_places=4, default=0, verbose_name='手续费')
    net_amount = models.DecimalField(max_digits=10, decimal_places=4, default=0, verbose_name='实到金额')
    is_custody = models.BooleanField(default=False, verbose_name='代管')
    is_subsidy = models.BooleanField(default=False, verbose_name='补贴')
    brokerage_linked = models.BooleanField(default=False, verbose_name='已联动佣金')
    settle_status = models.PositiveSmallIntegerField(choices=SplitRecordStatus.CHOICES, default=SplitRecordStatus.PENDING, verbose_name='结算状态')
    settle_time = models.DateTimeField(null=True, blank=True, verbose_name='结算时间')
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '分账流水'
        verbose_name_plural = '分账流水'
        ordering = ['split_order', 'id']
        indexes = [
            models.Index(fields=['account', 'settle_status']),
            models.Index(fields=['fund_pool_code']),
        ]

    def __str__(self):
        return f'{self.account.account_name} {self.fund_pool_code} {self.net_amount}'


class DepositCustody(models.Model):
    class Status:
        CUSTODY = 0
        RETURNED = 1
        CHOICES = [(CUSTODY, '代管中'), (RETURNED, '已全额退还')]

    account = models.ForeignKey(
        SplitAccount, on_delete=models.PROTECT,
        related_name='deposit_custodies', verbose_name='代管方',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='water_deposit_custodies', verbose_name='用户',
    )
    order = models.ForeignKey(
        'orders.Order', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='deposit_custodies', verbose_name='订单',
    )
    legacy_order_id = models.PositiveIntegerField(default=0, db_index=True, verbose_name='旧订单ID')
    deposit_count = models.PositiveIntegerField(default=0, verbose_name='代管桶数')
    deposit_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='代管总金额')
    rent_amount = models.DecimalField(max_digits=10, decimal_places=4, default=0, verbose_name='租金收入')
    rent_fee = models.DecimalField(max_digits=10, decimal_places=4, default=0, verbose_name='租金手续费')
    returned_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='已退还金额')
    status = models.PositiveSmallIntegerField(choices=Status.CHOICES, default=Status.CUSTODY, verbose_name='状态')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '押金代管台账'
        verbose_name_plural = '押金代管台账'
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['account', 'status']), models.Index(fields=['user', 'status'])]

    def __str__(self):
        return f'{self.user_id} 代管 {self.deposit_count} 桶'


class SplitRefundLog(models.Model):
    split_order = models.ForeignKey(
        SplitOrder, on_delete=models.CASCADE,
        related_name='refund_logs', verbose_name='分账单',
    )
    order = models.ForeignKey(
        'orders.Order', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='split_refund_logs', verbose_name='订单',
    )
    legacy_order_id = models.PositiveIntegerField(default=0, db_index=True, verbose_name='旧订单ID')
    refund_id = models.PositiveIntegerField(default=0, verbose_name='售后单ID')
    refund_price = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='本次退款金额')
    order_pay_price = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='订单实付金额')
    ratio_delta = models.DecimalField(max_digits=8, decimal_places=6, default=0, verbose_name='本次扣回比例')
    cum_ratio = models.DecimalField(max_digits=8, decimal_places=6, default=0, verbose_name='累计退款比例')
    clawed_detail = models.JSONField(default=dict, blank=True, verbose_name='扣回明细')
    is_full = models.BooleanField(default=False, verbose_name='是否全额退款')
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = '分账退款扣回台账'
        verbose_name_plural = '分账退款扣回台账'
        ordering = ['-created_at', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['refund_id'], condition=models.Q(refund_id__gt=0),
                name='uk_split_refund_refund_id',
            ),
        ]
        indexes = [models.Index(fields=['legacy_order_id'])]

    def __str__(self):
        return f'退款扣回 {self.refund_id}'


class SplitSettleLog(models.Model):
    class Status:
        PENDING = 0
        CONFIRMED = 1
        FAILED = 2
        CHOICES = [(PENDING, '待确认'), (CONFIRMED, '已确认'), (FAILED, '失败')]

    account = models.ForeignKey(
        SplitAccount, on_delete=models.PROTECT,
        related_name='settle_logs', verbose_name='分账方',
    )
    record_ids = models.JSONField(default=list, blank=True, verbose_name='分账流水ID列表')
    gross_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='汇总应分金额')
    fee_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='汇总手续费')
    net_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='汇总实到金额')
    bank_name = models.CharField(max_length=100, blank=True, default='', verbose_name='收款开户行')
    bank_account = models.CharField(max_length=50, blank=True, default='', verbose_name='收款银行账号')
    bank_serial = models.CharField(max_length=100, blank=True, default='', verbose_name='银行流水号')
    status = models.PositiveSmallIntegerField(choices=Status.CHOICES, default=Status.PENDING, verbose_name='状态')
    operator = models.CharField(max_length=50, blank=True, default='', verbose_name='操作人')
    remark = models.CharField(max_length=500, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    confirm_time = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')

    class Meta:
        verbose_name = '分账结算日志'
        verbose_name_plural = '分账结算日志'
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['account', 'status'])]

    def __str__(self):
        return f'{self.account.account_name} 结算 {self.net_amount}'


class CompanyBalance(models.Model):
    account = models.OneToOneField(
        SplitAccount, on_delete=models.CASCADE,
        related_name='balance', verbose_name='分账方',
    )
    total_income = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='累计应收')
    total_settled = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='累计已结算')
    total_fee = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='累计手续费')
    total_subsidy = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='累计补贴支出')
    balance = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='当前待结算余额')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '分账方余额'
        verbose_name_plural = '分账方余额'

    def __str__(self):
        return f'{self.account.account_name} 余额 {self.balance}'


class SplitDailyReport(models.Model):
    class Status:
        RUNNING = 0
        DONE = 1
        FAILED = 2
        CHOICES = [(RUNNING, '生成中'), (DONE, '完成'), (FAILED, '失败')]

    report_date = models.DateField(verbose_name='报告日')
    region = models.ForeignKey(
        'regions.Region', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='split_daily_reports', verbose_name='地区',
    )
    region_key = models.PositiveIntegerField(default=0, verbose_name='地区键')
    status = models.PositiveSmallIntegerField(choices=Status.CHOICES, default=Status.RUNNING, verbose_name='状态')
    order_count = models.PositiveIntegerField(default=0, verbose_name='分账单数')
    split_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='分账总金额')
    refund_count = models.PositiveIntegerField(default=0, verbose_name='退款回滚笔数')
    refund_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='退款回滚金额')
    ysepay_diff_count = models.PositiveIntegerField(default=0, verbose_name='银盛台账差异笔数')
    ysepay_diff_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='银盛台账差异金额')
    ysepay_pending_count = models.PositiveIntegerField(default=0, verbose_name='在途未回写笔数')
    deposit_in = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='押金代管收取')
    deposit_out = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='押金代管退还')
    payload = models.JSONField(default=dict, blank=True, verbose_name='明细快照')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '分账每日日报'
        verbose_name_plural = '分账每日日报'
        ordering = ['-report_date', '-region_key']
        constraints = [
            models.UniqueConstraint(fields=['report_date', 'region_key'], name='uk_split_report_date_region'),
        ]

    def __str__(self):
        return f'{self.report_date} {self.region_key}'


class YsepayTrade(models.Model):
    order = models.ForeignKey(
        'orders.Order', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='ysepay_trades', verbose_name='商城订单',
    )
    order_id_text = models.CharField(max_length=32, blank=True, default='', db_index=True, verbose_name='商城订单号')
    out_order_id = models.CharField(max_length=32, unique=True, verbose_name='银盛商户订单号')
    shop_date = models.CharField(max_length=8, blank=True, default='', verbose_name='商户日期')
    payee_merc_id = models.CharField(max_length=32, blank=True, default='', verbose_name='收款方商户号')
    appid = models.CharField(max_length=64, blank=True, default='', verbose_name='下单小程序appid')
    openid = models.CharField(max_length=64, blank=True, default='', verbose_name='用户openid')
    attach = models.CharField(max_length=32, blank=True, default='', verbose_name='回调业务标识')
    msg_code = models.CharField(max_length=8, blank=True, default='', verbose_name='下单报文编号')
    amount = models.PositiveIntegerField(default=0, verbose_name='支付金额(分)')
    trade_sn = models.CharField(max_length=64, blank=True, default='', verbose_name='银盛交易流水号')
    channel_recv_sn = models.CharField(max_length=64, blank=True, default='', verbose_name='渠道接收流水号')
    channel_send_sn = models.CharField(max_length=64, blank=True, default='', verbose_name='渠道发送流水号')
    refund_order_id = models.CharField(max_length=64, blank=True, default='', verbose_name='最近退款单号')
    refund_amount = models.PositiveIntegerField(default=0, verbose_name='累计退款金额(分)')
    status = models.PositiveSmallIntegerField(choices=YsepayTradeStatus.CHOICES, default=YsepayTradeStatus.PENDING, verbose_name='状态')
    notify_time = models.PositiveIntegerField(default=0, verbose_name='最近回调时间')
    deliver_status = models.PositiveSmallIntegerField(default=0, verbose_name='发货状态')
    deliver_time = models.PositiveIntegerField(default=0, verbose_name='发货通知成功时间')
    deliver_fail_msg = models.CharField(max_length=255, blank=True, default='', verbose_name='发货失败原因')
    confirm_time = models.PositiveIntegerField(default=0, verbose_name='确认收货时间')
    confirm_source = models.PositiveSmallIntegerField(default=0, verbose_name='确认来源')
    wx_ship_status = models.PositiveSmallIntegerField(default=0, verbose_name='微信发货上报状态')
    wx_ship_time = models.PositiveIntegerField(default=0, verbose_name='微信发货上报时间')
    wx_ship_fail_msg = models.CharField(max_length=255, blank=True, default='', verbose_name='微信上报失败原因')
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '银盛支付交易流水'
        verbose_name_plural = '银盛支付交易流水'
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['status']), models.Index(fields=['order_id_text'])]

    def __str__(self):
        return self.out_order_id


class YsepayDivLog(models.Model):
    order = models.ForeignKey(
        'orders.Order', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='ysepay_div_logs', verbose_name='商城订单',
    )
    order_id_text = models.CharField(max_length=32, blank=True, default='', db_index=True, verbose_name='商城订单号')
    out_order_id = models.CharField(max_length=32, unique=True, verbose_name='银盛商户订单号')
    shop_date = models.CharField(max_length=8, blank=True, default='', verbose_name='商户日期')
    payee_merc_id = models.CharField(max_length=32, blank=True, default='', verbose_name='收款方商户号')
    amount = models.PositiveIntegerField(default=0, verbose_name='原订单金额(分)')
    is_divistion = models.CharField(max_length=2, default='01', verbose_name='是否参与分账')
    division_mode = models.CharField(max_length=2, default='02', verbose_name='分账模式')
    div_list = models.JSONField(default=list, blank=True, verbose_name='提交的分账列表')
    div_total = models.PositiveIntegerField(default=0, verbose_name='分账合计(分)')
    status = models.PositiveSmallIntegerField(choices=YsepayDivStatus.CHOICES, default=YsepayDivStatus.PENDING, verbose_name='状态')
    sub_code = models.CharField(max_length=16, blank=True, default='', verbose_name='网关业务码')
    sub_msg = models.CharField(max_length=255, blank=True, default='', verbose_name='网关业务信息')
    skip_reason = models.CharField(max_length=255, blank=True, default='', verbose_name='跳过原因')
    req_id = models.CharField(max_length=64, blank=True, default='', verbose_name='网关请求流水号')
    notify_raw = models.JSONField(default=dict, blank=True, verbose_name='异步通知参数')
    notify_time = models.PositiveIntegerField(default=0, verbose_name='最近通知时间')
    retry_count = models.PositiveIntegerField(default=0, verbose_name='重试次数')
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '银盛分账登记台账'
        verbose_name_plural = '银盛分账登记台账'
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['status'])]

    def __str__(self):
        return self.out_order_id


class YsepayBankImport(models.Model):
    merc_id = models.CharField(max_length=32, blank=True, default='', verbose_name='银盛商户号')
    account_name = models.CharField(max_length=100, blank=True, default='', verbose_name='账户名称快照')
    period = models.CharField(max_length=7, blank=True, default='', verbose_name='账期')
    source_type = models.PositiveSmallIntegerField(default=1, choices=[(1, '文件导入'), (2, '手工录入')], verbose_name='来源')
    file_name = models.CharField(max_length=255, blank=True, default='', verbose_name='原始文件名')
    file_path = models.CharField(max_length=255, blank=True, default='', verbose_name='文件路径')
    file_ext = models.CharField(max_length=10, blank=True, default='', verbose_name='文件后缀')
    row_total = models.PositiveIntegerField(default=0, verbose_name='有效流水行数')
    income_count = models.PositiveIntegerField(default=0, verbose_name='收入笔数')
    income_amount = models.BigIntegerField(default=0, verbose_name='收入含费合计(分)')
    fee_amount = models.BigIntegerField(default=0, verbose_name='手续费合计(分)')
    expense_count = models.PositiveIntegerField(default=0, verbose_name='支出笔数')
    expense_amount = models.BigIntegerField(default=0, verbose_name='支出合计(分)')
    status = models.PositiveSmallIntegerField(default=1, choices=[(1, '生效'), (2, '已作废')], verbose_name='状态')
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    admin_id = models.PositiveIntegerField(default=0, verbose_name='操作管理员ID')
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '银行对账单导入批次'
        verbose_name_plural = '银行对账单导入批次'
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.merc_id} {self.period}'


class YsepayBankStatement(models.Model):
    import_batch = models.ForeignKey(
        YsepayBankImport, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='statements', verbose_name='导入批次',
    )
    merc_id = models.CharField(max_length=32, blank=True, default='', verbose_name='银盛商户号')
    trade_date = models.CharField(max_length=10, blank=True, default='', verbose_name='到账日期')
    direction = models.PositiveSmallIntegerField(default=1, choices=[(1, '收入'), (2, '支出')], verbose_name='方向')
    amount = models.BigIntegerField(default=0, verbose_name='含费金额(分)')
    fee = models.BigIntegerField(default=0, verbose_name='手续费(分)')
    net_amount = models.BigIntegerField(default=0, verbose_name='净额(分)')
    balance = models.BigIntegerField(default=0, verbose_name='账户余额(分)')
    counterparty = models.CharField(max_length=128, blank=True, default='', verbose_name='对方户名')
    summary = models.CharField(max_length=255, blank=True, default='', verbose_name='摘要')
    serial_no = models.CharField(max_length=64, blank=True, default='', verbose_name='银行流水号')
    raw_json = models.JSONField(default=dict, blank=True, verbose_name='原始行')
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = '银行对账单流水'
        verbose_name_plural = '银行对账单流水'
        ordering = ['-trade_date', '-id']
        indexes = [
            models.Index(fields=['merc_id', 'trade_date']),
            models.Index(fields=['direction']),
        ]

    def __str__(self):
        return f'{self.trade_date} {self.amount}'


class YsepayBankReconcileMark(models.Model):
    merc_id = models.CharField(max_length=32, blank=True, default='', verbose_name='银盛商户号')
    trade_date = models.CharField(max_length=10, blank=True, default='', verbose_name='对账日')
    status = models.PositiveSmallIntegerField(default=1, choices=[(1, '已核实'), (2, '忽略')], verbose_name='状态')
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='核实说明')
    admin_id = models.PositiveIntegerField(default=0, verbose_name='管理员ID')
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '银行对账差异标记'
        verbose_name_plural = '银行对账差异标记'
        constraints = [
            models.UniqueConstraint(fields=['merc_id', 'trade_date'], name='uk_ysepay_bank_merc_date'),
        ]

    def __str__(self):
        return f'{self.merc_id} {self.trade_date}'