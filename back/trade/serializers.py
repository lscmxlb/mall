"""M6-1 大宗交易 T1 序列化：合同、价格、付款节点、定金与授信。"""
from decimal import Decimal

from rest_framework import serializers

from .models import (
    Auction,
    AuctionBid,
    AuctionDeposit,
    AuctionLot,
    AuctionResult,
    CreditLimit,
    CustomerPriceAgreement,
    DeliveryOrder,
    DeliveryPlan,
    Deposit,
    Driver,
    FreightSettlement,
    PriceAdjustment,
    PriceAdjustmentLine,
    PriceIndex,
    PriceLock,
    PriceQuote,
    QualityInspection,
    QualityStandard,
    Settlement,
    SettlementLine,
    TradeContract,
    TradeContractLine,
    TradePaymentNode,
    TransportOrder,
    Vehicle,
    WeighbridgeDevice,
    WeighTicket,
)

PRICING_MODE_CHOICES = TradeContract.PricingMode.choices


class PriceIndexSerializer(serializers.ModelSerializer):
    source_display = serializers.CharField(source='get_source_display', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    uom_symbol = serializers.CharField(source='uom.symbol', read_only=True)

    class Meta:
        model = PriceIndex
        fields = [
            'id', 'code', 'name', 'source', 'source_display', 'quote_unit',
            'currency', 'currency_code', 'uom', 'uom_symbol', 'sampling_rule',
            'is_active', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class PriceQuoteSerializer(serializers.ModelSerializer):
    index_code = serializers.CharField(source='index.code', read_only=True)
    index_name = serializers.CharField(source='index.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = PriceQuote
        fields = [
            'id', 'index', 'index_code', 'index_name', 'quote_date', 'price',
            'source_ref', 'status', 'status_display', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class PriceLockSerializer(serializers.ModelSerializer):
    locked_by_name = serializers.CharField(source='locked_by.username', read_only=True)
    line_no = serializers.IntegerField(source='contract_line.line_no', read_only=True)

    class Meta:
        model = PriceLock
        fields = [
            'id', 'contract', 'contract_line', 'line_no', 'lock_date', 'lock_price',
            'locked_by', 'locked_by_name', 'reason', 'created_at',
        ]
        read_only_fields = ['created_at']


class TradeContractLineSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    sku_name = serializers.CharField(source='sku.product.title', read_only=True)
    uom_symbol = serializers.CharField(source='uom.symbol', read_only=True)
    pricing_mode_display = serializers.CharField(
        source='get_pricing_mode_display', read_only=True,
    )
    price_index_code = serializers.CharField(source='price_index.code', read_only=True)

    class Meta:
        model = TradeContractLine
        fields = [
            'id', 'line_no', 'sku', 'sku_code', 'sku_name', 'qty', 'uom',
            'uom_symbol', 'qty_base', 'pricing_mode', 'pricing_mode_display',
            'price_index', 'price_index_code', 'premium', 'fixed_price',
            'quality_standard', 'delivery_period', 'tolerance_pct',
            'min_order_qty', 'order_multiple', 'amount',
        ]


class TradePaymentNodeSerializer(serializers.ModelSerializer):
    trigger_display = serializers.CharField(source='get_trigger_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = TradePaymentNode
        fields = [
            'id', 'seq', 'trigger', 'trigger_display', 'ratio', 'amount',
            'due_days', 'due_date', 'status', 'status_display', 'paid_at',
            'note', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class DepositSerializer(serializers.ModelSerializer):
    direction_display = serializers.CharField(
        source='get_direction_display', read_only=True,
    )
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    payment_no = serializers.CharField(source='payment.doc_no', read_only=True)

    class Meta:
        model = Deposit
        fields = [
            'id', 'direction', 'direction_display', 'amount', 'due_date',
            'status', 'status_display', 'payment', 'payment_no',
            'received_at', 'applied_at', 'refunded_at', 'note',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class CustomerPriceAgreementSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    sku_name = serializers.CharField(source='sku.product.title', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    uom_symbol = serializers.CharField(source='uom.symbol', read_only=True)

    class Meta:
        model = CustomerPriceAgreement
        fields = [
            'id', 'partner', 'partner_name', 'sku', 'sku_code', 'sku_name',
            'uom', 'uom_symbol', 'price', 'min_qty', 'currency', 'currency_code',
            'valid_from', 'valid_to', 'is_active', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class CreditLimitSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    available_amount = serializers.DecimalField(
        max_digits=18, decimal_places=4, read_only=True,
    )

    class Meta:
        model = CreditLimit
        fields = [
            'id', 'partner', 'partner_name', 'currency', 'currency_code',
            'limit_amount', 'used_amount', 'available_amount', 'status',
            'status_display', 'created_at', 'updated_at',
        ]
        read_only_fields = ['used_amount', 'created_at', 'updated_at']


class TradeContractListSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    contract_type_display = serializers.CharField(
        source='get_contract_type_display', read_only=True,
    )
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    pricing_mode_display = serializers.CharField(
        source='get_pricing_mode_display', read_only=True,
    )
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    uom_symbol = serializers.CharField(source='uom.symbol', read_only=True)
    owner_name = serializers.CharField(source='owner.username', read_only=True)

    class Meta:
        model = TradeContract
        fields = [
            'id', 'doc_no', 'partner', 'partner_name', 'contract_type',
            'contract_type_display', 'sign_date', 'valid_from', 'valid_to',
            'status', 'status_display', 'doc_status', 'pricing_mode',
            'pricing_mode_display', 'total_qty', 'total_amount', 'currency',
            'currency_code', 'uom', 'uom_symbol', 'owner', 'owner_name',
            'created_at',
        ]


class TradeContractSerializer(TradeContractListSerializer):
    lines = TradeContractLineSerializer(many=True, read_only=True)
    payment_nodes = TradePaymentNodeSerializer(many=True, read_only=True)
    deposits = DepositSerializer(many=True, read_only=True)
    price_locks = PriceLockSerializer(many=True, read_only=True)
    price_index_code = serializers.CharField(source='price_index.code', read_only=True)
    delivery_mode_display = serializers.CharField(
        source='get_delivery_mode_display', read_only=True,
    )
    freight_bearer_display = serializers.CharField(
        source='get_freight_bearer_display', read_only=True,
    )

    class Meta(TradeContractListSerializer.Meta):
        fields = TradeContractListSerializer.Meta.fields + [
            'conversion_rate', 'tolerance_pct', 'min_order_qty', 'order_multiple',
            'price_index', 'price_index_code', 'premium', 'payment_term',
            'deposit_required', 'deposit_amount', 'delivery_mode',
            'delivery_mode_display', 'freight_bearer', 'freight_bearer_display',
            'load_place', 'unload_place', 'quality_standard', 'note',
            'activated_at', 'completed_at', 'closed_at', 'updated_at',
            'lines', 'payment_nodes', 'deposits', 'price_locks',
        ]


class TradeContractWriteSerializer(serializers.Serializer):
    partner_id = serializers.IntegerField(required=False)
    contract_type = serializers.ChoiceField(
        choices=TradeContract.ContractType.choices, required=False,
    )
    sign_date = serializers.DateField(required=False)
    valid_from = serializers.DateField(required=False, allow_null=True)
    valid_to = serializers.DateField(required=False, allow_null=True)
    currency_id = serializers.IntegerField(required=False)
    uom_id = serializers.IntegerField(required=False)
    total_qty = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False,
    )
    tolerance_pct = serializers.DecimalField(
        max_digits=7, decimal_places=4, required=False,
    )
    min_order_qty = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False,
    )
    order_multiple = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False,
    )
    pricing_mode = serializers.ChoiceField(choices=PRICING_MODE_CHOICES, required=False)
    price_index_id = serializers.IntegerField(required=False, allow_null=True)
    premium = serializers.DecimalField(
        max_digits=18, decimal_places=6, required=False,
    )
    payment_term_id = serializers.IntegerField(required=False, allow_null=True)
    deposit_required = serializers.BooleanField(required=False)
    deposit_amount = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False,
    )
    delivery_mode = serializers.ChoiceField(
        choices=TradeContract.DeliveryMode.choices, required=False,
    )
    freight_bearer = serializers.ChoiceField(
        choices=TradeContract.FreightBearer.choices, required=False,
    )
    load_place = serializers.CharField(required=False, allow_blank=True)
    unload_place = serializers.CharField(required=False, allow_blank=True)
    quality_standard = serializers.CharField(required=False, allow_blank=True)
    owner_id = serializers.IntegerField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True)
    conversion_rate = serializers.DecimalField(
        max_digits=18, decimal_places=8, required=False,
    )
    lines = serializers.ListField(child=serializers.DictField(), required=False)


class PaymentNodeRowsSerializer(serializers.Serializer):
    rows = serializers.ListField(child=serializers.DictField())


class PaymentNodeWriteSerializer(serializers.Serializer):
    trigger = serializers.ChoiceField(choices=TradePaymentNode.Trigger.choices)
    ratio = serializers.DecimalField(
        max_digits=7, decimal_places=4, required=False, default=0,
    )
    amount = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, default=0,
    )
    due_days = serializers.IntegerField(required=False, default=0, min_value=0)
    due_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True)


class DepositWriteSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=18, decimal_places=4)
    direction = serializers.ChoiceField(
        choices=Deposit.Direction.choices, required=False, default='receive',
    )
    due_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True)


class PriceIndexWriteSerializer(serializers.Serializer):
    code = serializers.CharField()
    name = serializers.CharField()
    source = serializers.ChoiceField(
        choices=PriceIndex.Source.choices, required=False, default='manual',
    )
    quote_unit = serializers.CharField(required=False, allow_blank=True)
    currency_id = serializers.IntegerField()
    uom_id = serializers.IntegerField()
    sampling_rule = serializers.CharField(required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)


class PriceQuoteWriteSerializer(serializers.Serializer):
    quote_date = serializers.DateField()
    price = serializers.DecimalField(max_digits=18, decimal_places=6)
    status = serializers.ChoiceField(
        choices=PriceQuote.Status.choices, required=False, default='confirmed',
    )
    source_ref = serializers.CharField(required=False, allow_blank=True)


class PriceLockWriteSerializer(serializers.Serializer):
    lock_date = serializers.DateField()
    lock_price = serializers.DecimalField(max_digits=18, decimal_places=6)
    contract_line_id = serializers.IntegerField(required=False, allow_null=True)
    reason = serializers.CharField(required=False, allow_blank=True)


class AgreementWriteSerializer(serializers.Serializer):
    partner_id = serializers.IntegerField()
    sku_id = serializers.IntegerField()
    uom_id = serializers.IntegerField()
    price = serializers.DecimalField(max_digits=18, decimal_places=6)
    min_qty = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, default=0,
    )
    currency_id = serializers.IntegerField()
    valid_from = serializers.DateField()
    valid_to = serializers.DateField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)


class CreditLimitWriteSerializer(serializers.Serializer):
    partner_id = serializers.IntegerField()
    currency_id = serializers.IntegerField()
    limit_amount = serializers.DecimalField(max_digits=18, decimal_places=4)
    status = serializers.ChoiceField(
        choices=CreditLimit.Status.choices, required=False, default='active',
    )

# ---------------------------------------------------------------------------
# M6-2 T2：提货计划 / 提货单 / 车辆司机 / 派车 / 地磅 / 磅单
# ---------------------------------------------------------------------------

class DeliveryPlanSerializer(serializers.ModelSerializer):
    contract_no = serializers.CharField(source='contract.doc_no', read_only=True)
    partner_name = serializers.CharField(source='contract.partner.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    uom_symbol = serializers.CharField(source='contract.uom.symbol', read_only=True)

    class Meta:
        model = DeliveryPlan
        fields = [
            'id', 'contract', 'contract_no', 'partner_name', 'period', 'planned_qty',
            'uom_symbol', 'planned_date', 'status', 'status_display', 'note',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class WeighTicketSerializer(serializers.ModelSerializer):
    delivery_doc_no = serializers.CharField(source='delivery_order.doc_no', read_only=True)
    device_code = serializers.CharField(source='device.code', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    source_display = serializers.CharField(source='get_source_display', read_only=True)
    operator_name = serializers.CharField(source='operator.username', read_only=True)

    class Meta:
        model = WeighTicket
        fields = [
            'id', 'ticket_no', 'delivery_order', 'delivery_doc_no', 'device',
            'device_code', 'plate_no', 'gross_weight', 'tare_weight', 'net_weight',
            'weigh_in_at', 'weigh_out_at', 'photos', 'source', 'source_display',
            'status', 'status_display', 'operator', 'operator_name', 'note',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['net_weight', 'created_at', 'updated_at']


class TransportOrderSerializer(serializers.ModelSerializer):
    delivery_doc_no = serializers.CharField(source='delivery_order.doc_no', read_only=True)
    carrier_name = serializers.CharField(source='carrier.name', read_only=True)
    plate_no = serializers.CharField(source='vehicle.plate_no', read_only=True)
    driver_name = serializers.CharField(source='driver.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    freight_bearer_display = serializers.CharField(
        source='get_freight_bearer_display', read_only=True,
    )

    class Meta:
        model = TransportOrder
        fields = [
            'id', 'doc_no', 'delivery_order', 'delivery_doc_no', 'carrier',
            'carrier_name', 'vehicle', 'plate_no', 'driver', 'driver_name',
            'freight_bearer', 'freight_bearer_display', 'freight_rate',
            'freight_amount', 'status', 'status_display', 'doc_status',
            'dispatched_at', 'delivered_at', 'settled_at', 'note',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['doc_no', 'created_at', 'updated_at']


class DeliveryOrderListSerializer(serializers.ModelSerializer):
    contract_no = serializers.CharField(source='contract.doc_no', read_only=True)
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    sku_name = serializers.CharField(source='sku.product.title', read_only=True)
    uom_symbol = serializers.CharField(source='uom.symbol', read_only=True)
    plan_period = serializers.CharField(source='plan.period', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    transport_mode_display = serializers.CharField(
        source='get_transport_mode_display', read_only=True,
    )

    class Meta:
        model = DeliveryOrder
        fields = [
            'id', 'doc_no', 'doc_date', 'contract', 'contract_no', 'plan',
            'plan_period', 'partner', 'partner_name', 'warehouse', 'warehouse_name',
            'sku', 'sku_code', 'sku_name', 'uom', 'uom_symbol', 'planned_qty',
            'planned_qty_base', 'actual_qty', 'qty_base', 'transport_mode',
            'transport_mode_display', 'status', 'status_display', 'doc_status',
            'dispatched_at', 'signed_at', 'note', 'created_at',
        ]
        read_only_fields = ['doc_no', 'created_at']


class DeliveryOrderSerializer(DeliveryOrderListSerializer):
    transport_orders = TransportOrderSerializer(many=True, read_only=True)
    weigh_tickets = WeighTicketSerializer(many=True, read_only=True)

    class Meta(DeliveryOrderListSerializer.Meta):
        fields = DeliveryOrderListSerializer.Meta.fields + [
            'load_place', 'unload_place', 'closed_at', 'updated_at',
            'transport_orders', 'weigh_tickets',
        ]


class VehicleSerializer(serializers.ModelSerializer):
    carrier_name = serializers.CharField(source='carrier.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Vehicle
        fields = [
            'id', 'carrier', 'carrier_name', 'plate_no', 'vehicle_type', 'max_load',
            'status', 'status_display', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class DriverSerializer(serializers.ModelSerializer):
    carrier_name = serializers.CharField(source='carrier.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Driver
        fields = [
            'id', 'carrier', 'carrier_name', 'name', 'phone', 'id_no_masked',
            'license_no', 'status', 'status_display', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class WeighbridgeDeviceSerializer(serializers.ModelSerializer):
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    protocol_display = serializers.CharField(source='get_protocol_display', read_only=True)

    class Meta:
        model = WeighbridgeDevice
        fields = [
            'id', 'code', 'name', 'protocol', 'protocol_display', 'endpoint',
            'adapter_code', 'warehouse', 'warehouse_name', 'is_active',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class DeliveryPlanWriteSerializer(serializers.Serializer):
    contract_id = serializers.IntegerField()
    period = serializers.CharField()
    planned_qty = serializers.DecimalField(max_digits=18, decimal_places=4)
    planned_date = serializers.DateField()
    note = serializers.CharField(required=False, allow_blank=True)


class DeliveryPlanUpdateSerializer(serializers.Serializer):
    period = serializers.CharField(required=False)
    planned_qty = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False,
    )
    planned_date = serializers.DateField(required=False)
    note = serializers.CharField(required=False, allow_blank=True)


class DeliveryOrderWriteSerializer(serializers.Serializer):
    contract_id = serializers.IntegerField()
    sku_id = serializers.IntegerField()
    warehouse_id = serializers.IntegerField()
    planned_qty = serializers.DecimalField(max_digits=18, decimal_places=4)
    uom_id = serializers.IntegerField(required=False, allow_null=True)
    plan_id = serializers.IntegerField(required=False, allow_null=True)
    doc_date = serializers.DateField(required=False, allow_null=True)
    transport_mode = serializers.ChoiceField(
        choices=TradeContract.DeliveryMode.choices, required=False,
    )
    load_place = serializers.CharField(required=False, allow_blank=True)
    unload_place = serializers.CharField(required=False, allow_blank=True)
    note = serializers.CharField(required=False, allow_blank=True)


class DeliveryOrderUpdateSerializer(serializers.Serializer):
    planned_qty = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False,
    )
    uom_id = serializers.IntegerField(required=False, allow_null=True)
    warehouse_id = serializers.IntegerField(required=False)
    plan_id = serializers.IntegerField(required=False, allow_null=True)
    doc_date = serializers.DateField(required=False)
    transport_mode = serializers.ChoiceField(
        choices=TradeContract.DeliveryMode.choices, required=False,
    )
    load_place = serializers.CharField(required=False, allow_blank=True)
    unload_place = serializers.CharField(required=False, allow_blank=True)
    note = serializers.CharField(required=False, allow_blank=True)


class VehicleWriteSerializer(serializers.Serializer):
    carrier_id = serializers.IntegerField()
    plate_no = serializers.CharField()
    vehicle_type = serializers.CharField(required=False, allow_blank=True)
    max_load = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, default=0,
    )
    status = serializers.ChoiceField(choices=Vehicle.Status.choices, required=False)


class DriverWriteSerializer(serializers.Serializer):
    carrier_id = serializers.IntegerField()
    name = serializers.CharField()
    phone = serializers.CharField(required=False, allow_blank=True)
    id_no_masked = serializers.CharField(required=False, allow_blank=True)
    license_no = serializers.CharField(required=False, allow_blank=True)
    status = serializers.ChoiceField(choices=Driver.Status.choices, required=False)


class TransportOrderWriteSerializer(serializers.Serializer):
    delivery_order_id = serializers.IntegerField()
    carrier_id = serializers.IntegerField()
    vehicle_id = serializers.IntegerField()
    driver_id = serializers.IntegerField()
    freight_rate = serializers.DecimalField(
        max_digits=18, decimal_places=6, required=False, default=0,
    )
    freight_bearer = serializers.ChoiceField(
        choices=TradeContract.FreightBearer.choices, required=False,
    )
    note = serializers.CharField(required=False, allow_blank=True)


class WeighbridgeDeviceWriteSerializer(serializers.Serializer):
    code = serializers.CharField()
    name = serializers.CharField()
    protocol = serializers.ChoiceField(
        choices=WeighbridgeDevice.Protocol.choices, required=False, default='http',
    )
    endpoint = serializers.CharField(required=False, allow_blank=True)
    adapter_code = serializers.CharField(required=False, allow_blank=True)
    warehouse_id = serializers.IntegerField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)


class WeighInWriteSerializer(serializers.Serializer):
    gross_weight = serializers.DecimalField(max_digits=18, decimal_places=4)
    device_id = serializers.IntegerField(required=False, allow_null=True)
    plate_no = serializers.CharField(required=False, allow_blank=True)
    ticket_no = serializers.CharField(required=False, allow_blank=True)
    weighed_at = serializers.DateTimeField(required=False, allow_null=True)


class WeighOutWriteSerializer(serializers.Serializer):
    tare_weight = serializers.DecimalField(max_digits=18, decimal_places=4)
    weighed_at = serializers.DateTimeField(required=False, allow_null=True)


class WeighTicketWriteSerializer(serializers.Serializer):
    delivery_order_id = serializers.IntegerField()
    gross_weight = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, allow_null=True,
    )
    tare_weight = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, allow_null=True,
    )
    ticket_no = serializers.CharField(required=False, allow_blank=True)
    plate_no = serializers.CharField(required=False, allow_blank=True)
    device_id = serializers.IntegerField(required=False, allow_null=True)
    photos = serializers.ListField(
        child=serializers.CharField(), required=False, allow_empty=True,
    )
    note = serializers.CharField(required=False, allow_blank=True)
    weighed_at = serializers.DateTimeField(required=False, allow_null=True)


class WeighbridgeCallbackSerializer(serializers.Serializer):
    device_code = serializers.CharField()
    plate_no = serializers.CharField(required=False, allow_blank=True)
    gross_weight = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, allow_null=True,
    )
    tare_weight = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, allow_null=True,
    )
    ticket_no = serializers.CharField(required=False, allow_blank=True)
    delivery_order_id = serializers.IntegerField(required=False, allow_null=True)
    photos = serializers.ListField(
        child=serializers.CharField(), required=False, allow_empty=True,
    )
    weighed_at = serializers.DateTimeField(required=False, allow_null=True)


class WeighbridgePollSerializer(serializers.Serializer):
    device_code = serializers.CharField()
    delivery_order_id = serializers.IntegerField()
    ticket_no = serializers.CharField(required=False, allow_blank=True)


class WeighbridgeSimulateSerializer(serializers.Serializer):
    """M6-6 模拟联调：poll 走模拟适配器队列，callback/manual 直接落磅单。"""

    mode = serializers.ChoiceField(
        choices=('poll', 'callback', 'manual'), required=False, default='poll',
    )
    device_code = serializers.CharField()
    delivery_order_id = serializers.IntegerField(required=False, allow_null=True)
    plate_no = serializers.CharField(required=False, allow_blank=True)
    gross_weight = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, allow_null=True,
    )
    tare_weight = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, allow_null=True,
    )
    ticket_no = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        mode = attrs.get('mode') or 'poll'
        if attrs.get('gross_weight') is None and attrs.get('tare_weight') is None:
            raise serializers.ValidationError('毛重与皮重不能同时为空')
        if mode == 'poll' and not attrs.get('delivery_order_id'):
            raise serializers.ValidationError('poll 模式必须提供 delivery_order_id')
        if mode == 'callback' and not (
            attrs.get('delivery_order_id') or attrs.get('plate_no')
        ):
            raise serializers.ValidationError(
                'callback 模式必须提供 delivery_order_id 或 plate_no',
            )
        if mode == 'manual' and not attrs.get('delivery_order_id'):
            raise serializers.ValidationError('manual 模式必须提供 delivery_order_id')
        return attrs


# ---------------------------------------------------------------------------
# M6-3 T3：质检 / 结算 / 运费结算
# ---------------------------------------------------------------------------

class QualityStandardSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    sku_name = serializers.CharField(source='sku.product.title', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)

    class Meta:
        model = QualityStandard
        fields = [
            'id', 'name', 'version', 'sku', 'sku_code', 'sku_name', 'category',
            'category_name', 'indicators', 'is_active', 'note', 'created_by_name',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class QualityInspectionSerializer(serializers.ModelSerializer):
    delivery_doc_no = serializers.CharField(source='delivery_order.doc_no', read_only=True)
    contract_no = serializers.CharField(
        source='delivery_order.contract.doc_no', read_only=True,
    )
    sku_code = serializers.CharField(source='delivery_order.sku.code', read_only=True)
    standard_name = serializers.CharField(source='standard.name', read_only=True)
    inspector_name = serializers.CharField(source='inspector.username', read_only=True)
    conclusion_display = serializers.CharField(
        source='get_conclusion_display', read_only=True,
    )
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = QualityInspection
        fields = [
            'id', 'inspection_no', 'delivery_order', 'delivery_doc_no', 'contract_no',
            'sku_code', 'standard', 'standard_name', 'sample_no', 'inspector',
            'inspector_name', 'inspected_at', 'results', 'conclusion',
            'conclusion_display', 'adjust_amount', 'status', 'status_display',
            'note', 'created_at', 'updated_at',
        ]
        read_only_fields = ['inspection_no', 'adjust_amount', 'created_at', 'updated_at']


class QualityStandardWriteSerializer(serializers.Serializer):
    name = serializers.CharField()
    version = serializers.CharField(required=False, allow_blank=True)
    sku_id = serializers.IntegerField(required=False, allow_null=True)
    category_id = serializers.IntegerField(required=False, allow_null=True)
    indicators = serializers.ListField(
        child=serializers.DictField(), required=False, allow_empty=True,
    )
    is_active = serializers.BooleanField(required=False)
    note = serializers.CharField(required=False, allow_blank=True)


class QualityStandardFromPresetSerializer(serializers.Serializer):
    preset_key = serializers.CharField()
    name = serializers.CharField(required=False, allow_blank=True)
    version = serializers.CharField(required=False, allow_blank=True)
    sku_id = serializers.IntegerField(required=False, allow_null=True)
    category_id = serializers.IntegerField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)
    note = serializers.CharField(required=False, allow_blank=True)


class QualityInspectionWriteSerializer(serializers.Serializer):
    delivery_order_id = serializers.IntegerField()
    standard_id = serializers.IntegerField(required=False, allow_null=True)
    sample_no = serializers.CharField(required=False, allow_blank=True)
    results = serializers.ListField(
        child=serializers.DictField(), required=False, allow_empty=True,
    )
    conclusion = serializers.ChoiceField(
        choices=QualityInspection.Conclusion.choices, required=False,
    )
    inspector_id = serializers.IntegerField(required=False, allow_null=True)
    inspected_at = serializers.DateTimeField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True)


class QualityInspectionUpdateSerializer(serializers.Serializer):
    standard_id = serializers.IntegerField(required=False, allow_null=True)
    sample_no = serializers.CharField(required=False, allow_blank=True)
    results = serializers.ListField(
        child=serializers.DictField(), required=False, allow_empty=True,
    )
    conclusion = serializers.ChoiceField(
        choices=QualityInspection.Conclusion.choices, required=False,
    )
    note = serializers.CharField(required=False, allow_blank=True)


class QualityConfirmSerializer(serializers.Serializer):
    qty = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, allow_null=True,
    )
    price = serializers.DecimalField(
        max_digits=18, decimal_places=6, required=False, allow_null=True,
    )


class SettlementLineSerializer(serializers.ModelSerializer):
    delivery_doc_no = serializers.CharField(
        source='delivery_order.doc_no', read_only=True,
    )
    ticket_no = serializers.CharField(source='weigh_ticket.ticket_no', read_only=True)
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    sku_name = serializers.CharField(source='sku.product.title', read_only=True)
    uom_symbol = serializers.CharField(source='settlement.uom.symbol', read_only=True)

    class Meta:
        model = SettlementLine
        fields = [
            'id', 'line_no', 'delivery_order', 'delivery_doc_no', 'weigh_ticket',
            'ticket_no', 'sku', 'sku_code', 'sku_name', 'uom_symbol', 'qty',
            'price', 'amount', 'quality_adjust', 'note',
        ]
        read_only_fields = fields


class SettlementListSerializer(serializers.ModelSerializer):
    contract_no = serializers.CharField(source='contract.doc_no', read_only=True)
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    uom_symbol = serializers.CharField(source='uom.symbol', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    invoice_no = serializers.CharField(source='invoice.doc_no', read_only=True)
    doc_status_display = serializers.CharField(
        source='get_doc_status_display', read_only=True,
    )

    class Meta:
        model = Settlement
        fields = [
            'id', 'doc_no', 'doc_date', 'contract', 'contract_no', 'partner',
            'partner_name', 'currency', 'currency_code', 'uom', 'uom_symbol',
            'period', 'qty', 'avg_price', 'amount', 'quality_adjust',
            'freight_adjust', 'freight_deduction', 'other_adjust', 'final_amount',
            'over_tolerance', 'status', 'status_display', 'doc_status',
            'doc_status_display', 'invoice', 'invoice_no', 'confirmed_at',
            'invoiced_at', 'received_at', 'closed_at', 'note', 'created_at',
        ]
        read_only_fields = [
            'doc_no', 'qty', 'avg_price', 'amount', 'quality_adjust',
            'freight_adjust', 'freight_deduction', 'final_amount',
            'over_tolerance', 'doc_status', 'invoice', 'confirmed_at',
            'invoiced_at', 'received_at', 'closed_at', 'created_at',
        ]


class SettlementSerializer(SettlementListSerializer):
    lines = SettlementLineSerializer(many=True, read_only=True)

    class Meta(SettlementListSerializer.Meta):
        fields = SettlementListSerializer.Meta.fields + ['lines', 'updated_at']


class SettlementWriteSerializer(serializers.Serializer):
    contract_id = serializers.IntegerField()
    delivery_order_ids = serializers.ListField(
        child=serializers.IntegerField(), allow_empty=False,
    )
    period = serializers.CharField(required=False, allow_blank=True)
    doc_date = serializers.DateField(required=False, allow_null=True)
    other_adjust = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, default=0,
    )
    note = serializers.CharField(required=False, allow_blank=True)


class SettlementUpdateSerializer(serializers.Serializer):
    period = serializers.CharField(required=False, allow_blank=True)
    doc_date = serializers.DateField(required=False)
    other_adjust = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False,
    )
    note = serializers.CharField(required=False, allow_blank=True)


class FreightSettlementSerializer(serializers.ModelSerializer):
    carrier_name = serializers.CharField(source='carrier.name', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    payable_code = serializers.CharField(source='payable.code', read_only=True)
    journal_no = serializers.CharField(source='journal.doc_no', read_only=True)
    journal_doc_status = serializers.CharField(
        source='journal.doc_status', read_only=True,
    )
    transport_order_nos = serializers.SerializerMethodField()

    class Meta:
        model = FreightSettlement
        fields = [
            'id', 'doc_no', 'doc_date', 'carrier', 'carrier_name', 'currency',
            'currency_code', 'period', 'amount', 'net_amount', 'tax_amount',
            'tax_rate', 'is_tax_inclusive', 'conversion_rate',
            'status', 'status_display',
            'payable', 'payable_code', 'journal', 'journal_no', 'journal_doc_status',
            'carrier_invoice_no', 'invoice_received_at',
            'transport_orders', 'transport_order_nos',
            'confirmed_at', 'paid_at', 'note', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'doc_no', 'amount', 'net_amount', 'tax_amount', 'payable', 'journal',
            'transport_orders', 'confirmed_at', 'paid_at', 'created_at', 'updated_at',
        ]

    def get_transport_order_nos(self, obj):
        return list(obj.transport_orders.values_list('doc_no', flat=True))


class FreightSettlementWriteSerializer(serializers.Serializer):
    carrier_id = serializers.IntegerField()
    transport_order_ids = serializers.ListField(
        child=serializers.IntegerField(), allow_empty=False,
    )
    period = serializers.CharField(required=False, allow_blank=True)
    doc_date = serializers.DateField(required=False, allow_null=True)
    currency_id = serializers.IntegerField(required=False, allow_null=True)
    tax_rate = serializers.DecimalField(
        max_digits=6, decimal_places=4, required=False, allow_null=True,
        min_value=Decimal('0'), max_value=Decimal('100'),
    )
    is_tax_inclusive = serializers.BooleanField(required=False)
    conversion_rate = serializers.DecimalField(
        max_digits=18, decimal_places=8, required=False, allow_null=True,
        min_value=Decimal('0'),
    )
    note = serializers.CharField(required=False, allow_blank=True)


# ---------------------------------------------------------------------------
# T4 竞拍
# ---------------------------------------------------------------------------


class AuctionResultSerializer(serializers.ModelSerializer):
    winner_name = serializers.CharField(source='winner.name', read_only=True)
    contract_no = serializers.CharField(source='contract.doc_no', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    lot_no = serializers.IntegerField(source='lot.line_no', read_only=True)

    class Meta:
        model = AuctionResult
        fields = [
            'id', 'lot', 'lot_no', 'winner', 'winner_name', 'deal_price',
            'deal_qty', 'contract', 'contract_no', 'status', 'status_display',
            'awarded_at',
        ]


class AuctionLotSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    sku_name = serializers.CharField(source='sku.product.title', read_only=True)
    uom_symbol = serializers.CharField(source='uom.symbol', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    bids_count = serializers.SerializerMethodField()
    current_price = serializers.SerializerMethodField()
    deposit_due = serializers.SerializerMethodField()
    result = AuctionResultSerializer(read_only=True)

    class Meta:
        model = AuctionLot
        fields = [
            'id', 'auction', 'line_no', 'sku', 'sku_code', 'sku_name', 'qty',
            'uom', 'uom_symbol', 'qty_base', 'start_price', 'min_increment',
            'buy_now_price', 'reserve_price', 'deposit_amount', 'deposit_due',
            'status', 'status_display', 'bids_count', 'current_price', 'result',
            'created_at', 'updated_at',
        ]

    def get_bids_count(self, obj):
        return obj.bids.count()

    def get_current_price(self, obj):
        best = obj.bids.order_by('-price', 'created_at', 'id').first()
        return str(best.price) if best is not None else str(obj.start_price)

    def get_deposit_due(self, obj):
        from . import services

        return str(services.auction_lot_deposit(obj))


class AuctionDepositSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    lot_no = serializers.CharField(source='lot.line_no', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = AuctionDeposit
        fields = [
            'id', 'auction', 'lot', 'lot_no', 'partner', 'partner_name', 'amount',
            'status', 'status_display', 'paid_at', 'refunded_at', 'note',
            'created_at', 'updated_at',
        ]


class AuctionBidSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = AuctionBid
        fields = [
            'id', 'lot', 'partner', 'partner_name', 'price', 'qty', 'deposit',
            'status', 'status_display', 'created_by', 'created_at',
        ]


class AuctionListSerializer(serializers.ModelSerializer):
    mode_display = serializers.CharField(source='get_mode_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    lot_count = serializers.SerializerMethodField()
    sold_count = serializers.SerializerMethodField()

    class Meta:
        model = Auction
        fields = [
            'id', 'code', 'title', 'mode', 'mode_display', 'start_at', 'end_at',
            'currency', 'currency_code', 'deposit_ratio',
            'extension_window_minutes', 'extension_minutes', 'status',
            'status_display', 'lot_count', 'sold_count', 'note', 'published_at',
            'closed_at', 'awarded_at', 'created_at', 'updated_at',
        ]

    def get_lot_count(self, obj):
        return obj.lots.count()

    def get_sold_count(self, obj):
        return obj.lots.filter(status=AuctionLot.Status.SOLD).count()


class AuctionSerializer(AuctionListSerializer):
    lots = AuctionLotSerializer(many=True, read_only=True)
    auction_deposits = AuctionDepositSerializer(many=True, read_only=True)

    class Meta(AuctionListSerializer.Meta):
        fields = AuctionListSerializer.Meta.fields + ['lots', 'auction_deposits']


class AuctionWriteSerializer(serializers.Serializer):
    title = serializers.CharField()
    mode = serializers.ChoiceField(choices=Auction.Mode.choices, required=False)
    start_at = serializers.DateTimeField()
    end_at = serializers.DateTimeField()
    currency_id = serializers.IntegerField()
    deposit_ratio = serializers.DecimalField(
        max_digits=7, decimal_places=4, required=False, allow_null=True,
    )
    extension_window_minutes = serializers.IntegerField(
        required=False, allow_null=True, min_value=0,
    )
    extension_minutes = serializers.IntegerField(
        required=False, allow_null=True, min_value=0,
    )
    note = serializers.CharField(required=False, allow_blank=True)
    lots = serializers.ListField(child=serializers.DictField(), allow_empty=False)


class AuctionUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(required=False)
    mode = serializers.ChoiceField(choices=Auction.Mode.choices, required=False)
    start_at = serializers.DateTimeField(required=False)
    end_at = serializers.DateTimeField(required=False)
    currency_id = serializers.IntegerField(required=False)
    deposit_ratio = serializers.DecimalField(
        max_digits=7, decimal_places=4, required=False,
    )
    extension_window_minutes = serializers.IntegerField(
        required=False, min_value=0,
    )
    extension_minutes = serializers.IntegerField(required=False, min_value=0)
    note = serializers.CharField(required=False, allow_blank=True)


class AuctionLotWriteSerializer(serializers.Serializer):
    sku_id = serializers.IntegerField()
    qty = serializers.DecimalField(max_digits=18, decimal_places=4)
    uom_id = serializers.IntegerField(required=False, allow_null=True)
    start_price = serializers.DecimalField(max_digits=18, decimal_places=6)
    min_increment = serializers.DecimalField(
        max_digits=18, decimal_places=6, required=False, allow_null=True,
    )
    buy_now_price = serializers.DecimalField(
        max_digits=18, decimal_places=6, required=False, allow_null=True,
    )
    reserve_price = serializers.DecimalField(
        max_digits=18, decimal_places=6, required=False, allow_null=True,
    )
    deposit_amount = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, allow_null=True,
    )
    line_no = serializers.IntegerField(required=False, allow_null=True)


class AuctionBidWriteSerializer(serializers.Serializer):
    partner_id = serializers.IntegerField()
    price = serializers.DecimalField(max_digits=18, decimal_places=6)
    qty = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, allow_null=True,
    )


class AuctionDepositWriteSerializer(serializers.Serializer):
    lot_id = serializers.IntegerField()
    partner_id = serializers.IntegerField()
    amount = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, allow_null=True,
    )
    note = serializers.CharField(required=False, allow_blank=True)


class PriceAdjustmentLineSerializer(serializers.ModelSerializer):
    delivery_doc_no = serializers.CharField(
        source='delivery_order.doc_no', read_only=True,
    )
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    sku_name = serializers.CharField(source='sku.product.title', read_only=True)

    class Meta:
        model = PriceAdjustmentLine
        fields = [
            'id', 'line_no', 'settlement_line', 'delivery_order',
            'delivery_doc_no', 'sku', 'sku_code', 'sku_name', 'qty',
            'provisional_price', 'final_price', 'price_amount',
            'quality_delta', 'amount', 'note',
        ]
        read_only_fields = fields


class PriceAdjustmentListSerializer(serializers.ModelSerializer):
    contract_no = serializers.CharField(source='contract.doc_no', read_only=True)
    settlement_no = serializers.CharField(source='settlement.doc_no', read_only=True)
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True)
    uom_symbol = serializers.CharField(source='uom.symbol', read_only=True)
    index_code = serializers.CharField(source='price_index.code', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    invoice_no = serializers.CharField(source='invoice.doc_no', read_only=True)
    doc_status_display = serializers.CharField(
        source='get_doc_status_display', read_only=True,
    )

    class Meta:
        model = PriceAdjustment
        fields = [
            'id', 'doc_no', 'doc_date', 'contract', 'contract_no', 'settlement',
            'settlement_no', 'partner', 'partner_name', 'currency',
            'currency_code', 'uom', 'uom_symbol', 'price_index', 'index_code',
            'period', 'window_start', 'window_end', 'qty', 'provisional_price',
            'final_price', 'amount', 'status', 'status_display', 'doc_status',
            'doc_status_display', 'invoice', 'invoice_no', 'confirmed_at',
            'invoiced_at', 'closed_at', 'note', 'created_at',
        ]
        read_only_fields = [
            'doc_no', 'contract', 'settlement', 'partner', 'currency', 'uom',
            'price_index', 'period', 'window_start', 'window_end', 'qty',
            'provisional_price', 'final_price', 'amount', 'doc_status',
            'invoice', 'confirmed_at', 'invoiced_at', 'closed_at', 'created_at',
        ]


class PriceAdjustmentSerializer(PriceAdjustmentListSerializer):
    lines = PriceAdjustmentLineSerializer(many=True, read_only=True)

    class Meta(PriceAdjustmentListSerializer.Meta):
        fields = PriceAdjustmentListSerializer.Meta.fields + ['lines', 'updated_at']


class PriceAdjustmentWriteSerializer(serializers.Serializer):
    settlement_id = serializers.IntegerField()
    doc_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True)


class PriceAdjustmentUpdateSerializer(serializers.Serializer):
    doc_date = serializers.DateField(required=False)
    note = serializers.CharField(required=False, allow_blank=True)


class GeneratePlansWriteSerializer(serializers.Serializer):
    start_period = serializers.CharField(required=False, allow_blank=True)
    end_period = serializers.CharField(required=False, allow_blank=True)
    monthly_qty = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, allow_null=True,
    )
    note = serializers.CharField(required=False, allow_blank=True)
