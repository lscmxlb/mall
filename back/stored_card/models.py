from django.conf import settings
from django.db import models


class CardSource(models.IntegerChoices):
    ONLINE = 1, '线上购卡'
    OFFLINE = 2, '线下制卡'


class CardStatus(models.IntegerChoices):
    PENDING = 0, '待核销'
    REDEEMED = 1, '已核销'
    REFUNDING = 2, '退款中'
    VOID = 3, '已作废'
    EXPIRED = 4, '已过期'


class BatchStatus(models.IntegerChoices):
    DISABLED = 0, '未启用'
    ENABLED = 1, '已启用'
    VOID = 2, '已作废'


class StoredCardFace(models.Model):
    name = models.CharField(max_length=50, verbose_name='面额档名称')
    face_value = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='面额金额')
    sale_price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='线上售价')
    product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='stored_card_faces', verbose_name='关联商品',
    )
    reward_ratio = models.DecimalField(max_digits=5, decimal_places=2, default=0, verbose_name='线下分成比例%')
    status = models.SmallIntegerField(default=1, verbose_name='状态')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('face_value', 'id')
        verbose_name = '储值卡面额档'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.name} {self.face_value}'


class StoredCardBatch(models.Model):
    batch_no = models.CharField(max_length=32, unique=True, verbose_name='批次编号')
    face = models.ForeignKey(StoredCardFace, on_delete=models.PROTECT, related_name='batches', verbose_name='面额档')
    face_value = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='面额快照')
    total = models.PositiveIntegerField(default=0, verbose_name='制卡数量')
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='stored_card_batches', verbose_name='归属人',
    )
    owner_level_id = models.PositiveIntegerField(default=0, verbose_name='归属层级ID')
    owner_name = models.CharField(max_length=50, blank=True, verbose_name='归属人名称快照')
    division_uid = models.PositiveIntegerField(default=0, verbose_name='事业部UID')
    reward_ratio = models.DecimalField(max_digits=5, decimal_places=2, default=0, verbose_name='分成比例%')
    enabled_status = models.SmallIntegerField(choices=BatchStatus.choices, default=BatchStatus.DISABLED, verbose_name='启用状态')
    enable_time = models.DateTimeField(null=True, blank=True, verbose_name='启用时间')
    expire_time = models.DateTimeField(null=True, blank=True, verbose_name='统一到期时间')
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='stored_card_batch_ops', verbose_name='操作管理员',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-id',)
        verbose_name = '储值卡线下批次'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.batch_no


class StoredCard(models.Model):
    card_no = models.CharField(max_length=32, unique=True, verbose_name='卡号')
    key_hash = models.CharField(max_length=64, unique=True, null=True, blank=True, verbose_name='密钥哈希')
    key_cipher = models.CharField(max_length=255, blank=True, verbose_name='密钥密文')
    key_mask = models.CharField(max_length=16, blank=True, verbose_name='密钥掩码')
    source = models.SmallIntegerField(choices=CardSource.choices, default=CardSource.ONLINE, verbose_name='来源')
    batch = models.ForeignKey(
        StoredCardBatch, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='cards', verbose_name='线下批次',
    )
    face = models.ForeignKey(StoredCardFace, on_delete=models.PROTECT, related_name='cards', verbose_name='面额档')
    face_value = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='面额快照')
    pay_order_id = models.BigIntegerField(null=True, blank=True, unique=True, verbose_name='线上购卡订单ID')
    pay_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='purchased_stored_cards', verbose_name='线上购卡人',
    )
    status = models.SmallIntegerField(choices=CardStatus.choices, default=CardStatus.PENDING, verbose_name='状态')
    redeem_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='redeemed_stored_cards', verbose_name='核销人',
    )
    redeem_time = models.DateTimeField(null=True, blank=True, verbose_name='核销时间')
    expire_time = models.DateTimeField(null=True, blank=True, verbose_name='到期时间')
    remark = models.CharField(max_length=255, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-id',)
        indexes = [
            models.Index(fields=['batch', 'status']),
            models.Index(fields=['pay_user', 'status']),
        ]
        verbose_name = '储值卡'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.card_no


class StoredCardReward(models.Model):
    card = models.OneToOneField(StoredCard, on_delete=models.CASCADE, related_name='reward', verbose_name='卡')
    card_no = models.CharField(max_length=32, verbose_name='卡号快照')
    batch = models.ForeignKey(StoredCardBatch, null=True, blank=True, on_delete=models.SET_NULL, related_name='rewards', verbose_name='批次')
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='stored_card_rewards', verbose_name='分成归属人',
    )
    owner_level_id = models.PositiveIntegerField(default=0, verbose_name='归属层级ID')
    owner_name = models.CharField(max_length=50, blank=True, verbose_name='归属人名称快照')
    division_uid = models.PositiveIntegerField(default=0, verbose_name='事业部UID')
    face_value = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='核销面额')
    reward_ratio = models.DecimalField(max_digits=5, decimal_places=2, verbose_name='分成比例%')
    reward_amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='分成金额')
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='stored_card_reward_uses', verbose_name='核销客户',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='核销时间')

    class Meta:
        ordering = ('-id',)
        verbose_name = '储值卡分成台账'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.card_no} {self.reward_amount}'


class MemberCardBatch(models.Model):
    title = models.CharField(max_length=100, verbose_name='批次名称')
    total_num = models.PositiveIntegerField(default=0, verbose_name='生成数量')
    use_start_time = models.DateTimeField(null=True, blank=True, verbose_name='体验开始时间')
    use_end_time = models.DateTimeField(null=True, blank=True, verbose_name='体验结束时间')
    use_day = models.PositiveIntegerField(default=0, verbose_name='体验天数')
    used_num = models.PositiveIntegerField(default=0, verbose_name='已使用数量')
    status = models.SmallIntegerField(default=0, verbose_name='批次状态')
    sort = models.IntegerField(default=0, verbose_name='排序')
    qrcode = models.CharField(max_length=255, blank=True, verbose_name='二维码路径')
    remark = models.CharField(max_length=512, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('sort', '-id')
        verbose_name = '会员卡批次'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.title


class MemberCard(models.Model):
    batch = models.ForeignKey(MemberCardBatch, on_delete=models.CASCADE, related_name='cards', verbose_name='卡批次')
    card_number = models.CharField(max_length=20, unique=True, verbose_name='卡号')
    password_hash = models.CharField(max_length=128, verbose_name='密码哈希')
    password_mask = models.CharField(max_length=12, blank=True, verbose_name='密码掩码')
    use_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='member_cards', verbose_name='使用用户',
    )
    use_time = models.DateTimeField(null=True, blank=True, verbose_name='使用时间')
    status = models.SmallIntegerField(default=0, verbose_name='卡状态')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-id',)
        verbose_name = '会员卡'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.card_number