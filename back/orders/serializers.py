from rest_framework import serializers
from django.contrib.auth.models import User
from products.serializers import ProductSerializer
from merchants.serializers import MerchantListSerializer
from .models import Order, OrderItem, OrderLog, Payment, Refund


# 兼容旧接口的 OrderSerializer
class OrderSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())

    class Meta:
        model = Order
        fields = [
            'id', 'order_number', 'user', 'status', 'order_type',
            'total_amount', 'discount_amount', 'final_amount',
            'payment_method', 'shipping_address', 'billing_address',
            'notes', 'created_at', 'updated_at'
        ]
        read_only_fields = ['order_number', 'created_at', 'updated_at']


class OrderItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            'id', 'order', 'product', 'quantity', 'unit_price',
            'total_price', 'sku', 'product_name'
        ]
        read_only_fields = ['created_at', 'updated_at']


class OrderLogSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False)

    class Meta:
        model = OrderLog
        fields = ['id', 'order', 'user', 'action', 'description', 'created_at']
        read_only_fields = ['created_at']


class OrderItemCreateSerializer(serializers.Serializer):
    """订单项创建（仅用于 OrderCreateSerializer，价格由后端自动计算）"""
    product_id = serializers.IntegerField()
    sku_id = serializers.IntegerField(required=False, allow_null=True)
    quantity = serializers.IntegerField(min_value=1, default=1, required=False)
    # 以下字段后端自动计算，前端传入将被忽略
    unit_price = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True)
    total_price = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True)
    sku = serializers.CharField(required=False, allow_blank=True)
    product_name = serializers.CharField(required=False, allow_blank=True)


class OrderItemListSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)

    class Meta:
        model = OrderItem
        fields = ['id', 'product', 'quantity', 'unit_price', 'total_price', 'sku', 'product_name']


class OrderListSerializer(serializers.ModelSerializer):
    merchant_name = serializers.CharField(source='merchant.name', read_only=True)
    items_count = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            'id', 'order_number', 'merchant', 'merchant_name', 'status', 'order_type',
            'total_amount', 'final_amount', 'order_source',
            'items_count', 'created_at',
        ]

    def get_items_count(self, obj):
        return obj.items.count()


class OrderDetailSerializer(serializers.ModelSerializer):
    merchant = MerchantListSerializer(read_only=True)
    items = OrderItemListSerializer(many=True, read_only=True)
    payments = serializers.SerializerMethodField()
    refunds = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = '__all__'

    def get_payments(self, obj):
        return [{'id': p.id, 'amount': str(p.amount), 'method': p.get_payment_method_display(),
                 'status': p.get_status_display(), 'paid_at': p.paid_at}
                for p in obj.payments.all()]

    def get_refunds(self, obj):
        return [{'id': r.id, 'amount': str(r.amount), 'reason': r.reason,
                 'status': r.get_status_display(), 'created_at': r.created_at}
                for r in obj.refunds.all()]


class OrderCreateSerializer(serializers.ModelSerializer):
    """创建订单（C端用户下单）"""
    items = OrderItemCreateSerializer(write_only=True, many=True)
    city = serializers.CharField(write_only=True, required=False, default='')
    coupon_user_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = Order
        fields = [
            'order_type', 'payment_method', 'shipping_address', 'billing_address',
            'notes', 'items', 'city', 'coupon_user_id',
            'appointment_time', 'service_address', 'latitude', 'longitude',
        ]

    def validate_items(self, items_data):
        """验证订单项：检查商品/规格存在性、状态、可用库存（SKU 口径）"""
        from products.models import Product, Sku
        from warehouse.services import available_stock
        validated_items = []
        errors = []

        for idx, item in enumerate(items_data):
            product_id = item.get('product_id')
            sku_id = item.get('sku_id')
            quantity = item.get('quantity', 1)

            if quantity <= 0:
                errors.append(f'第{idx+1}项商品数量必须大于0')
                continue

            try:
                product = Product.objects.select_related('featured_image').prefetch_related(
                    'categories', 'tags'
                ).get(pk=product_id)
            except Product.DoesNotExist:
                errors.append(f'商品ID {product_id} 不存在')
                continue

            # 检查商品状态
            if product.status != 'published':
                errors.append(f'商品「{product.title}」已下架')
                continue

            # 解析 SKU：显式指定或回退默认 SKU（无规格商品）
            sku = None
            if sku_id:
                sku = Sku.objects.filter(pk=sku_id, product=product).first()
                if sku is None:
                    errors.append(f'第{idx+1}项商品规格不存在')
                    continue
            elif not product.has_specs:
                sku = product.skus.filter(is_active=True).order_by('id').first()
            if sku is None:
                errors.append(f'商品「{product.title}」请选择规格')
                continue
            if not sku.is_active:
                errors.append(f'商品「{product.title}」规格已停用')
                continue

            # 检查可用库存（全部仓库汇总）
            avail = available_stock(sku)
            if avail < quantity:
                errors.append(f'商品「{product.title}」库存不足（可用: {avail}）')
                continue

            validated_items.append({
                'product': product,
                'sku': sku,
                'quantity': quantity,
                'product_id': product_id,
            })

        if errors:
            raise serializers.ValidationError(errors)

        return validated_items

    def create(self, validated_data):
        from django.db import transaction
        from core.services import next_number
        from warehouse.models import Warehouse, WarehouseGoods
        from orders.models import GoodsInventoryLog

        items_data = validated_data.pop('items')
        coupon_user_id = validated_data.pop('coupon_user_id', None)
        validated_data.pop('city', None)
        user = self.context['request'].user

        # 使用 validate_items 返回的已验证数据
        validated_items = items_data

        # 生成订单号（D20 统一编号）
        order_number = next_number('sale_order')

        # 计算总金额（SKU 口径价格）
        total_amount = 0
        item_details = []
        for item in validated_items:
            sku = item['sku']
            quantity = item['quantity']
            unit_price = float(sku.price)
            item_total = unit_price * quantity
            total_amount += item_total
            item_details.append({
                'product': item['product'],
                'sku': sku,
                'quantity': quantity,
                'unit_price': unit_price,
                'total_price': item_total,
            })

        # 计算优惠券折扣
        discount_amount = 0
        if coupon_user_id:
            try:
                from coupon.models import CouponUser
                cu = CouponUser.objects.get(id=coupon_user_id, user=user, status='unused')
                coupon = cu.coupon
                # 检查优惠券是否可用
                if coupon.min_order_amount > 0 and total_amount < float(coupon.min_order_amount):
                    pass  # 不满足使用条件，忽略优惠券
                else:
                    if coupon.type == 'discount':
                        discount_amount = float(coupon.value)
                    elif coupon.type == 'percentage':
                        discount_amount = total_amount * float(coupon.value)
                        if coupon.max_discount and discount_amount > float(coupon.max_discount):
                            discount_amount = float(coupon.max_discount)
                    discount_amount = round(discount_amount, 2)
            except (CouponUser.DoesNotExist, Exception):
                pass

        final_amount = round(total_amount - discount_amount, 2)

        # 确定商户
        merchant = None
        if item_details:
            merchant = item_details[0]['product'].merchant

        # 创建订单
        with transaction.atomic():
            order = Order.objects.create(
                user=user,
                merchant=merchant,
                order_number=order_number,
                total_amount=total_amount,
                discount_amount=discount_amount,
                final_amount=final_amount,
                **validated_data
            )

            # 创建订单项 & 扣减默认仓库存（库存流水在 P1-3 接 StockMovement 后重构）
            warehouse = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
            for detail in item_details:
                product = detail['product']
                sku = detail['sku']
                OrderItem.objects.create(
                    order=order,
                    product=product,
                    product_name=product.title,
                    sku=sku.code,
                    quantity=detail['quantity'],
                    unit_price=detail['unit_price'],
                    total_price=detail['total_price'],
                )
                if warehouse:
                    wg, _ = WarehouseGoods.objects.get_or_create(
                        warehouse=warehouse, product=product, sku=sku,
                    )
                    before = wg.quantity
                    after = max(0, before - detail['quantity'])
                    wg.quantity = after
                    wg.save(update_fields=['quantity', 'updated_at'])

                    GoodsInventoryLog.objects.create(
                        product=product,
                        sku=sku,
                        warehouse=warehouse,
                        change_type='sale',
                        change_quantity=-detail['quantity'],
                        before_quantity=before,
                        after_quantity=after,
                        reason=f'订单 {order_number}',
                        order=order,
                    )

        # 更新商户订单数
        if merchant:
            merchant.order_count = Order.objects.filter(merchant=merchant).count()
            merchant.save(update_fields=['order_count'])

        return order


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = '__all__'
        read_only_fields = ['status', 'paid_at', 'transaction_id']


class PaymentCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ['order', 'amount', 'payment_method']

    def create(self, validated_data):
        validated_data['status'] = 'success'
        from django.utils import timezone
        validated_data['paid_at'] = timezone.now()
        # 更新订单状态
        order = validated_data['order']
        if order.status == 'pending':
            order.status = 'confirmed'
            order.save(update_fields=['status'])
        return super().create(validated_data)


class RefundListSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source='order.order_number', read_only=True)
    merchant_name = serializers.CharField(source='merchant.name', read_only=True)

    class Meta:
        model = Refund
        fields = [
            'id', 'order', 'order_number', 'merchant', 'merchant_name',
            'amount', 'reason', 'status', 'created_at', 'handled_at',
        ]


class RefundDetailSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source='order.order_number', read_only=True)
    merchant_name = serializers.CharField(source='merchant.name', read_only=True)
    handled_by_name = serializers.CharField(source='handled_by.username', read_only=True)

    class Meta:
        model = Refund
        fields = '__all__'


class RefundCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Refund
        fields = ['order', 'amount', 'reason']

    def create(self, validated_data):
        order = validated_data['order']
        validated_data['merchant'] = order.merchant
        return super().create(validated_data)
