from django.conf import settings
from django.db import models
from django.db.models import F, Q


class TicketType(models.IntegerChoices):
    BUY = 1, '购买充值'
    VERIFY = 2, '核销扣减'
    GIFT = 3, '买赠赠送'
    REFUND = 4, '退款扣回'
    ADMIN_ADJUST = 5, '后台调整'
    COUPON_GIFT = 6, '券赠送'
    AD_EXCHANGE = 7, '广告积分兑换'


class TicketAccountStatus(models.IntegerChoices):
    EXPIRED = 0, '已过期'
    ACTIVE = 1, '有效'


class DepositStatus(models.IntegerChoices):
    UNPAID = 0, '未支付'
    PAID = 1, '已支付'
    REFUNDED = 2, '已退桶退款'
    EXEMPT = 3, '豁免'


class DepositLogType(models.IntegerChoices):
    PAY = 1, '缴纳'
    REFUND = 2, '退桶'
    ADD = 3, '追加'
    ADJUST = 4, '后台调整'


class DebtStatus(models.IntegerChoices):
    PENDING = 0, '待补缴'
    PAID = 1, '已补缴'


class BucketState(models.IntegerChoices):
    LEASED_IN = 1, '已租入工厂'
    FACTORY_STOCK = 2, '工厂库存'
    IN_TRANSIT = 3, '运输在途'
    STORE_STOCK = 4, '门店满桶库存'
    WITH_CUSTOMER = 5, '在客户处'
    STORE_EMPTY = 6, '门店空桶暂存'
    RETURN_TRANSIT = 7, '返厂运输在途'
    FACTORY_RETURN = 8, '工厂已收回'
    RETURNED = 9, '已归还租赁公司'
    OWED_DEPOSIT = 10, '客户欠桶'
    DAMAGED = 11, '已破损'
    LOST = 12, '已丢失'


class HolderType(models.IntegerChoices):
    UNKNOWN = 0, '未知'
    LEASE_COMPANY = 1, '租赁公司'
    FACTORY = 2, '工厂'
    LOGISTICS = 3, '物流'
    STORE = 4, '门店'
    CUSTOMER = 5, '客户'


class LeaseContractStatus(models.IntegerChoices):
    DRAFT = 0, '草稿'
    ACTIVE = 1, '租赁中'
    RETURNED = 2, '已归还'
    CANCELLED = 3, '已取消'


class LeaseBillingStatus(models.IntegerChoices):
    PENDING = 0, '待确认'
    CONFIRMED = 1, '已确认'
    PAID = 2, '已支付'
    VOID = 3, '已作废'


class WaterProductConfig(models.Model):
    """桶装水商品配置；套餐归一到基础商品账户。"""

    WATER_TYPE_CHOICES = [
        (0, '普通商品'),
        (1, '水票'),
        (2, '促销套餐'),
        (3, '配送费'),
    ]

    product = models.OneToOneField(
        'products.Product', on_delete=models.CASCADE,
        related_name='water_config', verbose_name='销售商品',
    )
    base_product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.PROTECT,
        related_name='water_base_configs', verbose_name='归属基础水种',
        help_text='促销套餐必须归属一个水票类基础商品；水票/押金/配送/佣金按基础水种归集',
    )
    water_type = models.SmallIntegerField(
        choices=WATER_TYPE_CHOICES, default=0, verbose_name='业务类型',
    )
    is_bucket_deposit = models.BooleanField(default=False, verbose_name='循环桶押金')
    deposit_price = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='单桶押金',
    )
    buy_count = models.PositiveIntegerField(default=0, verbose_name='购买水票张数')
    give_buckets = models.PositiveIntegerField(default=0, verbose_name='赠送桶数')
    total_buckets = models.PositiveIntegerField(default=0, verbose_name='到账总桶数')
    expire_days = models.PositiveIntegerField(default=365, verbose_name='有效期天数')
    delivery_fee = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='单次配送费',
    )
    delivery_fee_once = models.BooleanField(default=True, verbose_name='配送费一单一程只收一次')
    min_delivery_buckets = models.PositiveIntegerField(default=0, verbose_name='起送桶数')
    credit_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='商品固定信用额度',
    )
    allow_pickup = models.BooleanField(default=True, verbose_name='允许网点自提')
    sort = models.PositiveIntegerField(default=0, verbose_name='排序')
    status = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '桶装水套餐'
        verbose_name_plural = '桶装水套餐'
        ordering = ['sort', 'id']

    def save(self, *args, **kwargs):
        if not self.total_buckets:
            self.total_buckets = self.buy_count + self.give_buckets
        super().save(*args, **kwargs)

    @property
    def ticket_product(self):
        """水票账户/押金/配送/佣金归集口径：套餐落到基础水种，基础/普通商品落到自身。"""
        return self.base_product or self.product

    def __str__(self):
        return f'{self.product.title}（{self.total_buckets}桶）'


class TicketAccount(models.Model):
    """水票账户：按用户 + 基础商品唯一；remaining 允许为负。"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='water_ticket_accounts', verbose_name='用户',
    )
    product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.PROTECT,
        related_name='water_ticket_accounts', verbose_name='基础商品',
        help_text='空表示全局水票池',
    )
    ticket_no = models.CharField(max_length=32, blank=True, default='', db_index=True, verbose_name='水票编号')
    total_buckets = models.BigIntegerField(default=0, verbose_name='累计到账桶数')
    used_buckets = models.BigIntegerField(default=0, verbose_name='已用桶数')
    remaining_buckets = models.BigIntegerField(default=0, verbose_name='剩余桶数')
    prepaid_delivery_buckets = models.BigIntegerField(default=0, verbose_name='预付配送资格剩余桶数')
    prepaid_delivery_fee = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name='累计收取配送费',
    )
    valid_start = models.DateField(null=True, blank=True, verbose_name='有效期开始')
    valid_end = models.DateField(null=True, blank=True, verbose_name='有效期结束')
    is_new_customer = models.BooleanField(default=True, verbose_name='是否新客户')
    deposit_paid = models.BooleanField(default=False, verbose_name='是否已缴押金')
    deposit_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name='已缴押金金额',
    )
    status = models.SmallIntegerField(
        choices=TicketAccountStatus.choices, default=TicketAccountStatus.ACTIVE,
        verbose_name='状态',
    )
    original_order_id = models.BigIntegerField(null=True, blank=True, verbose_name='原始订单ID')
    water_ticket_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name='水票部分金额',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '水票账户'
        verbose_name_plural = '水票账户'
        ordering = ['-id']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'product'], name='uk_water_ticket_user_product',
            ),
            models.UniqueConstraint(
                fields=['user'], condition=Q(product__isnull=True),
                name='uk_water_ticket_user_global',
            ),
            models.CheckConstraint(
                condition=Q(remaining_buckets=F('total_buckets') - F('used_buckets')),
                name='ck_water_ticket_balance',
            ),
        ]

    def __str__(self):
        product = self.product.title if self.product else '全局'
        return f'{self.user_id}/{product}: {self.remaining_buckets}桶'

    @property
    def available_buckets(self):
        return max(0, self.remaining_buckets)


class TicketLog(models.Model):
    """水票流水：唯一写入口在 water.services，禁止直接改账户余额。"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='water_ticket_logs', verbose_name='用户',
    )
    account = models.ForeignKey(
        TicketAccount, on_delete=models.CASCADE,
        related_name='logs', verbose_name='水票账户',
    )
    order_id = models.BigIntegerField(default=0, verbose_name='关联订单ID')
    change_buckets = models.BigIntegerField(default=0, verbose_name='变动桶数')
    before_buckets = models.BigIntegerField(default=0, verbose_name='变动前桶数')
    after_buckets = models.BigIntegerField(default=0, verbose_name='变动后桶数')
    type = models.SmallIntegerField(choices=TicketType.choices, default=TicketType.BUY, verbose_name='类型')
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    source_type = models.SmallIntegerField(default=0, verbose_name='来源类型')
    source_id = models.BigIntegerField(null=True, blank=True, verbose_name='来源业务ID')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '水票流水'
        verbose_name_plural = '水票流水'
        ordering = ['-id']
        indexes = [
            models.Index(fields=['user', '-created_at'], name='idx_ticket_log_user_time'),
            models.Index(fields=['account', 'type'], name='idx_ticket_log_account_type'),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['source_type', 'source_id'],
                condition=Q(source_type__gt=0),
                name='uk_ticket_log_source',
            ),
        ]

    def __str__(self):
        return f'{self.account_id} {self.change_buckets:+d} -> {self.after_buckets}'


class BucketDeposit(models.Model):
    """水桶押金台账，以支付成功为准入账。"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='water_bucket_deposits', verbose_name='用户',
    )
    order_id = models.BigIntegerField(default=0, verbose_name='押金订单ID')
    deposit_count = models.PositiveIntegerField(default=0, verbose_name='押金桶数')
    deposit_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='应收押金')
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='实缴押金')
    status = models.SmallIntegerField(
        choices=DepositStatus.choices, default=DepositStatus.UNPAID, verbose_name='状态',
    )
    pay_order_id = models.BigIntegerField(default=0, verbose_name='支付订单ID')
    pay_order_id_text = models.CharField(max_length=32, blank=True, default='', verbose_name='支付单号')
    pay_type = models.CharField(max_length=20, blank=True, default='', verbose_name='支付方式')
    paid_time = models.DateTimeField(null=True, blank=True, verbose_name='缴纳时间')
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '水桶押金'
        verbose_name_plural = '水桶押金'
        ordering = ['-id']
        indexes = [
            models.Index(fields=['user', 'status'], name='idx_deposit_user_status'),
        ]

    def __str__(self):
        return f'{self.user_id}: {self.deposit_count}桶/{self.paid_amount}元'


class DepositLog(models.Model):
    """押金流水：缴纳、退桶、追加。"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='water_deposit_logs', verbose_name='用户',
    )
    type = models.SmallIntegerField(choices=DepositLogType.choices, default=DepositLogType.PAY, verbose_name='类型')
    bucket_count = models.BigIntegerField(default=0, verbose_name='桶数（退桶为负）')
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='金额（退桶为负）')
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='单价')
    order_sn = models.CharField(max_length=32, blank=True, default='', verbose_name='关联订单号')
    pay_type = models.CharField(max_length=20, blank=True, default='', verbose_name='支付方式')
    status = models.SmallIntegerField(
        default=1, choices=[(0, '待处理'), (1, '已完成'), (2, '已失败')], verbose_name='状态',
    )
    before_count = models.BigIntegerField(default=0, verbose_name='操作前桶数')
    after_count = models.BigIntegerField(default=0, verbose_name='操作后桶数')
    operator = models.CharField(max_length=50, blank=True, default='', verbose_name='操作人')
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '押金流水'
        verbose_name_plural = '押金流水'
        ordering = ['-id']


class BucketCredit(models.Model):
    """循环桶信用额度账户，按用户 + 商品隔离。"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='water_bucket_credits', verbose_name='用户',
    )
    product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.PROTECT,
        related_name='water_bucket_credits', verbose_name='归属商品',
        help_text='空表示全局信用池',
    )
    credit_total = models.BigIntegerField(default=0, verbose_name='总额度（桶）')
    credit_used = models.BigIntegerField(default=0, verbose_name='已占用（桶）')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '桶信用池'
        verbose_name_plural = '桶信用池'
        constraints = [
            models.UniqueConstraint(fields=['user', 'product'], name='uk_bucket_credit_user_product'),
            models.UniqueConstraint(
                fields=['user'], condition=Q(product__isnull=True),
                name='uk_bucket_credit_user_global',
            ),
        ]

    def __str__(self):
        return f'{self.user_id}: {self.credit_used}/{self.credit_total}'

    @property
    def available(self):
        return max(0, self.credit_total - self.credit_used)


class BucketDebt(models.Model):
    """欠押金桶台账；欠桶 = 配送桶数 - 已押/已回收桶数。"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='water_bucket_debts', verbose_name='客户',
    )
    order_id = models.BigIntegerField(default=0, verbose_name='配送订单ID')
    delivery_man_id = models.BigIntegerField(default=0, verbose_name='配送员ID')
    store = models.ForeignKey(
        'store.Store', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_bucket_debts', verbose_name='门店',
    )
    product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.PROTECT,
        related_name='water_bucket_debts', verbose_name='基础商品',
    )
    delivery_buckets = models.PositiveIntegerField(default=0, verbose_name='本次配送桶数')
    deposit_count = models.PositiveIntegerField(default=0, verbose_name='客户已缴押金桶数')
    debt_buckets = models.PositiveIntegerField(default=0, verbose_name='欠押金桶数')
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, default=30, verbose_name='押金单价')
    debt_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='欠款金额')
    status = models.SmallIntegerField(choices=DebtStatus.choices, default=DebtStatus.PENDING, verbose_name='状态')
    paid_time = models.DateTimeField(null=True, blank=True, verbose_name='补缴时间')
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '欠桶台账'
        verbose_name_plural = '欠桶台账'
        ordering = ['-id']
        indexes = [
            models.Index(fields=['user', 'status'], name='idx_bucket_debt_user_status'),
        ]

    def __str__(self):
        return f'{self.user_id}: 欠{self.debt_buckets}桶'


class BucketBaseline(models.Model):
    """桶数口径冻结基线，用于增量对账。"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='water_bucket_baselines', verbose_name='用户',
    )
    product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.PROTECT,
        related_name='water_bucket_baselines', verbose_name='基础商品',
    )
    ticket_account = models.ForeignKey(
        TicketAccount, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='baselines', verbose_name='水票账户',
    )
    total_buckets = models.BigIntegerField(default=0, verbose_name='冻结总额')
    used_buckets = models.BigIntegerField(default=0, verbose_name='冻结已用')
    remaining_buckets = models.BigIntegerField(default=0, verbose_name='冻结剩余')
    last_log_id = models.BigIntegerField(default=0, verbose_name='流水水位')
    baseline_time = models.DateTimeField(verbose_name='基线时间')

    class Meta:
        verbose_name = '桶数基线'
        verbose_name_plural = '桶数基线'
        constraints = [
            models.UniqueConstraint(fields=['user', 'product'], name='uk_bucket_baseline_user_product'),
        ]


class BucketLeaseCompany(models.Model):
    """循环桶租赁公司。"""

    company_name = models.CharField(max_length=100, verbose_name='公司名称')
    contact_name = models.CharField(max_length=50, blank=True, default='', verbose_name='联系人')
    phone = models.CharField(max_length=20, blank=True, default='', verbose_name='电话')
    address = models.CharField(max_length=255, blank=True, default='', verbose_name='地址')
    total_leased = models.PositiveIntegerField(default=0, verbose_name='累计租出桶数')
    total_returned = models.PositiveIntegerField(default=0, verbose_name='累计收回桶数')
    current_holding = models.BigIntegerField(default=0, verbose_name='当前在外桶数')
    status = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '租赁公司'
        verbose_name_plural = '租赁公司'
        ordering = ['id']

    def __str__(self):
        return self.company_name


class BucketLeaseContract(models.Model):
    """循环桶租赁合同。"""

    contract_no = models.CharField(max_length=32, unique=True, verbose_name='合同编号')
    lease_company = models.ForeignKey(
        BucketLeaseCompany, on_delete=models.PROTECT,
        related_name='contracts', verbose_name='租赁公司',
    )
    factory_id = models.BigIntegerField(default=0, verbose_name='目标工厂ID')
    bucket_count = models.PositiveIntegerField(verbose_name='租赁桶数')
    unit_price_daily = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='日租金（元/桶/天）',
    )
    start_date = models.DateField(verbose_name='开始日期')
    expected_end_date = models.DateField(null=True, blank=True, verbose_name='预计归还日期')
    actual_end_date = models.DateField(null=True, blank=True, verbose_name='实际归还日期')
    status = models.SmallIntegerField(
        choices=LeaseContractStatus.choices, default=LeaseContractStatus.DRAFT,
        verbose_name='状态',
    )
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '租赁合同'
        verbose_name_plural = '租赁合同'
        ordering = ['-id']

    def __str__(self):
        return f'{self.contract_no}（{self.bucket_count}桶）'


class BucketInstance(models.Model):
    """物理桶实例：一桶一码，12 态生命周期。"""

    bucket_no = models.CharField(max_length=32, unique=True, verbose_name='桶编号')
    bucket_code = models.CharField(max_length=64, blank=True, default='', db_index=True, verbose_name='二维码/RFID')
    spec = models.CharField(max_length=50, default='17L', verbose_name='规格')
    lease_company = models.ForeignKey(
        BucketLeaseCompany, null=True, blank=True, on_delete=models.PROTECT,
        related_name='buckets', verbose_name='租赁公司',
    )
    lease_contract = models.ForeignKey(
        BucketLeaseContract, null=True, blank=True, on_delete=models.PROTECT,
        related_name='buckets', verbose_name='租赁合同',
    )
    lease_batch_no = models.CharField(max_length=32, blank=True, default='', verbose_name='租赁批次')
    lease_unit_price = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='日租金',
    )
    current_state = models.SmallIntegerField(
        choices=BucketState.choices, default=BucketState.LEASED_IN, verbose_name='当前状态',
    )
    current_holder_type = models.SmallIntegerField(
        choices=HolderType.choices, default=HolderType.UNKNOWN, verbose_name='持有方类型',
    )
    current_holder_id = models.BigIntegerField(default=0, verbose_name='持有方ID')
    product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.PROTECT,
        related_name='water_bucket_instances', verbose_name='关联商品',
    )
    factory_id = models.BigIntegerField(default=0, verbose_name='工厂ID')
    store = models.ForeignKey(
        'store.Store', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_bucket_instances', verbose_name='当前门店',
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_bucket_instances', verbose_name='当前客户',
    )
    lease_in_time = models.DateTimeField(null=True, blank=True, verbose_name='租入时间')
    factory_stock_time = models.DateTimeField(null=True, blank=True, verbose_name='工厂入库时间')
    depart_from_factory_time = models.DateTimeField(null=True, blank=True, verbose_name='离开工厂时间')
    arrive_store_time = models.DateTimeField(null=True, blank=True, verbose_name='到达门店时间')
    deliver_to_customer_time = models.DateTimeField(null=True, blank=True, verbose_name='送达客户时间')
    return_to_store_time = models.DateTimeField(null=True, blank=True, verbose_name='空桶回店时间')
    depart_to_factory_time = models.DateTimeField(null=True, blank=True, verbose_name='返厂离店时间')
    return_to_factory_time = models.DateTimeField(null=True, blank=True, verbose_name='到厂时间')
    return_to_lease_time = models.DateTimeField(null=True, blank=True, verbose_name='归还租赁时间')
    cycle_count = models.PositiveIntegerField(default=0, verbose_name='已完成轮回次数')
    current_cycle_start = models.DateTimeField(null=True, blank=True, verbose_name='当前轮回起点')
    deposit_paid = models.BooleanField(default=False, verbose_name='押金是否已收')
    deposit_order_id = models.BigIntegerField(default=0, verbose_name='押金订单ID')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '循环桶实例'
        verbose_name_plural = '循环桶实例'
        ordering = ['-id']
        indexes = [
            models.Index(fields=['current_state', 'current_holder_type'], name='idx_bucket_state_holder'),
            models.Index(fields=['store', 'customer'], name='idx_bucket_store_customer'),
            models.Index(fields=['lease_company'], name='idx_bucket_lease_company'),
        ]

    def __str__(self):
        return f'{self.bucket_no}（{self.get_current_state_display()}）'


class BucketLifecycleLog(models.Model):
    """桶状态流转日志；每次流转必须写一条。"""

    bucket = models.ForeignKey(
        BucketInstance, on_delete=models.CASCADE,
        related_name='lifecycle_logs', verbose_name='桶',
    )
    from_state = models.SmallIntegerField(choices=BucketState.choices, null=True, blank=True, verbose_name='原状态')
    to_state = models.SmallIntegerField(choices=BucketState.choices, verbose_name='新状态')
    event = models.CharField(max_length=64, verbose_name='事件')
    operator_type = models.CharField(
        max_length=20, blank=True, default='system', verbose_name='操作方类型',
    )
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_bucket_operations', verbose_name='操作人',
    )
    store = models.ForeignKey(
        'store.Store', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_bucket_logs', verbose_name='门店',
    )
    vehicle_id = models.BigIntegerField(default=0, verbose_name='车辆ID')
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_bucket_customer_logs', verbose_name='客户',
    )
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    occurred_at = models.DateTimeField(verbose_name='发生时间')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '桶生命周期日志'
        verbose_name_plural = '桶生命周期日志'
        ordering = ['-occurred_at', '-id']
        indexes = [
            models.Index(fields=['bucket', '-occurred_at'], name='idx_bucket_log_time'),
        ]

    def __str__(self):
        return f'{self.bucket_id}: {self.from_state}->{self.to_state} {self.event}'


class BucketLeaseBilling(models.Model):
    """租赁计费账单：按账期汇总在租桶数与金额。"""

    contract = models.ForeignKey(
        BucketLeaseContract, on_delete=models.PROTECT,
        related_name='billings', verbose_name='租赁合同',
    )
    period_start = models.DateField(verbose_name='账期开始')
    period_end = models.DateField(verbose_name='账期结束')
    leased_count = models.PositiveIntegerField(default=0, verbose_name='在租桶数')
    billable_days = models.PositiveIntegerField(default=0, verbose_name='计费天数')
    unit_price_daily = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='日租金',
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='金额')
    status = models.SmallIntegerField(
        choices=LeaseBillingStatus.choices, default=LeaseBillingStatus.PENDING,
        verbose_name='状态',
    )
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '租赁计费'
        verbose_name_plural = '租赁计费'
        ordering = ['-period_start', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['contract', 'period_start', 'period_end'],
                name='uk_lease_billing_period',
            ),
        ]

    def __str__(self):
        return f'{self.contract.contract_no} {self.period_start}~{self.period_end}'

class EnterpriseCustomer(models.Model):
    """政企客户档案：客户分组决定商品可见范围，储值卡面额决定企业可购卡种。"""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='enterprise_profile', verbose_name='客户账号',
    )
    company_name = models.CharField(max_length=120, verbose_name='企业名称')
    unified_social_code = models.CharField(max_length=32, blank=True, verbose_name='统一社会信用代码')
    contact_name = models.CharField(max_length=50, blank=True, verbose_name='联系人')
    contact_phone = models.CharField(max_length=20, blank=True, verbose_name='联系电话')
    credit_limit = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name='企业授信额度',
    )
    stored_card_faces = models.ManyToManyField(
        'stored_card.StoredCardFace', blank=True,
        related_name='enterprise_customers', verbose_name='企业储值卡面额',
    )
    status = models.BooleanField(default=True, verbose_name='是否启用')
    remark = models.CharField(max_length=255, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-id',)
        verbose_name = '政企客户'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.company_name


class AdExchangeRule(models.Model):
    """广告积分/元宝换水规则；兑换时按规则扣积分并发放水票。"""

    name = models.CharField(max_length=80, verbose_name='规则名称')
    product = models.ForeignKey(
        'products.Product', on_delete=models.PROTECT,
        related_name='ad_exchange_rules', verbose_name='兑换商品',
    )
    points_cost = models.PositiveIntegerField(verbose_name='消耗积分')
    buckets = models.PositiveIntegerField(default=1, verbose_name='兑换桶数')
    daily_limit = models.PositiveIntegerField(default=0, verbose_name='每人每日上限（0不限）')
    status = models.BooleanField(default=True, verbose_name='是否启用')
    sort = models.PositiveIntegerField(default=0, verbose_name='排序')
    remark = models.CharField(max_length=255, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('sort', 'id')
        verbose_name = '积分换水规则'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class AdExchangeRecord(models.Model):
    STATUS_CHOICES = [(0, '待处理'), (1, '兑换成功'), (2, '兑换失败')]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='ad_exchange_records', verbose_name='用户',
    )
    rule = models.ForeignKey(
        AdExchangeRule, on_delete=models.PROTECT,
        related_name='records', verbose_name='兑换规则',
    )
    points_cost = models.PositiveIntegerField(verbose_name='消耗积分')
    buckets = models.PositiveIntegerField(verbose_name='兑换桶数')
    status = models.SmallIntegerField(choices=STATUS_CHOICES, default=0, verbose_name='状态')
    ticket_log = models.ForeignKey(
        'water.TicketLog', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='ad_exchange_records', verbose_name='水票流水',
    )
    operator = models.CharField(max_length=50, blank=True, verbose_name='操作人')
    remark = models.CharField(max_length=255, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-id',)
        verbose_name = '积分换水记录'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.user_id} {self.rule_id} {self.buckets}'
