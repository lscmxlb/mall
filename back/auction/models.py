"""竞价拍卖模型（M4-11，对标 Compiere B_Topic/B_Offer/B_Bid/B_Buyer/B_Seller）。"""
from django.conf import settings
from django.db import models


class Seller(models.Model):
    """卖方（对标 B_Seller）。"""

    name = models.CharField(max_length=100, unique=True, verbose_name='名称')
    partner = models.ForeignKey(
        'partners.BusinessPartner', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='auction_seller_profiles', verbose_name='业务伙伴',
    )
    contact = models.CharField(max_length=100, blank=True, default='', verbose_name='联系人')
    phone = models.CharField(max_length=50, blank=True, default='', verbose_name='电话')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '拍卖卖方'
        verbose_name_plural = '拍卖卖方'
        ordering = ['name']

    def __str__(self):
        return self.name


class Buyer(models.Model):
    """买方（对标 B_Buyer）：含保证金余额。"""

    name = models.CharField(max_length=100, unique=True, verbose_name='名称')
    partner = models.ForeignKey(
        'partners.BusinessPartner', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='auction_buyer_profiles', verbose_name='业务伙伴',
    )
    contact = models.CharField(max_length=100, blank=True, default='', verbose_name='联系人')
    phone = models.CharField(max_length=50, blank=True, default='', verbose_name='电话')
    deposit_balance = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='保证金余额',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '拍卖买方'
        verbose_name_plural = '拍卖买方'
        ordering = ['name']

    def __str__(self):
        return self.name


class AuctionTopic(models.Model):
    """拍卖场次（对标 B_Topic）。"""

    class AuctionType(models.TextChoices):
        ENGLISH = 'english', '英式（增价）'
        DUTCH = 'dutch', '荷兰式（减价）'
        SEALED = 'sealed', '密封报价'

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        ACTIVE = 'active', '进行中'
        CLOSED = 'closed', '已结束'
        CANCELLED = 'cancelled', '已取消'

    code = models.CharField(max_length=50, unique=True, verbose_name='场次编号')
    name = models.CharField(max_length=200, verbose_name='场次名称')
    description = models.TextField(blank=True, default='', verbose_name='说明')
    auction_type = models.CharField(
        max_length=20, choices=AuctionType.choices, default=AuctionType.ENGLISH,
        verbose_name='拍卖方式',
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    seller = models.ForeignKey(
        Seller, null=True, blank=True, on_delete=models.PROTECT,
        related_name='topics', verbose_name='卖方',
    )
    deposit = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='保证金',
    )
    min_increment = models.DecimalField(
        max_digits=18, decimal_places=2, default=1, verbose_name='最小加价',
    )
    starts_at = models.DateTimeField(null=True, blank=True, verbose_name='开始时间')
    ends_at = models.DateTimeField(null=True, blank=True, verbose_name='截止时间')
    winner = models.ForeignKey(
        Buyer, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='won_topics', verbose_name='中标买方',
    )
    winning_amount = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='成交金额',
    )
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name='结束时间')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='auction_topics_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '拍卖场次'
        verbose_name_plural = '拍卖场次'
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.code} {self.name}'


class AuctionOffer(models.Model):
    """拍品（对标 B_Offer）。"""

    class Status(models.TextChoices):
        OPEN = 'open', '待拍'
        SOLD = 'sold', '已成交'
        UNSOLD = 'unsold', '流拍'

    topic = models.ForeignKey(
        AuctionTopic, on_delete=models.CASCADE, related_name='offers', verbose_name='场次',
    )
    code = models.CharField(max_length=50, unique=True, verbose_name='拍品编号')
    name = models.CharField(max_length=200, verbose_name='拍品名称')
    description = models.TextField(blank=True, default='', verbose_name='说明')
    quantity = models.DecimalField(
        max_digits=18, decimal_places=4, default=1, verbose_name='数量',
    )
    uom = models.CharField(max_length=20, blank=True, default='', verbose_name='单位')
    start_price = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='起拍价',
    )
    reserve_price = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='保留价',
    )
    current_price = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='当前价',
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.OPEN, verbose_name='状态',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '拍品'
        verbose_name_plural = '拍品'
        ordering = ['id']

    def __str__(self):
        return f'{self.code} {self.name}'


class AuctionHold(models.Model):
    """保证金冻结记录（M4-11）：出价时按场次冻结买方余额，结标/取消时释放或没收。"""

    class Status(models.TextChoices):
        HELD = 'held', '冻结中'
        RELEASED = 'released', '已释放'
        FORFEITED = 'forfeited', '已没收'

    topic = models.ForeignKey(
        AuctionTopic, on_delete=models.PROTECT, related_name='holds', verbose_name='场次',
    )
    buyer = models.ForeignKey(
        Buyer, on_delete=models.PROTECT, related_name='holds', verbose_name='买方',
    )
    amount = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='冻结金额')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.HELD, verbose_name='状态',
    )
    released_at = models.DateTimeField(null=True, blank=True, verbose_name='释放/没收时间')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '拍卖保证金'
        verbose_name_plural = '拍卖保证金'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['topic', 'buyer'], name='uniq_auction_hold_topic_buyer'),
        ]

    def __str__(self):
        return f'{self.topic_id}:{self.buyer_id}:{self.amount}({self.status})'


class Bid(models.Model):
    """出价（对标 B_Bid）。"""

    class Status(models.TextChoices):
        ACTIVE = 'active', '有效'
        OUTBID = 'outbid', '被超越'
        WON = 'won', '中标'
        LOST = 'lost', '未中'
        CANCELLED = 'cancelled', '已撤销'

    offer = models.ForeignKey(
        AuctionOffer, on_delete=models.CASCADE, related_name='bids', verbose_name='拍品',
    )
    buyer = models.ForeignKey(
        Buyer, on_delete=models.PROTECT, related_name='bids', verbose_name='买方',
    )
    amount = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='出价')
    is_sealed = models.BooleanField(default=False, verbose_name='密封报价')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE, verbose_name='状态',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='auction_bids', verbose_name='操作人',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '出价'
        verbose_name_plural = '出价'
        ordering = ['-amount', 'created_at']
        indexes = [
            models.Index(fields=['offer', 'status'], name='idx_bid_offer_status'),
        ]

    def __str__(self):
        return f'{self.offer_id}:{self.amount}'
