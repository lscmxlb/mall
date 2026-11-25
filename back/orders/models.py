from django.db import models
from django.conf import settings
from products.models import Product

from common_doc.doc_status import DocStatus
from common_doc.models import ShadowDocStatusMixin
from roles.data_scope import scoped_manager


class Channel(models.Model):
    """销售渠道注册表（D1/D17：订单核心带渠道来源，渠道专属字段放扩展表）"""
    code = models.CharField(max_length=30, unique=True, verbose_name='渠道编码')
    name = models.CharField(max_length=50, verbose_name='渠道名称')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '销售渠道'
        verbose_name_plural = '销售渠道'
        ordering = ['sort_order', 'id']

    def __str__(self):
        return f'{self.name}({self.code})'


class Order(ShadowDocStatusMixin, models.Model):
    """
    订单核心（D17：渠道来源 + 渠道扩展表 + 状态机）
    """
    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('confirmed', '已确认'),
        ('shipped', '已发货'),
        ('delivered', '已送达'),
        ('cancelled', '已取消'),
        ('refunded', '已退款'),
    ]

    # doc_status 影子映射（D26）：旧 status 仍是唯一事实源，供商城/渠道前端继续使用
    DOC_STATUS_MAP = {
        'pending': DocStatus.DRAFTED,
        'confirmed': DocStatus.IN_PROGRESS,
        'shipped': DocStatus.COMPLETED,
        'delivered': DocStatus.COMPLETED,
        'cancelled': DocStatus.VOIDED,
        'refunded': DocStatus.REVERSED,
    }

    ORDER_TYPES = [
        ('product', '产品订单'),
        ('service', '服务订单'),
        ('subscription', '订阅订单'),
    ]

    # 商城订单无员工归属人维度：self/department 档位退化为组织裁剪
    objects = scoped_manager(user_field=None, org_field='org')

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='orders', verbose_name='用户'
    )

    channel = models.ForeignKey(
        Channel, on_delete=models.PROTECT, related_name='orders', verbose_name='销售渠道'
    )
    merchant = models.ForeignKey(
        'merchants.Merchant', on_delete=models.CASCADE,
        related_name='orders', null=True, blank=True,
        verbose_name='所属商户'
    )
    parent_order = models.ForeignKey(
        'self', on_delete=models.CASCADE, null=True, blank=True,
        related_name='sub_orders', verbose_name='主订单'
    )
    order_number = models.CharField(max_length=50, unique=True, verbose_name='订单号')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    order_type = models.CharField(max_length=20, choices=ORDER_TYPES, default='product', verbose_name='订单类型')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='总金额')
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='折扣金额')
    delivery_fee = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='配送费',
    )
    deposit_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='桶押金',
    )
    final_amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='实付金额')
    payment_method = models.CharField(max_length=50, verbose_name='支付方式')
    notes = models.TextField(blank=True, verbose_name='备注')
    merchant_remark = models.TextField(blank=True, default='', verbose_name='商家备注')
    # 数据权限归属（M0）：商城订单无员工归属人维度，只挂组织
    org = models.ForeignKey(
        'roles.Org', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='orders', verbose_name='所属组织',
    )

    # 本地生活扩展
    appointment_time = models.DateTimeField(null=True, blank=True, verbose_name='预约时间')
    service_address = models.TextField(blank=True, verbose_name='上门服务地址')
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True, verbose_name='用户纬度')
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True, verbose_name='用户经度')
    distance = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, verbose_name='距离(km)')

    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        app_label = 'orders'
        verbose_name = '订单'
        verbose_name_plural = '订单'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['channel', 'status', '-created_at']),
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['merchant', 'status', '-created_at']),
        ]

    def __str__(self):
        merchant_str = f' [{self.merchant.name}]' if self.merchant else ''
        user_str = self.user.username if self.user else '未登录用户'
        return f'Order #{self.order_number}{merchant_str} - {user_str}'


class MallOrder(models.Model):
    """商城渠道订单扩展（D17：渠道专属字段——收货信息快照）"""
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='mall', verbose_name='订单')
    receiver_name = models.CharField(max_length=100, blank=True, default='', verbose_name='收货人')
    receiver_phone = models.CharField(max_length=20, blank=True, default='', verbose_name='联系电话')
    province = models.CharField(max_length=50, blank=True, default='', verbose_name='省份')
    city = models.CharField(max_length=50, blank=True, default='', verbose_name='城市')
    district = models.CharField(max_length=50, blank=True, default='', verbose_name='区县')
    detail = models.CharField(max_length=300, blank=True, default='', verbose_name='详细地址')
    postal_code = models.CharField(max_length=10, blank=True, default='', verbose_name='邮编')
    billing_address = models.TextField(blank=True, default='', verbose_name='账单地址')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '商城订单扩展'
        verbose_name_plural = '商城订单扩展'

    @property
    def full_address(self):
        parts = [self.province, self.city, self.district, self.detail]
        return ' '.join(p for p in parts if p)

    def __str__(self):
        return f'{self.order.order_number} - {self.receiver_name} {self.receiver_phone}'


class StoreOrder(models.Model):
    """门店渠道订单扩展（D16/D17：门店档案 + 到店自提）。

    订单核心 `channel=store`；本表承载门店、自提码与备货/核销状态。
    履约映射：支付成功=待备货；门店备货完成 shipped=待自提；核销后 delivered=已自提。
    """
    PICKUP_STATUS_CHOICES = [
        ('pending', '待备货'),
        ('ready', '待自提'),
        ('picked_up', '已自提'),
        ('cancelled', '已取消'),
    ]

    order = models.OneToOneField(
        Order, on_delete=models.CASCADE, related_name='store', verbose_name='订单',
    )
    store = models.ForeignKey(
        'store.Store', on_delete=models.PROTECT,
        related_name='orders', verbose_name='自提门店',
    )
    pickup_code = models.CharField(
        max_length=16, db_index=True, verbose_name='自提码',
        help_text='到店核销凭据（同一主单拆单时子单共用）',
    )
    pickup_status = models.CharField(
        max_length=20, choices=PICKUP_STATUS_CHOICES, default='pending', verbose_name='自提状态',
    )
    contact_name = models.CharField(max_length=100, blank=True, default='', verbose_name='自提人')
    contact_phone = models.CharField(max_length=20, blank=True, default='', verbose_name='联系电话')
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='自提备注')
    ready_at = models.DateTimeField(null=True, blank=True, verbose_name='备货完成时间')
    picked_up_at = models.DateTimeField(null=True, blank=True, verbose_name='自提核销时间')
    picked_up_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='store_pickups', verbose_name='核销操作人',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '门店订单扩展'
        verbose_name_plural = '门店订单扩展'
        indexes = [
            models.Index(fields=['store', 'pickup_status']),
            models.Index(fields=['pickup_code']),
        ]

    def __str__(self):
        return f'{self.order.order_number} - {self.store.name} - {self.get_pickup_status_display()}'


class Payment(models.Model):
    """支付记录"""
    STATUS_CHOICES = [
        ('pending', '待支付'),
        ('success', '支付成功'),
        ('failed', '支付失败'),
        ('refunded', '已退款'),
    ]
    METHOD_CHOICES = [
        ('wechat', '微信支付'),
        ('alipay', '支付宝'),
        ('yspay', '银盛支付'),
        ('balance', '余额'),
        ('cod', '货到付款'),
        ('bank_transfer', '银行转账'),
    ]

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='payments', verbose_name='订单')
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='支付金额')
    payment_method = models.CharField(max_length=20, choices=METHOD_CHOICES, verbose_name='支付方式')
    transaction_id = models.CharField(max_length=100, blank=True, verbose_name='第三方支付流水号')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    paid_at = models.DateTimeField(null=True, blank=True, verbose_name='支付时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '支付记录'
        verbose_name_plural = '支付记录'
        ordering = ['-created_at']

    def __str__(self):
        return f'Payment #{self.id} - {self.order.order_number} - {self.get_status_display()}'


class Refund(models.Model):
    """退款申请"""
    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('approved', '已批准'),
        ('rejected', '已拒绝'),
        ('completed', '已完成'),
    ]

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='refunds', verbose_name='订单')
    merchant = models.ForeignKey('merchants.Merchant', on_delete=models.CASCADE, null=True, blank=True, verbose_name='商户')
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='退款金额')
    reason = models.TextField(verbose_name='退款原因')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='申请时间')
    handled_at = models.DateTimeField(null=True, blank=True, verbose_name='处理时间')
    handled_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, verbose_name='处理人')

    class Meta:
        verbose_name = '退款申请'
        verbose_name_plural = '退款申请'
        ordering = ['-created_at']

    def __str__(self):
        return f'Refund #{self.id} - {self.order.order_number} - {self.get_status_display()}'


class OrderContract(models.Model):
    """订单电子合同（PLG-5：大鸿签插件，租户发起、客户签署）"""
    STATUS_CHOICES = [
        ('created', '已创建'),
        ('signing', '签署中'),
        ('signed', '已签署'),
        ('revoked', '已撤销'),
        ('failed', '签署失败'),
    ]

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='contracts', verbose_name='订单')
    contract_no = models.CharField(max_length=64, db_index=True, verbose_name='合同编号（签章平台）')
    title = models.CharField(max_length=128, verbose_name='合同标题')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='created', verbose_name='状态')
    sign_url = models.CharField(max_length=500, blank=True, default='', verbose_name='签署链接')
    signer_name = models.CharField(max_length=64, blank=True, default='', verbose_name='签署人')
    signer_phone = models.CharField(max_length=20, blank=True, default='', verbose_name='签署人手机号')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='发起人'
    )
    signed_at = models.DateTimeField(null=True, blank=True, verbose_name='签署完成时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '订单电子合同'
        verbose_name_plural = '订单电子合同'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.contract_no} - {self.order.order_number} - {self.get_status_display()}'

class OrderItem(models.Model):
    """
    订单项模型（D17：挂 SKU + 下单时快照）
    """
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items', verbose_name='订单')
    product = models.ForeignKey(
        Product, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='order_items', verbose_name='产品',
        help_text='历史订单可能已无对应现行商品，以快照字段为准',
    )
    sku = models.ForeignKey(
        'products.Sku', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='order_items', verbose_name='SKU',
    )
    base_product = models.ForeignKey(
        Product, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='base_order_items', verbose_name='基础水种',
        help_text='水票/押金/配送/佣金按基础水种归集；历史订单可为空',
    )
    water_snapshot = models.JSONField(
        default=dict, blank=True, verbose_name='水业务快照',
        help_text='下单时的水业务类型、买赠、有效期、押金等配置快照',
    )
    quantity = models.PositiveIntegerField(default=1, verbose_name='数量', help_text='基本单位数量（库存/过账口径）')
    uom = models.ForeignKey(
        'common_doc.UOM', null=True, blank=True, on_delete=models.PROTECT,
        related_name='order_items', verbose_name='计量单位',
    )
    qty_entered = models.DecimalField(max_digits=12, decimal_places=4, default=0, verbose_name='录入数量')
    qty_converted = models.DecimalField(max_digits=12, decimal_places=4, default=0, verbose_name='折算后数量')
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='单价')
    total_price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='总价')
    sku_code = models.CharField(max_length=100, verbose_name='SKU编码（快照）')
    specs_snapshot = models.JSONField(default=dict, blank=True, verbose_name='规格信息快照')
    product_name = models.CharField(max_length=200, verbose_name='产品名称（快照）')
    product_image = models.CharField(max_length=500, blank=True, default='', verbose_name='商品图片快照')

    class Meta:
        verbose_name = '订单项'
        verbose_name_plural = '订单项'

    def __str__(self):
        return f'{self.quantity}x {self.product_name}'

class OrderLog(models.Model):
    """
    订单操作日志
    """
    order = models.ForeignKey(Order, on_delete=models.CASCADE, verbose_name='订单')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, verbose_name='操作用户')
    action = models.CharField(max_length=50, verbose_name='操作')
    description = models.TextField(verbose_name='描述')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '订单日志'
        verbose_name_plural = '订单日志'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.action} - {self.order.order_number}'


class OrderStatusHistory(models.Model):
    """订单状态变更历史"""
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='status_history', verbose_name='订单')
    from_status = models.CharField(max_length=30, verbose_name='原状态')
    to_status = models.CharField(max_length=30, verbose_name='新状态')
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, verbose_name='操作人')
    reason = models.TextField(blank=True, verbose_name='原因')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='变更时间')

    class Meta:
        verbose_name = '订单状态历史'
        verbose_name_plural = '订单状态历史'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.order.order_number}: {self.from_status} → {self.to_status}'


class OrderAftersale(models.Model):
    """售后申请主表"""
    TYPE_CHOICES = [
        ('only_refund', '仅退款'),
        ('return_refund', '退货退款'),
    ]
    STATUS_CHOICES = [
        ('pending', '待审核'),
        ('waiting_return', '待退货'),
        ('reviewing', '审核中'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
        ('rejected', '已拒绝'),
    ]
    REFUND_METHOD_CHOICES = [
        ('original', '原路退回'),
        ('balance', '退至余额'),
        ('manual', '手动处理'),
    ]

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='aftersales', verbose_name='订单')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, verbose_name='申请人')
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, verbose_name='售后类型')
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='退款金额')
    reason = models.TextField(verbose_name='申请原因')
    images = models.TextField(blank=True, default='[]', verbose_name='凭证图片(JSON)')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    refund_method = models.CharField(max_length=20, choices=REFUND_METHOD_CHOICES, default='original', verbose_name='退款方式')
    refund_method_text = models.CharField(max_length=50, blank=True, default='', verbose_name='退款方式说明')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='申请时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    handled_at = models.DateTimeField(null=True, blank=True, verbose_name='处理时间')
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='handled_aftersales', verbose_name='处理人'
    )

    class Meta:
        verbose_name = '售后申请'
        verbose_name_plural = '售后申请'
        ordering = ['-created_at']

    def __str__(self):
        return f'售后#{self.id} - {self.order.order_number} - {self.get_type_display()}'


class OrderAftersaleStatusHistory(models.Model):
    """售后状态变更历史"""
    aftersale = models.ForeignKey(OrderAftersale, on_delete=models.CASCADE, related_name='status_history', verbose_name='售后申请')
    from_status = models.CharField(max_length=30, verbose_name='原状态')
    to_status = models.CharField(max_length=30, verbose_name='新状态')
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, verbose_name='操作人')
    reason = models.TextField(blank=True, verbose_name='原因')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='变更时间')

    class Meta:
        verbose_name = '售后状态历史'
        verbose_name_plural = '售后状态历史'
        ordering = ['-created_at']

    def __str__(self):
        return f'售后#{self.aftersale.id}: {self.from_status} → {self.to_status}'


class OrderExpress(models.Model):
    """订单发货信息（支持多次发货/多包裹）"""
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='express_list', verbose_name='订单')
    express = models.ForeignKey(
        'express.Express', on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='快递公司'
    )
    tracking_no = models.CharField(max_length=100, verbose_name='快递单号')
    sender_name = models.CharField(max_length=100, blank=True, verbose_name='寄件人')
    sender_phone = models.CharField(max_length=20, blank=True, verbose_name='寄件人电话')
    shipped_at = models.DateTimeField(null=True, blank=True, verbose_name='发货时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '订单发货信息'
        verbose_name_plural = '订单发货信息'

    def __str__(self):
        express_name = self.express.name if self.express else '未知快递'
        return f'{self.order.order_number} - {express_name} {self.tracking_no}'


class OrderTraceSource(models.Model):
    """订单溯源（推广来源/流量来源）"""
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='trace_sources', verbose_name='订单')
    source_type = models.CharField(
        max_length=30,
        choices=[
            ('organic', '自然流量'),
            ('search', '搜索'),
            ('ad', '广告'),
            ('share', '分享'),
            ('coupon', '优惠券'),
            ('affiliate', '推广链接'),
            ('qr_code', '二维码'),
        ],
        default='organic',
        verbose_name='来源类型'
    )
    source_name = models.CharField(max_length=100, blank=True, verbose_name='来源名称')
    campaign_id = models.CharField(max_length=100, blank=True, verbose_name='活动ID')
    utm_source = models.CharField(max_length=100, blank=True, verbose_name='UTM来源')
    utm_medium = models.CharField(max_length=100, blank=True, verbose_name='UTM媒介')
    utm_campaign = models.CharField(max_length=100, blank=True, verbose_name='UTM活动')
    referrer_url = models.URLField(blank=True, verbose_name='来源URL')
    share_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='shared_orders', verbose_name='分享用户'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '订单溯源'
        verbose_name_plural = '订单溯源'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.order.order_number} - {self.get_source_type_display()}'


class PayRequestLog(models.Model):
    """支付请求日志（第三方支付接口请求记录）"""
    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('success', '支付成功'),
        ('failed', '支付失败'),
        ('cancelled', '已取消'),
        ('timeout', '超时'),
    ]
    METHOD_CHOICES = [
        ('wechat', '微信支付'),
        ('alipay', '支付宝'),
        ('balance', '余额'),
        ('unionpay', '银联'),
    ]

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='pay_requests', verbose_name='订单')
    payment = models.ForeignKey(Payment, on_delete=models.SET_NULL, null=True, blank=True, related_name='request_logs', verbose_name='支付记录')
    request_id = models.CharField(max_length=100, unique=True, verbose_name='请求流水号')
    payment_method = models.CharField(max_length=20, choices=METHOD_CHOICES, verbose_name='支付方式')
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='请求金额')
    request_data = models.JSONField(default=dict, blank=True, verbose_name='请求参数')
    response_data = models.JSONField(default=dict, blank=True, verbose_name='响应数据')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    error_msg = models.TextField(blank=True, verbose_name='错误信息')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='请求时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '支付请求日志'
        verbose_name_plural = '支付请求日志'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['order', '-created_at']),
            models.Index(fields=['request_id']),
        ]

    def __str__(self):
        return f'{self.order.order_number} - {self.get_payment_method_display()} - {self.get_status_display()}'


# P5 models
from orders.models_p5 import *  # noqa: F401,F403