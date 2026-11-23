from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class DeliveryStatus:
    PENDING = 0
    ASSIGNED = 1
    DELIVERING = 2
    DELIVERED = 3
    VERIFIED = 4
    CANCELLED = 5

    CHOICES = [
        (PENDING, '待分配'),
        (ASSIGNED, '待配送'),
        (DELIVERING, '配送中'),
        (DELIVERED, '已送达'),
        (VERIFIED, '已核销'),
        (CANCELLED, '已取消'),
    ]
    TERMINAL = {VERIFIED, CANCELLED}


class DeliveryType:
    PICKUP = 1
    HOME = 2
    CHOICES = [(PICKUP, '自提'), (HOME, '配送上门')]


class DeliveryPayType:
    ONLINE = 1
    CASH_ON_DELIVERY = 2
    CHOICES = [(ONLINE, '在线支付'), (CASH_ON_DELIVERY, '货到付款')]


class AssignType:
    STORE_MAN = 1
    VEHICLE = 2
    CHOICES = [(STORE_MAN, '门店配送员'), (VEHICLE, '车辆')]


class VerifyType:
    PICKUP = 1
    DELIVERY = 2
    CHOICES = [(PICKUP, '网点自提'), (DELIVERY, '上门配送')]


class LogisticsCompany(models.Model):
    """物流公司/车队（登录账号与车队主体合一，沿用旧系统）。"""
    company_name = models.CharField(max_length=100, verbose_name='公司/车队名称')
    contact_name = models.CharField(max_length=50, blank=True, default='', verbose_name='联系人')
    phone = models.CharField(max_length=20, unique=True, verbose_name='登录手机号')
    password_hash = models.CharField(max_length=255, blank=True, default='', verbose_name='密码哈希')
    token = models.CharField(max_length=128, blank=True, default='', verbose_name='登录token')
    status = models.BooleanField(default=True, verbose_name='是否启用')
    vehicle_count = models.PositiveIntegerField(default=0, verbose_name='车辆数')
    address = models.CharField(max_length=255, blank=True, default='', verbose_name='地址')
    store = models.ForeignKey(
        'store.Store', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='logistics_companies', verbose_name='关联移动门店',
        help_text='0/空表示仅做干线运输，不承担门店移动仓职能',
    )
    division_uid = models.PositiveIntegerField(default=0, verbose_name='归属事业部UID')
    division_level = models.PositiveIntegerField(default=0, verbose_name='归属事业部层级')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '物流公司/车队'
        verbose_name_plural = '物流公司/车队'
        ordering = ['id']

    def __str__(self):
        return self.company_name


class DeliveryMan(models.Model):
    """配送员档案。登录身份优先绑定 User；旧密码/token 留作迁移。"""
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_delivery_profile', verbose_name='系统账号',
    )
    store = models.ForeignKey(
        'store.Store', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_delivery_men', verbose_name='所属门店',
    )
    name = models.CharField(max_length=50, verbose_name='姓名')
    phone = models.CharField(max_length=20, verbose_name='手机号')
    password_hash = models.CharField(max_length=64, blank=True, default='', verbose_name='旧登录密码')
    token = models.CharField(max_length=64, blank=True, default='', verbose_name='旧登录token')
    login_time = models.PositiveIntegerField(default=0, verbose_name='最后登录时间')
    gender = models.PositiveSmallIntegerField(default=0, choices=[(0, '未填'), (1, '男'), (2, '女')], verbose_name='性别')
    age = models.PositiveIntegerField(default=0, verbose_name='年龄')
    id_card = models.CharField(max_length=18, blank=True, default='', verbose_name='身份证号')
    id_card_birth = models.DateField(null=True, blank=True, verbose_name='出生日期')
    status = models.BooleanField(default=True, verbose_name='在职')
    total_deliveries = models.PositiveIntegerField(default=0, verbose_name='累计配送单数')
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '配送员'
        verbose_name_plural = '配送员'
        ordering = ['-status', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['store', 'phone'], name='uk_water_delivery_man_store_phone',
            ),
        ]
        indexes = [models.Index(fields=['store', 'status'])]

    def __str__(self):
        return f'{self.name}({self.phone})'


class Vehicle(models.Model):
    """车辆/移动仓。门店库存之外的一层可移动库存与派单围栏。"""
    company = models.ForeignKey(
        LogisticsCompany, on_delete=models.CASCADE,
        related_name='vehicles', verbose_name='所属车队',
    )
    store = models.ForeignKey(
        'store.Store', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='vehicles', verbose_name='关联移动门店',
    )
    plate_no = models.CharField(max_length=20, verbose_name='车牌号')
    current_driver = models.ForeignKey(
        DeliveryMan, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='current_vehicles', verbose_name='当前司机',
    )
    vehicle_name = models.CharField(max_length=50, blank=True, default='', verbose_name='车辆备注名')
    vehicle_delivery_fee = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal('2.00'), verbose_name='配送费(元/桶)',
    )
    vehicle_subsidy = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal('0.50'), verbose_name='车补贴(元/桶)',
    )
    vehicle_pickup_fee = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal('1.00'), verbose_name='拉水/代送费(元/桶)',
    )
    status = models.BooleanField(default=True, verbose_name='在岗')
    fence_enabled = models.BooleanField(default=True, verbose_name='围栏派单')
    fence_radius = models.PositiveIntegerField(default=2000, verbose_name='围栏半径(米)')
    fence_latitude = models.DecimalField(max_digits=10, decimal_places=7, default=0, verbose_name='围栏中心纬度')
    fence_longitude = models.DecimalField(max_digits=10, decimal_places=7, default=0, verbose_name='围栏中心经度')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '车辆（移动仓）'
        verbose_name_plural = '车辆（移动仓）'
        ordering = ['id']
        constraints = [
            models.UniqueConstraint(fields=['company', 'plate_no'], name='uk_vehicle_company_plate'),
        ]
        indexes = [models.Index(fields=['store', 'status'])]

    def __str__(self):
        return f'{self.plate_no} {self.vehicle_name}'.strip()


class DeliveryOrder(models.Model):
    """配送单：状态与费用口径对齐旧 water_delivery_order。"""
    order_sn = models.CharField(max_length=32, unique=True, verbose_name='配送单号')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='water_delivery_orders', verbose_name='用户',
    )
    order = models.ForeignKey(
        'orders.Order', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_deliveries', verbose_name='商城订单',
    )
    store = models.ForeignKey(
        'store.Store', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_delivery_orders', verbose_name='负责网点',
    )
    region = models.ForeignKey(
        'regions.Region', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_delivery_orders', verbose_name='地区快照',
    )
    transfer_from_store = models.ForeignKey(
        'store.Store', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='transferred_out_delivery_orders', verbose_name='转移来源门店',
    )
    transfer_time = models.DateTimeField(null=True, blank=True, verbose_name='转移时间')

    delivery_man = models.ForeignKey(
        DeliveryMan, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='delivery_orders', verbose_name='配送员',
    )
    assign_type = models.PositiveSmallIntegerField(
        choices=AssignType.CHOICES, default=AssignType.STORE_MAN, verbose_name='派单方式',
    )
    vehicle = models.ForeignKey(
        Vehicle, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='delivery_orders', verbose_name='配送车辆',
    )
    assign_source = models.PositiveSmallIntegerField(
        default=0, choices=[(0, '人工/默认'), (1, '围栏自动')], verbose_name='派单来源',
    )

    address_id = models.PositiveIntegerField(default=0, verbose_name='地址ID')
    address_name = models.CharField(max_length=64, blank=True, default='', verbose_name='收货人')
    address_phone = models.CharField(max_length=20, blank=True, default='', verbose_name='收货电话')
    province = models.CharField(max_length=32, blank=True, default='', verbose_name='省')
    city = models.CharField(max_length=32, blank=True, default='', verbose_name='市')
    district = models.CharField(max_length=32, blank=True, default='', verbose_name='区')
    address_detail = models.CharField(max_length=255, blank=True, default='', verbose_name='详细地址')
    lat = models.DecimalField(max_digits=10, decimal_places=6, default=0, verbose_name='纬度')
    lng = models.DecimalField(max_digits=10, decimal_places=6, default=0, verbose_name='经度')
    distance = models.DecimalField(max_digits=8, decimal_places=2, default=0, verbose_name='配送距离(公里)')
    delivery_time = models.CharField(max_length=32, blank=True, default='', verbose_name='用户选择时间')

    total_buckets = models.PositiveIntegerField(default=0, verbose_name='配送桶数')
    prepaid_deduct_buckets = models.PositiveIntegerField(default=0, verbose_name='预付配送资格覆盖桶数')
    delivery_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='配送费')
    delivery_type = models.PositiveSmallIntegerField(
        choices=DeliveryType.CHOICES, default=DeliveryType.HOME, verbose_name='配送类型',
    )
    pickup_code = models.CharField(max_length=16, blank=True, default='', db_index=True, verbose_name='自提核销码')
    pay_type = models.PositiveSmallIntegerField(
        choices=DeliveryPayType.CHOICES, default=DeliveryPayType.ONLINE, verbose_name='支付方式',
    )
    delivery_service_count = models.PositiveIntegerField(default=0, verbose_name='配送服务份数')

    status = models.PositiveSmallIntegerField(
        choices=DeliveryStatus.CHOICES, default=DeliveryStatus.PENDING, verbose_name='状态',
    )
    unfreeze_status = models.PositiveSmallIntegerField(default=0, verbose_name='解冻状态')
    stock_deducted = models.BooleanField(default=False, verbose_name='满桶库存已预扣')

    verify_time = models.DateTimeField(null=True, blank=True, verbose_name='核销时间')
    gps_lat = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True, verbose_name='送达GPS纬度')
    gps_lng = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True, verbose_name='送达GPS经度')
    proof_photo = models.JSONField(default=list, blank=True, verbose_name='送达照片')
    is_location_abnormal = models.BooleanField(default=False, verbose_name='GPS距离异常')
    sms_sent = models.BooleanField(default=False, verbose_name='短信已发送')
    accept_time = models.DateTimeField(null=True, blank=True, verbose_name='接单时间')
    deliver_time = models.DateTimeField(null=True, blank=True, verbose_name='送达时间')
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')

    deposit_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='循环桶押金')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='订单总金额')
    is_ad_exchange = models.BooleanField(default=False, verbose_name='广告积分兑换单')
    is_salesman_gift = models.BooleanField(default=False, verbose_name='业务员赠品单')

    product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_delivery_orders', verbose_name='商品',
    )
    product_name = models.CharField(max_length=255, blank=True, default='', verbose_name='商品名称快照')
    product_sku = models.CharField(max_length=255, blank=True, default='', verbose_name='规格快照')
    floor_fee = models.DecimalField(max_digits=8, decimal_places=2, default=0, verbose_name='楼层配送费')
    has_elevator = models.BooleanField(default=True, verbose_name='有电梯')
    floor = models.PositiveSmallIntegerField(default=1, verbose_name='楼层')
    douyin_order_id = models.CharField(max_length=64, blank=True, default='', db_index=True, verbose_name='抖音小时达订单号')

    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '配送单'
        verbose_name_plural = '配送单'
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['store', 'status']),
            models.Index(fields=['delivery_man', 'status']),
            models.Index(fields=['region', 'created_at']),
        ]

    def __str__(self):
        return f'{self.order_sn} {self.get_status_display()}'


class DeliveryOrderMan(models.Model):
    """配送单-配送员关联（一单可多配送员，组长标记）。"""
    order = models.ForeignKey(
        DeliveryOrder, on_delete=models.CASCADE,
        related_name='assigned_men', verbose_name='配送单',
    )
    delivery_man = models.ForeignKey(
        DeliveryMan, on_delete=models.CASCADE,
        related_name='order_assignments', verbose_name='配送员',
    )
    is_leader = models.BooleanField(default=False, verbose_name='是否组长')
    assign_time = models.DateTimeField(default=timezone.now, verbose_name='分配时间')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '配送单-配送员'
        verbose_name_plural = '配送单-配送员'
        ordering = ['-is_leader', 'id']
        constraints = [
            models.UniqueConstraint(fields=['order', 'delivery_man'], name='uk_delivery_order_man'),
        ]

    def __str__(self):
        return f'{self.order.order_sn} - {self.delivery_man.name}'


class TicketVerify(models.Model):
    """水票核销记录：自提与上门共用，是水票扣减的幂等凭据。"""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='water_ticket_verifies', verbose_name='用户',
    )
    ticket_account = models.ForeignKey(
        'water.TicketAccount', on_delete=models.PROTECT,
        related_name='delivery_verifies', verbose_name='水票账户',
    )
    verify_type = models.PositiveSmallIntegerField(
        choices=VerifyType.CHOICES, default=VerifyType.DELIVERY, verbose_name='核销类型',
    )
    store = models.ForeignKey(
        'store.Store', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_ticket_verifies', verbose_name='网点',
    )
    delivery_order = models.OneToOneField(
        DeliveryOrder, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='verify_record', verbose_name='配送单',
    )
    verify_buckets = models.PositiveIntegerField(default=0, verbose_name='核销桶数')
    verify_code = models.CharField(max_length=32, blank=True, default='', verbose_name='核销码')
    qr_code = models.CharField(max_length=255, blank=True, default='', verbose_name='核销二维码')
    verify_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_ticket_verifications', verbose_name='核销人',
    )
    verify_time = models.DateTimeField(default=timezone.now, verbose_name='核销时间')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '水票核销记录'
        verbose_name_plural = '水票核销记录'
        ordering = ['-verify_time', '-id']
        indexes = [
            models.Index(fields=['user', 'verify_time']),
            models.Index(fields=['store', 'verify_time']),
            models.Index(fields=['verify_code']),
        ]

    def __str__(self):
        return f'{self.user_id} 核销 {self.verify_buckets} 桶'


class DeliveryFloorFee(models.Model):
    """楼层费补收：配送完成后按实际楼层/电梯情况补差。"""
    class Status:
        PENDING = 0
        PAID = 1
        VOID = 2
        CHOICES = [(PENDING, '待支付'), (PAID, '已支付'), (VOID, '已作废')]

    delivery = models.ForeignKey(
        DeliveryOrder, on_delete=models.CASCADE,
        related_name='floor_fees', verbose_name='配送单',
    )
    delivery_order_sn = models.CharField(max_length=32, blank=True, default='', verbose_name='配送单号快照')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='water_floor_fees', verbose_name='客户',
    )
    store = models.ForeignKey(
        'store.Store', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_floor_fees', verbose_name='收款门店',
    )
    product = models.ForeignKey(
        'products.Product', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='water_floor_fees', verbose_name='计费商品',
    )
    floor = models.PositiveSmallIntegerField(default=0, verbose_name='实际楼层')
    has_elevator = models.BooleanField(default=False, verbose_name='有电梯')
    unit_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='单桶楼层费')
    buckets = models.PositiveIntegerField(default=0, verbose_name='计费桶数')
    fee_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='补收金额')
    status = models.PositiveSmallIntegerField(choices=Status.CHOICES, default=Status.PENDING, verbose_name='状态')
    pay_order_id = models.CharField(max_length=32, blank=True, default='', db_index=True, verbose_name='支付载体单号')
    pay_time = models.DateTimeField(null=True, blank=True, verbose_name='支付时间')
    delivery_man = models.ForeignKey(
        DeliveryMan, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='floor_fees', verbose_name='发起配送员',
    )
    remark = models.CharField(max_length=255, blank=True, default='楼层费补收', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '楼层费补收'
        verbose_name_plural = '楼层费补收'
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['status', 'created_at'])]

    def __str__(self):
        return f'{self.delivery_order_sn} 楼层费 {self.fee_amount}'


class VehicleInventory(models.Model):
    """车辆库存（移动仓）。product_key=0 表示空桶聚合行。"""
    vehicle = models.ForeignKey(
        Vehicle, on_delete=models.CASCADE,
        related_name='inventories', verbose_name='车辆',
    )
    product_key = models.PositiveIntegerField(default=0, verbose_name='商品ID（0=空桶行）')
    product_name = models.CharField(max_length=255, blank=True, default='', verbose_name='商品名称快照')
    current_stock = models.PositiveIntegerField(default=0, verbose_name='当前满桶库存')
    total_in = models.PositiveIntegerField(default=0, verbose_name='累计入库')
    total_out = models.PositiveIntegerField(default=0, verbose_name='累计出库')
    empty_current = models.PositiveIntegerField(default=0, verbose_name='当前空桶数')
    empty_total_in = models.PositiveIntegerField(default=0, verbose_name='累计空桶回收')
    empty_total_out = models.PositiveIntegerField(default=0, verbose_name='累计空桶移交')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '车辆库存'
        verbose_name_plural = '车辆库存'
        ordering = ['vehicle', 'product_key']
        constraints = [
            models.UniqueConstraint(fields=['vehicle', 'product_key'], name='uk_vehicle_product'),
        ]

    def __str__(self):
        return f'{self.vehicle.plate_no}/{self.product_key}={self.current_stock}'


class VehicleBucketReturn(models.Model):
    """车辆空桶移交单：司机提交，水厂确认。"""
    class Status:
        SUBMITTED = 0
        CONFIRMED = 1
        REJECTED = 2
        CHOICES = [(SUBMITTED, '司机已提交待水厂确认'), (CONFIRMED, '水厂已确认'), (REJECTED, '已驳回')]

    vehicle = models.ForeignKey(
        Vehicle, on_delete=models.PROTECT,
        related_name='bucket_returns', verbose_name='车辆',
    )
    company = models.ForeignKey(
        LogisticsCompany, on_delete=models.PROTECT,
        related_name='bucket_returns', verbose_name='车队',
    )
    store = models.ForeignKey(
        'store.Store', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='vehicle_bucket_returns', verbose_name='移动门店',
    )
    factory_id = models.PositiveIntegerField(default=0, verbose_name='接收水厂ID')
    quantity = models.PositiveIntegerField(default=0, verbose_name='移交空桶数')
    status = models.PositiveSmallIntegerField(choices=Status.CHOICES, default=Status.SUBMITTED, verbose_name='状态')
    submit_time = models.DateTimeField(default=timezone.now, verbose_name='提交时间')
    confirm_time = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '车辆空桶移交单'
        verbose_name_plural = '车辆空桶移交单'
        ordering = ['-submit_time', '-id']
        indexes = [models.Index(fields=['vehicle', 'status'])]

    def __str__(self):
        return f'{self.vehicle.plate_no} 移交 {self.quantity} 空桶'


class VehicleIncomeLog(models.Model):
    """车辆收入台账：配送费/车补贴/拉水费，按日结维度。"""
    class IncomeType:
        DELIVERY = 1
        SUBSIDY = 2
        PICKUP = 3
        CHOICES = [(DELIVERY, '配送费'), (SUBSIDY, '车补贴'), (PICKUP, '拉水/代送费')]

    vehicle = models.ForeignKey(
        Vehicle, on_delete=models.CASCADE,
        related_name='income_logs', verbose_name='车辆',
    )
    company = models.ForeignKey(
        LogisticsCompany, on_delete=models.PROTECT,
        related_name='vehicle_income_logs', verbose_name='车队',
    )
    income_type = models.PositiveSmallIntegerField(choices=IncomeType.CHOICES, verbose_name='收入类型')
    ref_type = models.CharField(max_length=20, blank=True, default='', verbose_name='来源单类型')
    ref_id = models.PositiveIntegerField(default=0, verbose_name='来源单ID')
    quantity = models.IntegerField(default=0, verbose_name='桶数')
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='单价')
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='金额')
    income_date = models.DateField(default=timezone.localdate, verbose_name='记账日期')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '车辆收入台账'
        verbose_name_plural = '车辆收入台账'
        ordering = ['-income_date', '-id']
        indexes = [
            models.Index(fields=['vehicle', 'income_date']),
            models.Index(fields=['company', 'income_date']),
            models.Index(fields=['ref_type', 'ref_id']),
        ]

    def __str__(self):
        return f'{self.vehicle.plate_no} {self.get_income_type_display()} {self.amount}'


class VehicleLocation(models.Model):
    """车辆实时位置（每车一行）。"""
    vehicle = models.OneToOneField(
        Vehicle, on_delete=models.CASCADE,
        primary_key=True, related_name='location', verbose_name='车辆',
    )
    driver = models.ForeignKey(
        DeliveryMan, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='current_location', verbose_name='司机',
    )
    latitude = models.DecimalField(max_digits=10, decimal_places=7, default=0, verbose_name='纬度')
    longitude = models.DecimalField(max_digits=10, decimal_places=7, default=0, verbose_name='经度')
    speed = models.DecimalField(max_digits=6, decimal_places=2, default=0, verbose_name='速度')
    direction = models.DecimalField(max_digits=5, decimal_places=2, default=0, verbose_name='方向')
    record_time = models.DateTimeField(default=timezone.now, verbose_name='上报时间')

    class Meta:
        verbose_name = '车辆实时位置'
        verbose_name_plural = '车辆实时位置'

    def __str__(self):
        return f'{self.vehicle.plate_no} @ {self.record_time}'


class VehicleRoutePoint(models.Model):
    """车辆 GPS 轨迹点。"""
    vehicle = models.ForeignKey(
        Vehicle, on_delete=models.CASCADE,
        related_name='route_points', verbose_name='车辆',
    )
    driver = models.ForeignKey(
        DeliveryMan, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='route_points', verbose_name='司机',
    )
    latitude = models.DecimalField(max_digits=10, decimal_places=7, verbose_name='纬度')
    longitude = models.DecimalField(max_digits=10, decimal_places=7, verbose_name='经度')
    speed = models.DecimalField(max_digits=6, decimal_places=2, default=0, verbose_name='速度')
    direction = models.DecimalField(max_digits=5, decimal_places=2, default=0, verbose_name='方向')
    record_time = models.DateTimeField(default=timezone.now, verbose_name='记录时间')

    class Meta:
        verbose_name = '车辆GPS轨迹点'
        verbose_name_plural = '车辆GPS轨迹点'
        ordering = ['-record_time']
        indexes = [models.Index(fields=['vehicle', 'record_time'])]

    def __str__(self):
        return f'{self.vehicle.plate_no} @ {self.record_time}'