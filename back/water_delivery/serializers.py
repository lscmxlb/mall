from rest_framework import serializers

from .models import (
    DeliveryFloorFee,
    DeliveryMan,
    DeliveryOrder,
    DeliveryOrderMan,
    LogisticsCompany,
    TicketVerify,
    Vehicle,
    VehicleBucketReturn,
    VehicleIncomeLog,
    VehicleInventory,
    VehicleLocation,
    VehicleRoutePoint,
)


class LogisticsCompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = LogisticsCompany
        fields = [
            'id', 'company_name', 'contact_name', 'phone', 'status', 'vehicle_count',
            'address', 'store', 'division_uid', 'division_level', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class DeliveryManSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True, default='')
    store_name = serializers.CharField(source='store.name', read_only=True, default='')

    class Meta:
        model = DeliveryMan
        fields = [
            'id', 'user', 'user_name', 'store', 'store_name', 'name', 'phone',
            'gender', 'age', 'id_card', 'id_card_birth', 'status', 'total_deliveries',
            'login_time', 'created_at', 'updated_at',
        ]
        read_only_fields = ['total_deliveries', 'login_time', 'created_at', 'updated_at']


class VehicleSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source='company.company_name', read_only=True)
    store_name = serializers.CharField(source='store.name', read_only=True, default='')
    driver_name = serializers.CharField(source='current_driver.name', read_only=True, default='')

    class Meta:
        model = Vehicle
        fields = [
            'id', 'company', 'company_name', 'store', 'store_name', 'plate_no',
            'current_driver', 'driver_name', 'vehicle_name', 'vehicle_delivery_fee',
            'vehicle_subsidy', 'vehicle_pickup_fee', 'status', 'fence_enabled',
            'fence_radius', 'fence_latitude', 'fence_longitude', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class DeliveryOrderSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True)
    store_name = serializers.CharField(source='store.name', read_only=True, default='')
    delivery_man_name = serializers.CharField(source='delivery_man.name', read_only=True, default='')
    vehicle_plate = serializers.CharField(source='vehicle.plate_no', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    delivery_type_display = serializers.CharField(source='get_delivery_type_display', read_only=True)
    product_name_display = serializers.CharField(source='product.title', read_only=True, default='')
    verify_id = serializers.IntegerField(source='verify_record.id', read_only=True, default=None)

    class Meta:
        model = DeliveryOrder
        fields = [
            'id', 'order_sn', 'user', 'user_name', 'order', 'store', 'store_name',
            'region', 'transfer_from_store', 'transfer_time', 'delivery_man',
            'delivery_man_name', 'assign_type', 'vehicle', 'vehicle_plate',
            'assign_source', 'address_id', 'address_name', 'address_phone',
            'province', 'city', 'district', 'address_detail', 'lat', 'lng',
            'distance', 'delivery_time', 'total_buckets', 'prepaid_deduct_buckets',
            'delivery_fee', 'delivery_type', 'delivery_type_display', 'pickup_code',
            'pay_type', 'delivery_service_count', 'status', 'status_display',
            'unfreeze_status', 'stock_deducted', 'verify_time', 'verify_id',
            'gps_lat', 'gps_lng', 'proof_photo', 'is_location_abnormal', 'sms_sent',
            'accept_time', 'deliver_time', 'remark', 'deposit_amount', 'total_amount',
            'is_ad_exchange', 'is_salesman_gift', 'product', 'product_name',
            'product_name_display', 'product_sku', 'floor_fee', 'has_elevator',
            'floor', 'douyin_order_id', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'order_sn', 'pickup_code', 'status', 'verify_time', 'gps_lat', 'gps_lng',
            'proof_photo', 'is_location_abnormal', 'accept_time', 'deliver_time',
            'floor_fee', 'created_at', 'updated_at',
        ]
        extra_kwargs = {'user': {'required': False}}


class DeliveryOrderManSerializer(serializers.ModelSerializer):
    delivery_man_name = serializers.CharField(source='delivery_man.name', read_only=True)

    class Meta:
        model = DeliveryOrderMan
        fields = ['id', 'order', 'delivery_man', 'delivery_man_name', 'is_leader', 'assign_time']
        read_only_fields = ['assign_time']


class TicketVerifySerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True)
    verify_type_display = serializers.CharField(source='get_verify_type_display', read_only=True)
    verify_by_name = serializers.CharField(source='verify_by.username', read_only=True, default='')

    class Meta:
        model = TicketVerify
        fields = [
            'id', 'user', 'user_name', 'ticket_account', 'verify_type',
            'verify_type_display', 'store', 'delivery_order', 'verify_buckets',
            'verify_code', 'qr_code', 'verify_by', 'verify_by_name', 'verify_time',
            'created_at',
        ]
        read_only_fields = fields


class DeliveryFloorFeeSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    delivery_man_name = serializers.CharField(source='delivery_man.name', read_only=True, default='')

    class Meta:
        model = DeliveryFloorFee
        fields = [
            'id', 'delivery', 'delivery_order_sn', 'user', 'user_name', 'store',
            'product', 'floor', 'has_elevator', 'unit_fee', 'buckets', 'fee_amount',
            'status', 'status_display', 'pay_order_id', 'pay_time', 'delivery_man',
            'delivery_man_name', 'remark', 'created_at', 'updated_at',
        ]
        read_only_fields = ['fee_amount', 'status', 'pay_time', 'created_at', 'updated_at']


class VehicleInventorySerializer(serializers.ModelSerializer):
    vehicle_plate = serializers.CharField(source='vehicle.plate_no', read_only=True)

    class Meta:
        model = VehicleInventory
        fields = [
            'id', 'vehicle', 'vehicle_plate', 'product_key', 'product_name',
            'current_stock', 'total_in', 'total_out', 'empty_current',
            'empty_total_in', 'empty_total_out', 'created_at', 'updated_at',
        ]
        read_only_fields = ['total_in', 'total_out', 'empty_total_in', 'empty_total_out', 'created_at', 'updated_at']


class VehicleBucketReturnSerializer(serializers.ModelSerializer):
    vehicle_plate = serializers.CharField(source='vehicle.plate_no', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = VehicleBucketReturn
        fields = [
            'id', 'vehicle', 'vehicle_plate', 'company', 'store', 'factory_id',
            'quantity', 'status', 'status_display', 'submit_time', 'confirm_time',
            'remark', 'created_at', 'updated_at',
        ]
        read_only_fields = ['status', 'submit_time', 'confirm_time', 'created_at', 'updated_at']


class VehicleIncomeLogSerializer(serializers.ModelSerializer):
    vehicle_plate = serializers.CharField(source='vehicle.plate_no', read_only=True)
    income_type_display = serializers.CharField(source='get_income_type_display', read_only=True)

    class Meta:
        model = VehicleIncomeLog
        fields = [
            'id', 'vehicle', 'vehicle_plate', 'company', 'income_type',
            'income_type_display', 'ref_type', 'ref_id', 'quantity', 'unit_price',
            'amount', 'income_date', 'created_at',
        ]
        read_only_fields = fields


class VehicleLocationSerializer(serializers.ModelSerializer):
    vehicle_plate = serializers.CharField(source='vehicle.plate_no', read_only=True)
    driver_name = serializers.CharField(source='driver.name', read_only=True, default='')

    class Meta:
        model = VehicleLocation
        fields = [
            'vehicle', 'vehicle_plate', 'driver', 'driver_name', 'latitude',
            'longitude', 'speed', 'direction', 'record_time',
        ]
        read_only_fields = ['record_time']


class VehicleRoutePointSerializer(serializers.ModelSerializer):
    class Meta:
        model = VehicleRoutePoint
        fields = ['id', 'vehicle', 'driver', 'latitude', 'longitude', 'speed', 'direction', 'record_time']
        read_only_fields = fields


class AssignOrderSerializer(serializers.Serializer):
    delivery_man = serializers.IntegerField(required=False, allow_null=True)
    vehicle = serializers.IntegerField(required=False, allow_null=True)
    source = serializers.IntegerField(required=False, default=0)


class AddOrderManSerializer(serializers.Serializer):
    delivery_man = serializers.IntegerField()
    is_leader = serializers.BooleanField(required=False, default=False)


class DeliverSerializer(serializers.Serializer):
    gps_lat = serializers.DecimalField(max_digits=10, decimal_places=6, required=False, allow_null=True)
    gps_lng = serializers.DecimalField(max_digits=10, decimal_places=6, required=False, allow_null=True)
    proof_photo = serializers.ListField(child=serializers.CharField(), required=False)


class VerifyOrderSerializer(serializers.Serializer):
    ticket_account = serializers.IntegerField()
    verify_buckets = serializers.IntegerField(required=False, min_value=1)
    verify_type = serializers.IntegerField(required=False)
    verify_code = serializers.CharField(required=False, allow_blank=True, default='')
    deposit_count = serializers.IntegerField(required=False, allow_null=True, min_value=0)
    consume_vehicle_stock = serializers.BooleanField(required=False, default=False)
    bucket_nos = serializers.ListField(
        child=serializers.CharField(max_length=64), required=False, allow_empty=True,
    )


class FloorFeeCreateSerializer(serializers.Serializer):
    floor = serializers.IntegerField(min_value=1)
    has_elevator = serializers.BooleanField(required=False, default=False)
    unit_fee = serializers.DecimalField(max_digits=10, decimal_places=2)
    delivery_man = serializers.IntegerField(required=False, allow_null=True)


class FloorFeePaySerializer(serializers.Serializer):
    pay_order_id = serializers.CharField(required=False, allow_blank=True, default='')


class VehicleInventoryAdjustSerializer(serializers.Serializer):
    product_key = serializers.IntegerField(required=False, default=0, min_value=0)
    product_name = serializers.CharField(required=False, allow_blank=True, default='')
    stock_delta = serializers.IntegerField(required=False, default=0)
    empty_delta = serializers.IntegerField(required=False, default=0)
    allow_negative = serializers.BooleanField(required=False, default=False)


class VehicleReturnCreateSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1)
    factory_id = serializers.IntegerField(required=False, default=0, min_value=0)
    remark = serializers.CharField(required=False, allow_blank=True, default='')


class VehicleReturnConfirmSerializer(serializers.Serializer):
    approve = serializers.BooleanField(required=False, default=True)
    remark = serializers.CharField(required=False, allow_blank=True, default='')


class VehicleLocationWriteSerializer(serializers.Serializer):
    latitude = serializers.DecimalField(max_digits=10, decimal_places=7)
    longitude = serializers.DecimalField(max_digits=10, decimal_places=7)
    driver = serializers.IntegerField(required=False, allow_null=True)
    speed = serializers.DecimalField(max_digits=6, decimal_places=2, required=False, default=0)
    direction = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, default=0)