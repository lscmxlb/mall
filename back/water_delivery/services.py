import math
import secrets
from decimal import Decimal

from django.db import transaction
from django.db.models import Max, Q
from django.utils import timezone

from water.services import record_bucket_debt, verify_ticket

from .models import (
    AssignType,
    DeliveryFloorFee,
    DeliveryOrder,
    DeliveryOrderMan,
    DeliveryStatus,
    DeliveryType,
    TicketVerify,
    Vehicle,
    VehicleBucketReturn,
    VehicleIncomeLog,
    VehicleInventory,
    VehicleLocation,
    VehicleRoutePoint,
    VerifyType,
)


GPS_ABNORMAL_METERS = 500


def _today_prefix(prefix):
    return f'{prefix}{timezone.localdate().strftime("%Y%m%d")}'


@transaction.atomic
def generate_order_sn():
    prefix = _today_prefix('WD')
    last = (
        DeliveryOrder.objects.select_for_update()
        .filter(order_sn__startswith=prefix)
        .aggregate(m=Max('order_sn'))['m']
    )
    seq = int(last[len(prefix):]) + 1 if last else 1
    return f'{prefix}{seq:04d}'


def generate_pickup_code():
    for _ in range(20):
        code = f'{secrets.randbelow(900000) + 100000}'
        if not DeliveryOrder.objects.filter(pickup_code=code).exists():
            return code
    raise ValueError('自提码生成失败，请重试')


def haversine_meters(lat1, lng1, lat2, lng2):
    try:
        lat1, lng1, lat2, lng2 = map(float, (lat1, lng1, lat2, lng2))
    except (TypeError, ValueError):
        return None
    if not lat1 or not lng1 or not lat2 or not lng2:
        return None
    radius = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


@transaction.atomic
def assign_order(order, *, delivery_man=None, vehicle=None, source=0):
    order = DeliveryOrder.objects.select_for_update().get(pk=order.pk)
    if order.status in DeliveryStatus.TERMINAL:
        raise ValueError('已核销或已取消的配送单不能再派单')
    if delivery_man is not None:
        if not delivery_man.status:
            raise ValueError('配送员已离职，不能派单')
        order.delivery_man = delivery_man
        order.store = order.store or delivery_man.store
    if vehicle is not None:
        if not vehicle.status:
            raise ValueError('车辆已停用，不能派单')
        order.vehicle = vehicle
        order.assign_type = AssignType.VEHICLE
        order.delivery_man = order.delivery_man or vehicle.current_driver
        order.store = order.store or vehicle.store
    elif order.assign_type == AssignType.VEHICLE:
        order.assign_type = AssignType.STORE_MAN
    order.assign_source = source
    order.status = DeliveryStatus.ASSIGNED
    order.save(update_fields=[
        'delivery_man', 'vehicle', 'assign_type', 'assign_source', 'store', 'status', 'updated_at',
    ])
    if order.delivery_man_id:
        DeliveryOrderMan.objects.get_or_create(
            order=order, delivery_man=order.delivery_man,
            defaults={'is_leader': True},
        )
    return order


@transaction.atomic
def add_order_man(order, delivery_man, *, is_leader=False):
    order = DeliveryOrder.objects.select_for_update().get(pk=order.pk)
    if order.status in DeliveryStatus.TERMINAL:
        raise ValueError('已结束的配送单不能追加配送员')
    assignment, created = DeliveryOrderMan.objects.get_or_create(
        order=order, delivery_man=delivery_man,
        defaults={'is_leader': is_leader},
    )
    return assignment, created


@transaction.atomic
def accept_order(order, *, delivery_man=None):
    order = DeliveryOrder.objects.select_for_update().get(pk=order.pk)
    if order.status != DeliveryStatus.ASSIGNED:
        raise ValueError('只有待配送状态可以接单')
    if delivery_man is not None and order.delivery_man_id not in (None, delivery_man.pk):
        raise ValueError('该单已派给其他配送员')
    order.accept_time = order.accept_time or timezone.now()
    if delivery_man is not None:
        order.delivery_man = delivery_man
    order.save(update_fields=['accept_time', 'delivery_man', 'updated_at'])
    return order


@transaction.atomic
def start_delivery(order):
    order = DeliveryOrder.objects.select_for_update().get(pk=order.pk)
    if order.status not in (DeliveryStatus.ASSIGNED, DeliveryStatus.PENDING):
        raise ValueError('当前状态不能开始配送')
    if order.status == DeliveryStatus.PENDING:
        order.status = DeliveryStatus.ASSIGNED
    order.status = DeliveryStatus.DELIVERING
    order.accept_time = order.accept_time or timezone.now()
    order.save(update_fields=['status', 'accept_time', 'updated_at'])
    return order


@transaction.atomic
def mark_delivered(order, *, gps_lat=None, gps_lng=None, proof_photo=None):
    order = DeliveryOrder.objects.select_for_update().get(pk=order.pk)
    if order.status != DeliveryStatus.DELIVERING:
        raise ValueError('只有配送中状态可以标记送达')
    order.status = DeliveryStatus.DELIVERED
    order.deliver_time = timezone.now()
    if gps_lat is not None:
        order.gps_lat = gps_lat
    if gps_lng is not None:
        order.gps_lng = gps_lng
    if proof_photo is not None:
        order.proof_photo = proof_photo
    distance = haversine_meters(order.lat, order.lng, order.gps_lat, order.gps_lng)
    order.is_location_abnormal = bool(distance is not None and distance > GPS_ABNORMAL_METERS)
    order.save(update_fields=[
        'status', 'deliver_time', 'gps_lat', 'gps_lng', 'proof_photo',
        'is_location_abnormal', 'updated_at',
    ])
    return order


def _record_vehicle_income(order, buckets):
    if not order.vehicle_id or buckets <= 0:
        return []
    vehicle = order.vehicle
    entries = [
        (VehicleIncomeLog.IncomeType.DELIVERY, vehicle.vehicle_delivery_fee),
        (VehicleIncomeLog.IncomeType.SUBSIDY, vehicle.vehicle_subsidy),
    ]
    logs = []
    for income_type, unit_price in entries:
        if unit_price is None or unit_price == 0:
            continue
        logs.append(VehicleIncomeLog.objects.create(
            vehicle=vehicle, company=vehicle.company, income_type=income_type,
            ref_type='delivery_order', ref_id=order.pk, quantity=buckets,
            unit_price=unit_price, amount=unit_price * buckets,
            income_date=timezone.localdate(),
        ))
    return logs


@transaction.atomic
def verify_order(
    order, *, operator=None, ticket_account=None, verify_buckets=None,
    verify_type=None, verify_code='', deposit_count=None, consume_vehicle_stock=False,
    bucket_nos=None,
):
    """核销配送单：水票扣减、核销记录、车辆收入、欠桶登记在同一事务内完成。"""
    order = DeliveryOrder.objects.select_for_update().get(pk=order.pk)
    existing = TicketVerify.objects.filter(delivery_order=order).first()
    if existing:
        return existing, False
    if order.status == DeliveryStatus.CANCELLED:
        raise ValueError('配送单已取消，不能核销')
    if verify_type is None:
        verify_type = VerifyType.PICKUP if order.delivery_type == DeliveryType.PICKUP else VerifyType.DELIVERY
    if verify_type == VerifyType.DELIVERY and order.status != DeliveryStatus.DELIVERED:
        raise ValueError('上门配送单需先标记送达才能核销')
    if verify_type == VerifyType.PICKUP and order.status in (DeliveryStatus.DELIVERED,):
        pass
    elif verify_type == VerifyType.PICKUP and order.status not in (
        DeliveryStatus.PENDING, DeliveryStatus.ASSIGNED, DeliveryStatus.DELIVERING,
    ):
        raise ValueError('当前配送单状态不能自提核销')
    if verify_type == VerifyType.PICKUP:
        if verify_code and order.pickup_code and verify_code != order.pickup_code:
            raise ValueError('自提码不正确')
        if not verify_code and order.pickup_code:
            raise ValueError('请提供自提码')

    buckets = verify_buckets if verify_buckets is not None else order.total_buckets
    if buckets <= 0:
        raise ValueError('核销桶数必须大于 0')
    if ticket_account is None:
        raise ValueError('请选择要扣减的水票账户')
    if ticket_account.user_id != order.user_id:
        raise ValueError('水票账户与配送单客户不一致')

    verify_ticket(
        order.user, ticket_account.product, buckets,
        order_id=order.pk, source_id=order.pk,
        remark=f'配送单 {order.order_sn} 核销',
    )

    if bucket_nos:
        from water import bucket_services
        from water.models import BucketInstance, BucketState

        codes = list(dict.fromkeys(code for code in bucket_nos if code))
        bucket_rows = list(BucketInstance.objects.select_for_update().filter(
            Q(bucket_no__in=codes) | Q(bucket_code__in=codes),
        ))
        found = {bucket.bucket_no: bucket for bucket in bucket_rows}
        found.update({bucket.bucket_code: bucket for bucket in bucket_rows if bucket.bucket_code})
        missing = [code for code in codes if code not in found]
        if missing:
            raise ValueError(f'桶编号不存在：{", ".join(missing)}')
        for bucket in {bucket.pk: bucket for bucket in found.values()}.values():
            if bucket.current_state == BucketState.WITH_CUSTOMER and bucket.customer_id == order.user_id:
                continue
            if bucket.current_state != BucketState.STORE_STOCK:
                raise ValueError(
                    f'桶 {bucket.bucket_no} 当前为 {bucket.get_current_state_display()}，不能出库配送'
                )
            bucket_services.transition_bucket(
                bucket, BucketState.WITH_CUSTOMER, '配送核销',
                operator=operator, operator_type='delivery', store=order.store,
                vehicle_id=order.vehicle_id or 0, customer=order.user,
                remark=f'配送单 {order.order_sn}',
            )

    if consume_vehicle_stock and order.vehicle_id and order.product_id:
        adjust_vehicle_inventory(
            order.vehicle, order.product_id,
            stock_delta=-buckets, empty_delta=buckets,
        )

    record = TicketVerify.objects.create(
        user=order.user, ticket_account=ticket_account, verify_type=verify_type,
        store=order.store, delivery_order=order, verify_buckets=buckets,
        verify_code=verify_code or order.pickup_code, verify_by=operator,
    )
    order.status = DeliveryStatus.VERIFIED
    order.verify_time = record.verify_time
    order.save(update_fields=['status', 'verify_time', 'updated_at'])

    if order.delivery_man_id:
        order.delivery_man.total_deliveries = (order.delivery_man.total_deliveries or 0) + 1
        order.delivery_man.save(update_fields=['total_deliveries'])

    if order.assign_type == AssignType.VEHICLE:
        _record_vehicle_income(order, buckets)

    if deposit_count is not None and deposit_count < buckets:
        record_bucket_debt(
            order.user, order_id=order.pk, delivery_buckets=buckets,
            deposit_count=deposit_count, product=order.product, store=order.store,
            delivery_man_id=order.delivery_man_id or 0,
            remark=f'配送单 {order.order_sn} 押金桶数不足',
        )
    return record, True


@transaction.atomic
def cancel_order(order, *, remark=''):
    order = DeliveryOrder.objects.select_for_update().get(pk=order.pk)
    if order.status == DeliveryStatus.VERIFIED:
        raise ValueError('已核销的配送单不能取消')
    order.status = DeliveryStatus.CANCELLED
    if remark:
        order.remark = remark
    order.save(update_fields=['status', 'remark', 'updated_at'])
    return order


@transaction.atomic
def create_floor_fee(order, *, floor, has_elevator, unit_fee, delivery_man=None):
    order = DeliveryOrder.objects.select_for_update().get(pk=order.pk)
    if order.status in (DeliveryStatus.VERIFIED, DeliveryStatus.CANCELLED):
        raise ValueError('已结束的配送单不能发起楼层费补收')
    fee = Decimal(str(unit_fee or 0))
    buckets = order.total_buckets
    existing = order.floor_fees.filter(status=DeliveryFloorFee.Status.PENDING).first()
    if existing:
        return existing, False
    record = DeliveryFloorFee.objects.create(
        delivery=order, delivery_order_sn=order.order_sn, user=order.user,
        store=order.store, product=order.product, floor=floor,
        has_elevator=has_elevator, unit_fee=fee, buckets=buckets,
        fee_amount=fee * buckets, delivery_man=delivery_man or order.delivery_man,
    )
    order.floor = floor
    order.has_elevator = has_elevator
    order.floor_fee = record.fee_amount
    order.save(update_fields=['floor', 'has_elevator', 'floor_fee', 'updated_at'])
    return record, True


@transaction.atomic
def pay_floor_fee(fee, *, pay_order_id=''):
    fee = DeliveryFloorFee.objects.select_for_update().get(pk=fee.pk)
    if fee.status == DeliveryFloorFee.Status.PAID:
        return fee, False
    if fee.status == DeliveryFloorFee.Status.VOID:
        raise ValueError('楼层费补收已作废')
    fee.status = DeliveryFloorFee.Status.PAID
    fee.pay_time = timezone.now()
    fee.pay_order_id = pay_order_id or fee.pay_order_id
    fee.save(update_fields=['status', 'pay_time', 'pay_order_id', 'updated_at'])
    return fee, True


@transaction.atomic
def adjust_vehicle_inventory(
    vehicle, product_key, *, stock_delta=0, empty_delta=0,
    product_name='', allow_negative=False,
):
    """调整车辆满桶/空桶库存；product_key=0 表示空桶聚合行。"""
    row, _ = VehicleInventory.objects.select_for_update().get_or_create(
        vehicle=vehicle, product_key=product_key,
        defaults={'product_name': product_name},
    )
    new_stock = row.current_stock + stock_delta
    new_empty = row.empty_current + empty_delta
    if new_stock < 0 and not allow_negative:
        raise ValueError(f'车辆满桶库存不足：当前 {row.current_stock}，需要 {-stock_delta}')
    if new_empty < 0 and not allow_negative:
        raise ValueError(f'车辆空桶库存不足：当前 {row.empty_current}，需要 {-empty_delta}')
    row.current_stock = max(new_stock, 0)
    row.empty_current = max(new_empty, 0)
    if stock_delta > 0:
        row.total_in += stock_delta
    elif stock_delta < 0:
        row.total_out += -stock_delta
    if empty_delta > 0:
        row.empty_total_in += empty_delta
    elif empty_delta < 0:
        row.empty_total_out += -empty_delta
    if product_name:
        row.product_name = product_name
    row.save()
    return row


@transaction.atomic
def submit_vehicle_bucket_return(vehicle, *, quantity, factory_id=0, remark=''):
    if quantity <= 0:
        raise ValueError('移交空桶数必须大于 0')
    empty_row = VehicleInventory.objects.filter(vehicle=vehicle, product_key=0).first()
    available = empty_row.empty_current if empty_row else 0
    if quantity > available:
        raise ValueError(f'车辆空桶不足：当前 {available}，移交 {quantity}')
    record = VehicleBucketReturn.objects.create(
        vehicle=vehicle, company=vehicle.company, store=vehicle.store,
        factory_id=factory_id, quantity=quantity, remark=remark,
    )
    return record


@transaction.atomic
def confirm_vehicle_bucket_return(record, *, approve=True, remark=''):
    record = VehicleBucketReturn.objects.select_for_update().select_related('vehicle').get(pk=record.pk)
    if record.status != VehicleBucketReturn.Status.SUBMITTED:
        raise ValueError('该移交单已处理')
    if approve:
        adjust_vehicle_inventory(record.vehicle, 0, empty_delta=-record.quantity)
        record.status = VehicleBucketReturn.Status.CONFIRMED
    else:
        record.status = VehicleBucketReturn.Status.REJECTED
    if remark:
        record.remark = remark
    record.confirm_time = timezone.now()
    record.save(update_fields=['status', 'confirm_time', 'remark', 'updated_at'])
    return record


@transaction.atomic
def record_vehicle_location(vehicle, *, latitude, longitude, driver=None, speed=0, direction=0):
    now = timezone.now()
    VehicleLocation.objects.update_or_create(
        vehicle=vehicle,
        defaults={
            'driver': driver, 'latitude': latitude, 'longitude': longitude,
            'speed': speed, 'direction': direction, 'record_time': now,
        },
    )
    return VehicleRoutePoint.objects.create(
        vehicle=vehicle, driver=driver, latitude=latitude, longitude=longitude,
        speed=speed, direction=direction, record_time=now,
    )


def vehicle_can_serve(vehicle, lat, lng):
    if not vehicle.fence_enabled:
        return True
    center_lat = vehicle.fence_latitude or (vehicle.store.latitude if vehicle.store else 0)
    center_lng = vehicle.fence_longitude or (vehicle.store.longitude if vehicle.store else 0)
    distance = haversine_meters(center_lat, center_lng, lat, lng)
    if distance is None:
        return True
    return distance <= vehicle.fence_radius