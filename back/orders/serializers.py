from rest_framework import serializers
from django.contrib.auth.models import User
from products.serializers import ProductSerializer
from merchants.serializers import MerchantListSerializer
from .models import Channel, Order, OrderContract, OrderItem, OrderLog, Payment, Refund


class ChannelSerializer(serializers.ModelSerializer):
    class Meta:
        model = Channel
        fields = ['id', 'code', 'name', 'is_active', 'sort_order', 'remark']


class OrderUserBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'is_active']


# 兼容旧接口的 OrderSerializer
class OrderSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False, allow_null=True)

    class Meta:
        model = Order
        fields = [
            'id', 'order_number', 'user', 'channel', 'status', 'order_type',
            'total_amount', 'discount_amount', 'delivery_fee', 'deposit_amount', 'final_amount',
            'payment_method', 'notes', 'created_at', 'updated_at'
        ]
        read_only_fields = ['order_number', 'created_at', 'updated_at']


class OrderItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    sku_code = serializers.CharField(read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            'id', 'order', 'product', 'sku', 'sku_code', 'specs_snapshot',
            'quantity', 'unit_price', 'total_price', 'product_name', 'product_image'
        ]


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
    base_product = ProductSerializer(read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            'id', 'product', 'base_product', 'sku', 'sku_code', 'specs_snapshot',
            'water_snapshot', 'quantity', 'unit_price', 'total_price',
            'product_name', 'product_image'
        ]


class OrderListSerializer(serializers.ModelSerializer):
    user = OrderUserBriefSerializer(read_only=True)
    merchant_name = serializers.CharField(source='merchant.name', read_only=True)
    channel_code = serializers.CharField(source='channel.code', read_only=True)
    channel_name = serializers.CharField(source='channel.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    parent_order_id = serializers.IntegerField(read_only=True)
    items_count = serializers.SerializerMethodField()
    is_sub_order = serializers.SerializerMethodField()
    sub_orders_count = serializers.SerializerMethodField()
    receiver_name = serializers.SerializerMethodField()
    receiver_phone = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            'id', 'order_number', 'user', 'merchant', 'merchant_name',
            'parent_order_id', 'is_sub_order', 'sub_orders_count',
            'channel_code', 'channel_name', 'status', 'status_display', 'order_type',
            'total_amount', 'delivery_fee', 'deposit_amount', 'final_amount',
            'items_count', 'receiver_name', 'receiver_phone', 'created_at',
        ]

    def get_items_count(self, obj):
        subs = obj.sub_orders.all()
        if subs:
            return sum(len(sub.items.all()) for sub in subs)
        return obj.items.count()

    def get_receiver_name(self, obj):
        mall = getattr(obj, 'mall', None)
        return mall.receiver_name if mall else ''

    def get_receiver_phone(self, obj):
        mall = getattr(obj, 'mall', None)
        return mall.receiver_phone if mall else ''

    def get_is_sub_order(self, obj):
        return obj.parent_order_id is not None

    def get_sub_orders_count(self, obj):
        return len(obj.sub_orders.all())


class OrderDetailSerializer(serializers.ModelSerializer):
    merchant = MerchantListSerializer(read_only=True)
    channel_code = serializers.CharField(source='channel.code', read_only=True)
    channel_name = serializers.CharField(source='channel.name', read_only=True)
    parent_order_id = serializers.IntegerField(read_only=True)
    items = serializers.SerializerMethodField()
    sub_orders = serializers.SerializerMethodField()
    payments = serializers.SerializerMethodField()
    refunds = serializers.SerializerMethodField()
    contract = serializers.SerializerMethodField()
    receiver = serializers.SerializerMethodField()
    shipping_address = serializers.SerializerMethodField()
    store = serializers.SerializerMethodField()
    review = serializers.SerializerMethodField()
    aftersale = serializers.SerializerMethodField()
    water_detail = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            'id', 'order_number', 'user', 'merchant', 'parent_order_id',
            'channel_code', 'channel_name',
            'status', 'order_type',
            'total_amount', 'discount_amount', 'delivery_fee', 'deposit_amount', 'final_amount',
            'payment_method', 'notes', 'merchant_remark',
            'appointment_time', 'service_address', 'latitude', 'longitude', 'distance',
            'receiver', 'shipping_address', 'store',
            'items', 'sub_orders', 'payments', 'refunds', 'contract',
            'review', 'aftersale', 'water_detail',
            'created_at', 'updated_at',
        ]

    def get_water_detail(self, obj):
        detail = getattr(obj, 'water_detail', None)
        if detail is None:
            return None
        return {
            'delivery_type': detail.delivery_type,
            'delivery_type_display': detail.get_delivery_type_display(),
            'total_buckets': detail.total_buckets,
            'prepaid_buckets': detail.prepaid_buckets,
            'deposit_count': detail.deposit_count,
            'deposit_amount': str(detail.deposit_amount),
            'delivery_fee': str(detail.delivery_fee),
            'store_id': detail.store_id,
            'store_name': detail.store.name if detail.store else '',
            'delivery_order_id': detail.delivery_order_id,
            'delivery_status': (
                detail.delivery_order.status if detail.delivery_order else None
            ),
        }

    def get_items(self, obj):
        """拆单主单无自有商品：聚合子单商品供既有前端零改动渲染。"""
        subs = sorted(obj.sub_orders.all(), key=lambda s: s.id)
        if subs:
            items = [item for sub in subs for item in sorted(sub.items.all(), key=lambda i: i.id)]
        else:
            items = obj.items.order_by('id')
        return OrderItemListSerializer(items, many=True).data

    def get_sub_orders(self, obj):
        return [
            {
                'id': sub.id,
                'order_number': sub.order_number,
                'merchant_id': sub.merchant_id,
                'merchant_name': sub.merchant.name if sub.merchant else '自营',
                'status': sub.status,
                'status_display': sub.get_status_display(),
                'items_count': len(sub.items.all()),
                'total_amount': str(sub.total_amount),
                'discount_amount': str(sub.discount_amount),
                'final_amount': str(sub.final_amount),
            }
            for sub in sorted(obj.sub_orders.all(), key=lambda s: s.id)
        ]

    def get_payments(self, obj):
        return [{'id': p.id, 'amount': str(p.amount), 'method': p.get_payment_method_display(),
                 'status': p.get_status_display(), 'paid_at': p.paid_at}
                for p in obj.payments.all()]

    def get_refunds(self, obj):
        return [{'id': r.id, 'amount': str(r.amount), 'reason': r.reason,
                 'status': r.get_status_display(), 'created_at': r.created_at}
                for r in obj.refunds.all()]

    def get_contract(self, obj):
        contract = obj.contracts.order_by('-id').first()
        return ContractSerializer(contract).data if contract else None

    def get_receiver(self, obj):
        mall = getattr(obj, 'mall', None)
        if mall is None:
            return None
        return {
            'name': mall.receiver_name,
            'phone': mall.receiver_phone,
            'province': mall.province,
            'city': mall.city,
            'district': mall.district,
            'detail': mall.detail,
            'postal_code': mall.postal_code,
            'full_address': mall.full_address,
        }

    def get_shipping_address(self, obj):
        """兼容旧前端：商城渠道返回收货地全串"""
        mall = getattr(obj, 'mall', None)
        return mall.full_address if mall else ''

    def get_store(self, obj):
        """门店渠道自提信息（自提码/备货状态/门店地址）。"""
        ext = getattr(obj, 'store', None)
        if ext is None:
            return None
        store = ext.store
        pickup_status = ext.pickup_status
        # 订单取消是唯一事实源：自提状态兜底同步展示
        if obj.status == 'cancelled' and pickup_status != 'picked_up':
            pickup_status = 'cancelled'
        return {
            'store_id': store.id,
            'store_name': store.name,
            'store_code': store.code,
            'phone': store.phone,
            'business_hours': store.business_hours,
            'address': ' '.join(
                p for p in [store.province, store.city, store.district, store.address] if p
            ),
            'pickup_code': ext.pickup_code,
            'pickup_status': pickup_status,
            'pickup_status_display': dict(ext.PICKUP_STATUS_CHOICES).get(
                pickup_status, pickup_status,
            ),
            'contact_name': ext.contact_name,
            'contact_phone': ext.contact_phone,
            'remark': ext.remark,
            'ready_at': ext.ready_at,
            'picked_up_at': ext.picked_up_at,
        }

    def get_review(self, obj):
        """当前用户对该订单的评价（供 C 端订单页显示去评价/已评价）。"""
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        if user is None or not getattr(user, 'is_authenticated', False):
            return None
        review = obj.reviews.filter(user=user).order_by('-created_at').first()
        if review is None:
            return None
        return {
            'id': review.id,
            'status': review.status,
            'status_display': review.get_status_display(),
            'rating': review.rating,
        }

    def get_aftersale(self, obj):
        """订单最新一条售后（供 C 端订单页显示售后入口/进度）。"""
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        qs = obj.aftersales.all()
        if user is not None and getattr(user, 'is_authenticated', False) \
                and not (user.is_staff or user.is_superuser):
            qs = qs.filter(user=user)
        aftersale = qs.order_by('-created_at').first()
        if aftersale is None:
            return None
        return {
            'id': aftersale.id,
            'type': aftersale.type,
            'type_display': aftersale.get_type_display(),
            'amount': str(aftersale.amount),
            'status': aftersale.status,
            'status_display': aftersale.get_status_display(),
            'created_at': aftersale.created_at.strftime('%Y-%m-%d %H:%M:%S'),
        }


class OrderCreateSerializer(serializers.ModelSerializer):
    """创建订单（渠道下单，默认商城渠道；收货信息经 receiver 传入）"""
    items = OrderItemCreateSerializer(write_only=True, many=True)
    city = serializers.CharField(write_only=True, required=False, default='')
    coupon_user_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    channel_code = serializers.CharField(write_only=True, required=False, default='mall')
    receiver = serializers.DictField(write_only=True, required=False)
    shipping_address = serializers.CharField(write_only=True, required=False, allow_blank=True)
    billing_address = serializers.CharField(write_only=True, required=False, allow_blank=True)
    store_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    contact_name = serializers.CharField(write_only=True, required=False, allow_blank=True)
    contact_phone = serializers.CharField(write_only=True, required=False, allow_blank=True)
    pickup_remark = serializers.CharField(write_only=True, required=False, allow_blank=True)
    delivery_type = serializers.ChoiceField(
        choices=[(1, '自提'), (2, '配送上门')], required=False, default=2,
    )
    deposit_count = serializers.IntegerField(
        write_only=True, required=False, allow_null=True, min_value=0,
    )
    pickup_store_id = serializers.IntegerField(
        write_only=True, required=False, allow_null=True,
    )

    class Meta:
        model = Order
        fields = [
            'order_type', 'payment_method', 'notes',
            'items', 'city', 'coupon_user_id', 'channel_code',
            'receiver', 'shipping_address', 'billing_address',
            'store_id', 'contact_name', 'contact_phone', 'pickup_remark',
            'delivery_type', 'deposit_count', 'pickup_store_id',
            'appointment_time', 'service_address', 'latitude', 'longitude',
        ]

    def _channel_code(self):
        data = self.initial_data or {}
        return (data.get('channel_code') or 'mall').strip()

    def _resolve_store(self):
        """门店渠道：校验门店存在、营业中且支持自提。"""
        from store.models import Store

        store_id = (self.initial_data or {}).get('store_id')
        if not store_id:
            raise serializers.ValidationError('门店渠道下单必须指定自提门店')
        store = Store.objects.filter(pk=store_id).first()
        if store is None:
            raise serializers.ValidationError('自提门店不存在')
        if store.status != 'open':
            raise serializers.ValidationError(f'门店「{store.name}」当前未营业')
        if not store.is_pickup_point:
            raise serializers.ValidationError(f'门店「{store.name}」不支持自提')
        return store

    def validate(self, attrs):
        if attrs.get('channel_code', 'mall') == 'store':
            store = self._resolve_store()
            self._store = store
            name = (attrs.get('contact_name') or '').strip()
            phone = (attrs.get('contact_phone') or '').strip()
            if not name:
                raise serializers.ValidationError({'contact_name': '请填写自提人姓名'})
            if not phone:
                raise serializers.ValidationError({'contact_phone': '请填写联系电话'})
        return attrs

    def validate_items(self, items_data):
        """验证订单项：检查商品/规格存在性、状态、可用库存（SKU 口径）

        渠道门禁：商城看 mall_listing，门店看该门店的 StoreListing。
        """
        from products.models import Product, Sku
        from warehouse.services import available_stock
        validated_items = []
        errors = []

        channel_code = self._channel_code()
        store = self._resolve_store() if channel_code == 'store' else None
        self._store = store

        for idx, item in enumerate(items_data):
            product_id = item.get('product_id')
            sku_id = item.get('sku_id')
            quantity = item.get('quantity', 1)

            if quantity <= 0:
                errors.append(f'第{idx+1}项商品数量必须大于0')
                continue

            try:
                product = Product.objects.select_related('featured_image', 'mall_listing').prefetch_related(
                    'categories', 'tags'
                ).get(pk=product_id)
            except Product.DoesNotExist:
                errors.append(f'商品ID {product_id} 不存在')
                continue

            if product.status != 'published':
                errors.append(f'商品「{product.title}」已下架')
                continue

            if channel_code == 'store':
                if not product.store_listings.filter(store=store, status='on_sale').exists():
                    errors.append(f'商品「{product.title}」未在该门店上架')
                    continue
            else:
                # 检查商品状态与商城 listing（P4-1：发布 + 在售双门禁）
                listing = getattr(product, 'mall_listing', None)
                if listing is None or listing.status != 'on_sale':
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
        from .services import create_order

        items_data = validated_data.pop('items')
        coupon_user_id = validated_data.pop('coupon_user_id', None)
        validated_data.pop('city', None)
        channel_code = validated_data.pop('channel_code', 'mall')
        receiver = validated_data.pop('receiver', None)
        shipping_address = validated_data.pop('shipping_address', '')
        billing_address = validated_data.pop('billing_address', '')
        store_id = validated_data.pop('store_id', None)
        contact_name = validated_data.pop('contact_name', '')
        contact_phone = validated_data.pop('contact_phone', '')
        pickup_remark = validated_data.pop('pickup_remark', '')
        delivery_type = validated_data.pop('delivery_type', 2)
        deposit_count = validated_data.pop('deposit_count', None)
        pickup_store_id = validated_data.pop('pickup_store_id', None)
        user = self.context['request'].user

        store = None
        store_contact = None
        if channel_code == 'store':
            from store.models import Store

            store = getattr(self, '_store', None) or Store.objects.get(pk=store_id)
            store_contact = {
                'name': contact_name,
                'phone': contact_phone,
                'remark': pickup_remark,
            }
        else:
            # 兼容旧前端：无结构化 receiver 时用字符串地址兜底
            if receiver is None and (shipping_address or billing_address):
                receiver = {'detail': shipping_address or billing_address}
            if receiver is not None and billing_address:
                receiver.setdefault('billing_address', billing_address)

        try:
            return create_order(
                user=user,
                validated_items=items_data,
                channel_code=channel_code,
                receiver=receiver,
                coupon_user_id=coupon_user_id,
                store=store,
                store_contact=store_contact,
                delivery_type=delivery_type,
                deposit_count=deposit_count,
                pickup_store_id=pickup_store_id,
                **validated_data,
            )
        except ValueError as e:
            raise serializers.ValidationError(str(e))


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = '__all__'


class PaymentCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ['order', 'amount', 'payment_method']

    def create(self, validated_data):
        from .services import pay_order
        order = validated_data['order']
        try:
            return pay_order(
                order,
                payment_method=validated_data.get('payment_method'),
                operator=self.context.get('request').user if self.context.get('request') else None,
            )
        except ValueError as e:
            raise serializers.ValidationError(str(e))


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


class ContractSerializer(serializers.ModelSerializer):
    """订单电子合同（PLG-5：大鸿签）"""
    status_label = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = OrderContract
        fields = [
            'id', 'order', 'contract_no', 'title', 'status', 'status_label',
            'sign_url', 'signer_name', 'signer_phone', 'signed_at',
            'created_at', 'updated_at',
        ]
        read_only_fields = fields
