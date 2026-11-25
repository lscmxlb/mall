from decimal import Decimal

from .models import WaterProductConfig
from .services import outstanding_deposit_count

DELIVERY_TYPE_PICKUP = 1
DELIVERY_TYPE_DELIVERY = 2

WATER_PACKAGE_TYPES = (1, 2)


def _line_buckets(config, quantity):
    total = config.total_buckets or (config.buy_count + config.give_buckets)
    return max(total, 1) * max(quantity, 1)


def quote_water_order(user, items, *, delivery_type=DELIVERY_TYPE_DELIVERY, deposit_count=None):
    """按订单商品汇总水业务桶数、押金与配送费。

    items: [{'product': Product, 'quantity': int}]；仅启用且类型为水票/套餐的商品参与。
    """
    product_ids = [item['product'].pk for item in items if item.get('product') is not None]
    configs = {
        config.product_id: config
        for config in WaterProductConfig.objects.filter(
            product_id__in=product_ids, status=True,
            water_type__in=WATER_PACKAGE_TYPES,
        ).select_related('product', 'base_product')
    }
    base_ids = {config.base_product_id for config in configs.values() if config.base_product_id}
    base_configs = {
        config.product_id: config
        for config in WaterProductConfig.objects.filter(product_id__in=base_ids)
    }

    lines = []
    total_buckets = 0
    for item in items:
        product = item.get('product')
        quantity = int(item.get('quantity') or 1)
        if product is None:
            continue
        config = configs.get(product.pk)
        if config is None:
            continue
        buckets = _line_buckets(config, quantity)
        total_buckets += buckets
        base_config = base_configs.get(config.base_product_id) or config
        lines.append({
            'product_id': product.pk,
            'product_name': product.title,
            'config': config,
            'base_config': base_config,
            'quantity': quantity,
            'buckets': buckets,
        })

    if not lines:
        return {
            'is_water': False,
            'delivery_type': delivery_type,
            'total_buckets': 0,
            'paid_deposit_buckets': 0,
            'needed_deposit_buckets': 0,
            'deposit_count': 0,
            'deposit_price': '0.00',
            'deposit_amount': Decimal('0.00'),
            'delivery_fee': Decimal('0.00'),
            'min_delivery_buckets': 0,
            'allow_pickup': False,
            'items': [],
        }

    delivery_type = int(delivery_type or DELIVERY_TYPE_DELIVERY)
    is_delivery = delivery_type == DELIVERY_TYPE_DELIVERY
    paid_deposit = outstanding_deposit_count(user)['remaining'] if user else 0
    remaining_paid = paid_deposit

    needed_total = 0
    for line in lines:
        covered = min(line['buckets'], remaining_paid)
        remaining_paid -= covered
        line['needed_buckets'] = line['buckets'] - covered
        line['deposit_price'] = line['base_config'].deposit_price or Decimal('0.00')
        needed_total += line['needed_buckets'] if line['base_config'].is_bucket_deposit else 0

    if not is_delivery:
        selected = 0
    elif deposit_count is None:
        selected = needed_total
    else:
        try:
            requested = int(deposit_count)
        except (TypeError, ValueError):
            raise ValueError('押金桶数不正确')
        selected = max(0, min(requested, needed_total))

    left = selected
    deposit_amount = Decimal('0.00')
    for line in lines:
        line_needed = line['needed_buckets'] if line['base_config'].is_bucket_deposit else 0
        take = min(left, line_needed)
        line['deposit_count'] = take
        line['deposit_amount'] = (line['deposit_price'] * take).quantize(Decimal('0.01'))
        deposit_amount += line['deposit_amount']
        left -= take

    max_once_fee = Decimal('0.00')
    extra_fee = Decimal('0.00')
    min_delivery = 0
    allow_pickup = True
    for line in lines:
        config = line['base_config']
        min_delivery = max(min_delivery, config.min_delivery_buckets or 0)
        allow_pickup = allow_pickup and config.allow_pickup
        fee = config.delivery_fee or Decimal('0.00')
        if not fee:
            continue
        if config.delivery_fee_once:
            max_once_fee = max(max_once_fee, fee)
        else:
            extra_fee += fee * line['quantity']

    delivery_fee = (max_once_fee + extra_fee).quantize(Decimal('0.01')) if is_delivery else Decimal('0.00')

    deposit_prices = {line['deposit_price'] for line in lines if line['base_config'].is_bucket_deposit}
    if len(deposit_prices) == 1:
        display_price = next(iter(deposit_prices))
    else:
        display_price = max(deposit_prices, default=Decimal('0.00'))

    return {
        'is_water': True,
        'delivery_type': delivery_type,
        'total_buckets': total_buckets,
        'paid_deposit_buckets': min(paid_deposit, total_buckets),
        'needed_deposit_buckets': needed_total,
        'deposit_count': selected,
        'deposit_price': str(display_price.quantize(Decimal('0.01'))),
        'deposit_amount': deposit_amount,
        'delivery_fee': delivery_fee,
        'min_delivery_buckets': min_delivery,
        'allow_pickup': allow_pickup,
        'items': [
            {
                'product_id': line['product_id'],
                'product_name': line['product_name'],
                'buy_count': line['config'].buy_count,
                'give_buckets': line['config'].give_buckets,
                'total_buckets': line['buckets'],
                'expire_days': line['base_config'].expire_days,
                'deposit_price': str(line['deposit_price'].quantize(Decimal('0.01'))),
                'needed_buckets': line['needed_buckets'],
                'deposit_count': line['deposit_count'],
            }
            for line in lines
        ],
    }

def validate_water_delivery(quote, delivery_type):
    if not quote['is_water']:
        return
    if delivery_type == DELIVERY_TYPE_PICKUP and not quote['allow_pickup']:
        raise ValueError('该水商品不支持网点自提')
    if (
        delivery_type == DELIVERY_TYPE_DELIVERY
        and quote['min_delivery_buckets']
        and quote['total_buckets'] < quote['min_delivery_buckets']
    ):
        raise ValueError(
            f'配送需满 {quote["min_delivery_buckets"]} 桶，当前共 {quote["total_buckets"]} 桶'
        )