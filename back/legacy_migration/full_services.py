"""旧库全量业务数据导入。

覆盖主数据、登录绑定、订单/支付/退款、配送、四本账、储值卡、分销与分账。
所有实体通过 LegacyIdMap 建立旧 ID 到新 ID 的映射，重复执行幂等。
"""

import json
import os
from collections import defaultdict
from datetime import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from authentication.models import LoginAlias, WechatBinding
from content.models import Category, MediaFile
from distribution.models import (
    BrokerageDebt,
    BrokerageFrozen,
    BrokerageLog,
    BrokerageRule,
    SalesmanAccount,
    SpreadApply,
    SpreadRelation,
)
from distribution.services import available_balance
from legacy_migration.models import LegacyIdMap
from legacy_migration.services import (
    ImportContext, _as_date, _as_decimal, _as_dt, _as_int, _import_product_configs,
    import_water_ledgers,
)
from legacy_migration.sql_dump import load_dump
from orders.models import (
    Channel, MallOrder, Order, OrderItem, Payment, Refund, StoreOrder,
)
from products.models import GoodsSpecType, GoodsSpecValue, Product, ProductImage, Sku
from regions.models import Region, RegionStore
from roles.services import default_org
from stored_card.models import StoredCardFace
from store.models import Store
from users.models import UserAddress
from users.models_p1 import UserIntegralLog
from water.models import (
    BucketDeposit, BucketInstance, BucketLifecycleLog, BucketState, HolderType,
    TicketAccount, WaterProductConfig,
)
from water_delivery.models import (
    DeliveryMan, DeliveryOrder, DeliveryOrderMan, LogisticsCompany, Vehicle,
    VehicleIncomeLog, VehicleInventory, VehicleLocation, VehicleRoutePoint,
)
from water_orders.models import WaterOrderDetail
from water_split.models import (
    AccountType, CompanyBalance, DepositCustody, FundPool, SplitAccount, SplitOrder,
    SplitRecord, SplitRefundLog, SplitRule, SplitRuleItem,
)

User = get_user_model()

TABLES = (
    'eb_user', 'eb_user_address', 'eb_wechat_user',
    'eb_water_region', 'eb_system_store', 'eb_store_category',
    'eb_store_product', 'eb_store_product_cate', 'eb_store_product_attr', 'eb_store_product_attr_value',
    'eb_store_order', 'eb_store_order_cart_info',
    'eb_logistics_company', 'eb_water_delivery_man', 'eb_vehicle',
    'eb_water_delivery_order', 'eb_water_delivery_order_man',
    'eb_water_ticket_account', 'eb_water_ticket_log',
    'eb_water_bucket_deposit', 'eb_water_deposit_log',
    'eb_water_bucket_credit', 'eb_water_bucket_debt', 'eb_water_product_config',
    'eb_water_ticket_verify',
    'eb_stored_card_face', 'eb_stored_card_batch', 'eb_stored_card',
    'eb_stored_card_reward',
    'eb_user_spread', 'eb_user_brokerage', 'eb_user_brokerage_debt',
    'eb_user_brokerage_frozen', 'eb_division_brokerage_rule', 'eb_spread_apply',
    'eb_split_account', 'eb_split_fund_pool', 'eb_split_rule', 'eb_split_rule_item',
    'eb_split_order', 'eb_split_record', 'eb_split_deposit_custody',
    'eb_split_refund_log', 'eb_split_company_balance',
    'eb_vehicle_inventory', 'eb_vehicle_route_point', 'eb_vehicle_location',
    'eb_vehicle_income_log',
    'eb_user_invoice', 'eb_water_invoice', 'eb_water_invoice_order',
    'eb_store_order_invoice', 'eb_water_stocktake', 'eb_water_stocktake_item',
    'eb_water_store_transfer', 'eb_water_store_transfer_item',
    'eb_water_store_wallet', 'eb_store_water_wallet_withdraw',
    'eb_water_bucket_refund', 'eb_water_ticket_refund', 'eb_water_delivery_fee',
    'eb_store_water_inventory', 'eb_water_stock_movement',
    'eb_water_bucket_reconcile_log', 'eb_water_bucket_baseline',
    'eb_water_sms_log', 'eb_water_wallet_log',
)

LEGACY_MEDIA_BASE = os.environ.get(
    'LEGACY_MEDIA_BASE_URL', 'https://api.yitonghaoshui.com',
).rstrip('/')


def _trunc(value, limit, default=''):
    text = '' if value is None else str(value).strip()
    if not text:
        text = default
    return text[:limit]


def _ts(value):
    if value in (None, '', 0, '0'):
        return None
    if isinstance(value, datetime):
        return _as_dt(value)
    try:
        stamp = int(value)
    except (TypeError, ValueError):
        return _as_dt(value)
    if stamp <= 0:
        return None
    return datetime.fromtimestamp(stamp, tz=timezone.get_current_timezone())


def _json_value(value, default):
    if value in (None, ''):
        return default
    if isinstance(value, (dict, list)):
        return value
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        return default
    return parsed if isinstance(parsed, type(default)) else default


def _media_url(path):
    text = str(path or '').strip()
    if not text:
        return ''
    if text.startswith('http://') or text.startswith('https://'):
        return text
    return f'{LEGACY_MEDIA_BASE}/{text.lstrip("/")}'


def _bool(value):
    return bool(_as_int(value))


def _existing(entity, legacy_id, model):
    mapping = LegacyIdMap.objects.filter(entity=entity, legacy_id=str(legacy_id)).first()
    return model.objects.filter(pk=mapping.target_id).first() if mapping else None


def _write_times(obj, created=None, updated=None):
    if obj is None or not getattr(obj, 'pk', None):
        return
    fields = {}
    if created is not None:
        fields['created_at'] = created
    if updated is not None and hasattr(obj, 'updated_at'):
        fields['updated_at'] = updated
    if fields:
        type(obj).objects.filter(pk=obj.pk).update(**fields)


def _upsert(ctx, key, entity, legacy_id, model, defaults, *, created=None, updated=None):
    target = _existing(entity, legacy_id, model)
    if target is None:
        target = model.objects.create(**defaults)
        ctx.bump(key, 'created')
    else:
        for field, value in defaults.items():
            setattr(target, field, value)
        target.save()
        ctx.bump(key, 'updated')
    ctx.bind(entity, legacy_id, target.pk)
    _write_times(target, created, updated)
    return target


def _import_regions(ctx, rows):
    for row in rows:
        region = _upsert(
            ctx, 'regions', 'regions.region', row.get('id'), Region,
            {
                'name': _trunc(row.get('name'), 50, f"Legacy {row.get('id')}"),
                'code': f"LEGACY-R{row.get('id')}",
                'cities': _json_value(row.get('cities'), []),
                'is_default': _bool(row.get('is_default')),
                'split_account_id': _as_int(row.get('split_account_id')),
                'deposit_custodian_account_id': _as_int(row.get('deposit_custodian_account_id')),
                'ysepay_merc_id': _trunc(row.get('ysepay_merc_id'), 64),
                'split_open': _bool(row.get('split_open')),
                'split_fee_merc_id': _trunc(row.get('split_fee_merc_id'), 64),
                'status': _bool(row.get('status')),
                'remark': _trunc(row.get('remark'), 255),
            },
            created=_as_dt(row.get('create_time')),
            updated=_as_dt(row.get('update_time')),
        )
        ctx._region_defaults = getattr(ctx, '_region_defaults', {})
        ctx._region_defaults[region.pk] = _as_int(row.get('default_store_id'))


def _unique_username(candidate, exclude_pk=None):
    """auth.User 只有 username 可用，优先让手机号成为登录名。"""
    base = (candidate or '').strip()[:140]
    if not base:
        base = 'legacy-user'
    username = base
    suffix = 1
    while User.objects.filter(username=username).exclude(pk=exclude_pk).exists():
        username = f'{base}_{suffix}'[:150]
        suffix += 1
    return username


def _import_users(ctx, rows):
    for row in rows:
        legacy_id = row.get('uid')
        phone = _trunc(row.get('phone'), 20)
        account = _trunc(row.get('account'), 150)
        user = _existing('legacy.user', legacy_id, User)
        # AUTH_USER_MODEL 是 auth.User：没有 phone 字段，因此把手机号优先落为 username，
        # 同时保留 first_name 供短信登录兜底查找。
        preferred = phone or account or f'legacy_{legacy_id}'
        if user is None:
            user = User(username=_unique_username(preferred))
            action = 'created'
        else:
            user.username = _unique_username(preferred, exclude_pk=user.pk)
            action = 'updated'

        nickname = _trunc(row.get('nickname'), 100)
        real_name = _trunc(row.get('real_name'), 100)
        pwd = str(row.get('pwd') or '')
        user.first_name = _trunc(real_name or nickname or phone, 150)
        user.last_name = ''
        user.email = ''
        user.is_active = _bool(row.get('status')) and not _bool(row.get('is_del'))
        user.is_staff = _bool(row.get('is_staff'))
        if pwd:
            # 旧库为 32 位无盐 MD5，Django 内置 unsalted_md5 可直接校验，登录后自动升级。
            user.password = pwd
        elif not user.pk:
            user.set_unusable_password()
        joined = _ts(row.get('add_time'))
        if joined:
            user.date_joined = joined
        last_login = _ts(row.get('last_time'))
        if last_login:
            user.last_login = last_login
        user.save()
        ctx.bind('legacy.user', legacy_id, user.pk)
        ctx.bump('users', action)


def _import_login_aliases(ctx, rows):
    candidates = defaultdict(list)
    for row in rows:
        uid = _as_int(row.get('uid'))
        user = ctx.user(uid)
        if user is None:
            continue
        for field in ('account', 'phone'):
            alias = _trunc(row.get(field), 150)
            if alias:
                candidates[alias].append((uid, user.username == alias, user))
    for alias, entries in candidates.items():
        exact = next((user for _, is_exact, user in entries if is_exact), None)
        target = exact or min(entries, key=lambda item: item[0])[2]
        _, created = LoginAlias.objects.update_or_create(
            alias=alias, defaults={'user': target, 'source': 'legacy'},
        )
        ctx.bump('login_aliases', 'created' if created else 'updated')


def _import_integral_openings(ctx, rows):
    for row in rows:
        value = _as_int(row.get('integral'), 0)
        if value == 0:
            continue
        user = ctx.user(row.get('uid'))
        if user is None:
            ctx.bump('user_integrals', 'skipped')
            continue
        log = _existing('legacy.integral', row.get('uid'), UserIntegralLog)
        defaults = {
            'user': user,
            'type': 'admin_adjust',
            'source': 'other',
            'amount': value,
            'balance': value,
            'locked': 0,
            'reason': '旧系统积分余额迁移',
        }
        if log is None:
            log = UserIntegralLog.objects.create(**defaults)
            ctx.bump('user_integrals', 'created')
        else:
            for field, value_ in defaults.items():
                setattr(log, field, value_)
            log.save()
            ctx.bump('user_integrals', 'updated')
        ctx.bind('legacy.integral', row.get('uid'), log.pk)


def _reconcile_brokerage_balances(ctx, rows):
    """让新库可提现佣金与旧库 brokerage_price 对齐。"""
    for row in rows:
        uid = row.get('uid')
        target = _as_decimal(row.get('brokerage_price'), '0')
        user = ctx.user(uid)
        if user is None:
            continue
        existing = _existing('legacy.brokerage_adjust', uid, BrokerageLog)
        if existing is None:
            existing = BrokerageLog.objects.filter(
                user=user, source_type='legacy_adjust', source_id=_as_int(uid),
            ).first()
        adjusted = existing.number if existing is not None else Decimal('0')
        base = available_balance(user) - adjusted
        desired = target - base
        if existing is None and abs(desired) < Decimal('0.01'):
            continue
        defaults = {
            'user': user,
            'link_id': '',
            'log_type': 3,
            'title': '旧系统佣金余额校准',
            'number': desired,
            'balance': target,
            'pm': 1 if desired >= 0 else 0,
            'mark': f'旧库可提现余额 {target}',
            'status': 1,
            'take': True,
            'frozen_time': None,
            'source_type': 'legacy_adjust',
            'source_id': _as_int(uid),
            'order_sn': '',
        }
        if existing is None:
            existing = BrokerageLog.objects.create(**defaults)
            ctx.bump('brokerage_adjustments', 'created')
        else:
            for field, value in defaults.items():
                setattr(existing, field, value)
            existing.save()
            ctx.bump('brokerage_adjustments', 'updated')
        ctx.bind('legacy.brokerage_adjust', uid, existing.pk)


def _ensure_referenced_users(ctx, table_rows):
    """旧库存在主表已删但业务表仍引用的 UID（如测试用户 888001），补占位用户保数据。"""
    for rows in table_rows:
        for row in rows:
            uid = _as_int(row.get('uid'))
            if uid <= 0 or ctx.user(uid) is not None:
                continue
            user = User(
                username=_unique_username(f'legacy_{uid}'),
                first_name=f'旧系统用户 {uid}'[:150],
                is_active=False,
                is_staff=False,
            )
            user.set_unusable_password()
            user.save()
            ctx.bind('legacy.user', uid, user.pk)
            ctx._users[str(uid)] = user
            ctx.bump('users', 'created')


def _import_wechat_bindings(ctx, rows):
    for row in rows:
        openid = _trunc(row.get('openid'), 64)
        if not openid:
            ctx.bump('wechat_bindings', 'skipped')
            continue
        user = ctx.user(row.get('uid')) if _as_int(row.get('uid')) > 0 else None
        if user is None:
            # uid=0 是未绑定用户的游客 openid，不生成占位用户。
            ctx.bump('wechat_bindings', 'skipped')
            continue
        binding, created = WechatBinding.objects.update_or_create(
            openid=openid,
            defaults={
                'user': user,
                'unionid': _trunc(row.get('unionid'), 64),
                'session_key': _trunc(row.get('session_key'), 128),
            },
        )
        ctx.bump('wechat_bindings', 'created' if created else 'updated')
        _write_times(binding, _ts(row.get('add_time')))


def _import_addresses(ctx, rows):
    for row in rows:
        user = ctx.user(row.get('uid'))
        if user is None:
            ctx.bump('user_addresses', 'skipped')
            continue
        _upsert(
            ctx, 'user_addresses', 'users.user_address', row.get('id'), UserAddress,
            {
                'user': user,
                'name': _trunc(row.get('real_name'), 100),
                'phone': _trunc(row.get('phone'), 20),
                'province': _trunc(row.get('province'), 50),
                'city': _trunc(row.get('city'), 50),
                'district': _trunc(row.get('district'), 50),
                'detail': _trunc(row.get('detail'), 300),
                'postal_code': _trunc(row.get('post_code'), 10),
                'is_default': _bool(row.get('is_default')),
                'is_active': not _bool(row.get('is_del')),
            },
            created=_ts(row.get('add_time')),
        )


def _import_stores(ctx, rows):
    for row in rows:
        region = _existing('regions.region', row.get('region_id'), Region)
        city = _trunc(region.name if region else '', 50)
        if region and isinstance(region.cities, list) and region.cities:
            city = _trunc(region.cities[0], 50)
        store = _upsert(
            ctx, 'stores', 'store.store', row.get('id'), Store,
            {
                'name': _trunc(row.get('name'), 200, f"Legacy Store {row.get('id')}"),
                'code': f"LEGACY-S{row.get('id')}",
                'phone': _trunc(row.get('phone'), 20),
                'province': '',
                'city': city,
                'district': '',
                'address': _trunc(row.get('detailed_address') or row.get('address'), 300),
                'latitude': _as_decimal(row.get('latitude'), '0') if str(row.get('latitude') or '').strip() else None,
                'longitude': _as_decimal(row.get('longitude'), '0') if str(row.get('longitude') or '').strip() else None,
                'business_hours': _trunc(row.get('day_time'), 200, '09:00-21:00'),
                'status': 'closed' if (_bool(row.get('is_del')) or not _bool(row.get('is_show'))) else 'open',
                'manager': '',
                'is_pickup_point': _as_int(row.get('store_type'), 1) != 2,
            },
            created=_ts(row.get('add_time')),
        )
        ctx._store_regions = getattr(ctx, '_store_regions', {})
        ctx._store_regions[store.pk] = _as_int(row.get('region_id'))


def _link_regions_and_stores(ctx, rows):
    for row in rows:
        store = _existing('store.store', row.get('id'), Store)
        if store is None:
            continue
        region = _existing('regions.region', row.get('region_id'), Region)
        if region is None:
            continue
        RegionStore.objects.update_or_create(
            region=region, store=store,
            defaults={'is_default': _bool(row.get('is_show')) and not _bool(row.get('is_del')), 'status': not _bool(row.get('is_del'))},
        )
    for region_id, store_id in getattr(ctx, '_region_defaults', {}).items():
        store = _existing('store.store', store_id, Store)
        if store is None:
            continue
        Region.objects.filter(pk=region_id).update(default_store=store)
        RegionStore.objects.filter(region_id=region_id, store=store).update(is_default=True)


def _import_categories(ctx, rows):
    for row in rows:
        _upsert(
            ctx, 'categories', 'store.category', row.get('id'), Category,
            {
                'name': _trunc(row.get('cate_name'), 100, f"Legacy Category {row.get('id')}"),
                'slug': f"legacy-store-cat-{row.get('id')}",
                'description': '',
            },
        )
    for row in rows:
        parent_id = _as_int(row.get('pid'))
        if parent_id <= 0:
            continue
        category = _existing('store.category', row.get('id'), Category)
        parent = _existing('store.category', parent_id, Category)
        if category and parent and category.parent_id != parent.pk:
            category.parent = parent
            category.save(update_fields=['parent'])


def _link_product_categories(ctx, rows):
    links = defaultdict(set)
    for row in rows:
        product = _existing('products.product', row.get('product_id'), Product)
        category = _existing('store.category', row.get('cate_id'), Category)
        if product is not None and category is not None:
            links[product.pk].add(category.pk)
    for product in Product.objects.filter(pk__in=links):
        product.categories.set(links[product.pk])


def _product_media(ctx, product, row):
    urls = []
    slider = _json_value(row.get('slider_image'), [])
    if isinstance(slider, list):
        urls.extend(slider)
    if row.get('image'):
        urls.append(row.get('image'))
    seen = set()
    media = None
    for index, path in enumerate(urls):
        url = _media_url(path)
        if not url or url in seen:
            continue
        seen.add(url)
        media_obj, _ = MediaFile.objects.get_or_create(
            external_url=url,
            defaults={
                'title': _trunc(product.title, 200),
                'file_type': 'image',
                'description': '旧系统商品图片',
            },
        )
        ProductImage.objects.update_or_create(
            product=product, image=media_obj,
            defaults={'is_primary': index == 0, 'sort_order': index},
        )
        if media is None:
            media = media_obj
    return media


def _import_products(ctx, rows, attr_rows, sku_rows):
    attrs_by_product = defaultdict(list)
    for row in attr_rows:
        attrs_by_product[_as_int(row.get('product_id'))].append(row)
    skus_by_product = defaultdict(list)
    for row in sku_rows:
        skus_by_product[_as_int(row.get('product_id'))].append(row)

    ctx.sku_map = {}
    for row in rows:
        legacy_id = row.get('id')
        title = _trunc(row.get('store_name'), 200, f"Legacy Product {legacy_id}")
        published = _bool(row.get('is_show')) and not _bool(row.get('is_del'))
        product = _upsert(
            ctx, 'products', 'products.product', legacy_id, Product,
            {
                'title': title,
                'slug': f'legacy-product-{legacy_id}',
                'summary': _trunc(row.get('store_info'), 2000, ''),
                'content': _trunc(row.get('store_info'), 200000, title),
                'status': 'published' if published else 'archived',
                'published_at': _ts(row.get('add_time')) if published else None,
                'material_type': 'finished',
                'weight': _as_decimal(row.get('weight'), '0') if str(row.get('weight') or '').strip() else None,
                'featured_image': None,
                'video_url': _media_url(row.get('video_link'))[:200] if row.get('video_link') else '',
                'origin': '',
                'manufacturer': '',
                'approval_number': '',
                'batch_number': '',
                'min_order_quantity': max(1, _as_int(row.get('min_qty'), 1)),
                'max_purchase_quantity': _as_int(row.get('limit_num')) if _bool(row.get('is_limit')) else 0,
                'has_specs': bool(attrs_by_product.get(_as_int(legacy_id))),
                'is_combo': bool(_as_int(row.get('base_product_id'))),
                'allow_negative_stock': False,
            },
            created=_ts(row.get('add_time')),
        )
        media = _product_media(ctx, product, row)
        if media is not None and product.featured_image_id != media.pk:
            product.featured_image = media
            product.save(update_fields=['featured_image'])

        product_attrs = attrs_by_product.get(_as_int(legacy_id), [])
        spec_type = None
        if product_attrs:
            spec_type = GoodsSpecType.objects.filter(product=product, name='规格').first()
            if spec_type is None:
                spec_type = GoodsSpecType.objects.create(product=product, name='规格')
        created_any = False
        for attr_row in product_attrs:
            attr_id = attr_row.get('id')
            sku_legacy = f'{legacy_id}:{attr_id}'
            sku = _existing('legacy.sku', sku_legacy, Sku)
            attr_name = _trunc(attr_row.get('suk'), 50, '默认')
            spec_value = None
            if spec_type is not None:
                spec_value, _ = GoodsSpecValue.objects.get_or_create(
                    spec_type=spec_type, name=attr_name,
                )
            defaults = {
                'product': product,
                'code': f'L{legacy_id}-{attr_id}'[:50],
                'price': _as_decimal(attr_row.get('price'), '0'),
                'original_price': _as_decimal(attr_row.get('ot_price'), '0'),
                'cost': _as_decimal(attr_row.get('cost'), '0'),
                'weight': _as_decimal(attr_row.get('weight'), '0') if _as_decimal(attr_row.get('weight'), '0') else None,
                'barcode': _trunc(attr_row.get('bar_code_number') or attr_row.get('bar_code'), 50),
                'is_active': _bool(attr_row.get('is_show')),
            }
            if sku is None:
                sku = Sku.objects.create(**defaults)
            else:
                for field, value in defaults.items():
                    setattr(sku, field, value)
                sku.save()
            if spec_value is not None:
                sku.specs.set([spec_value])
            ctx.bind('legacy.sku', sku_legacy, sku.pk)
            if attr_id is not None:
                ctx.sku_map[(_as_int(legacy_id), _as_int(attr_id))] = sku
            created_any = True

        if not created_any or not product_attrs:
            sku_legacy = f'{legacy_id}:default'
            default_sku = _existing('legacy.sku', sku_legacy, Sku)
            defaults = {
                'product': product,
                'code': f'L{legacy_id}-D'[:50],
                'price': _as_decimal(row.get('price'), '0'),
                'original_price': _as_decimal(row.get('ot_price'), '0'),
                'cost': _as_decimal(row.get('cost'), '0'),
                'weight': None,
                'barcode': _trunc(row.get('bar_code'), 50),
                'is_active': published,
            }
            if default_sku is None:
                default_sku = Sku.objects.create(**defaults)
            else:
                for field, value in defaults.items():
                    setattr(default_sku, field, value)
                default_sku.save()
            ctx.bind('legacy.sku', sku_legacy, default_sku.pk)
            ctx.sku_map[(_as_int(legacy_id), 'default')] = default_sku


def _import_companies(ctx, rows):
    for row in rows:
        store = _existing('store.store', row.get('store_id'), Store)
        _upsert(
            ctx, 'companies', 'water_delivery.logistics_company', row.get('id'), LogisticsCompany,
            {
                'company_name': _trunc(row.get('company_name'), 100, f"Legacy Company {row.get('id')}"),
                'contact_name': _trunc(row.get('contact_name'), 50),
                'phone': _trunc(row.get('phone'), 20),
                'password_hash': _trunc(row.get('password'), 255),
                'token': _trunc(row.get('token'), 128),
                'status': _bool(row.get('status')),
                'vehicle_count': _as_int(row.get('vehicle_count')),
                'address': _trunc(row.get('address'), 255),
                'store': store,
                'division_uid': _as_int(row.get('division_uid')),
                'division_level': _as_int(row.get('division_level')),
            },
            created=_ts(row.get('create_time')),
            updated=_ts(row.get('update_time')),
        )


def _import_delivery_men(ctx, rows):
    for row in rows:
        store = _existing('store.store', row.get('store_id'), Store)
        phone = _trunc(row.get('phone'), 20)
        target = _existing('water_delivery.delivery_man', row.get('id'), DeliveryMan)
        if target is None and store is not None and phone:
            target = DeliveryMan.objects.filter(store=store, phone=phone).first()
        user = (User.objects.filter(username=phone).first()
                or User.objects.filter(first_name=phone).first()) if phone else None
        if user is not None:
            linked = DeliveryMan.objects.filter(user=user).exclude(pk=getattr(target, 'pk', 0)).exists()
            if linked:
                user = None
        defaults = {
            'user': user,
            'store': store,
            'name': _trunc(row.get('name'), 50, phone or f"Legacy Driver {row.get('id')}"),
            'phone': phone,
            'password_hash': _trunc(row.get('password'), 64),
            'token': _trunc(row.get('token'), 64),
            'login_time': _as_int(row.get('login_time')),
            'gender': min(2, max(0, _as_int(row.get('gender')))),
            'age': _as_int(row.get('age')),
            'id_card': _trunc(row.get('id_card'), 18),
            'id_card_birth': _as_date(row.get('id_card_birth')),
            'status': _bool(row.get('status')),
            'total_deliveries': _as_int(row.get('total_deliveries')),
        }
        if target is None:
            target = DeliveryMan.objects.create(**defaults)
            ctx.bump('delivery_men', 'created')
        else:
            for field, value in defaults.items():
                setattr(target, field, value)
            target.save()
            ctx.bump('delivery_men', 'updated')
        ctx.bind('water_delivery.delivery_man', row.get('id'), target.pk)
        _write_times(target, _ts(row.get('create_time')), _ts(row.get('update_time')))


def _import_vehicles(ctx, rows):
    for row in rows:
        company = _existing('water_delivery.logistics_company', row.get('company_id'), LogisticsCompany)
        if company is None:
            ctx.bump('vehicles', 'skipped')
            ctx.fail('water_delivery.vehicle', row.get('id'), '车队未映射')
            continue
        plate = _trunc(row.get('plate_no'), 20, f"LEGACY{row.get('id')}")
        target = _existing('water_delivery.vehicle', row.get('id'), Vehicle)
        if target is None:
            target = Vehicle.objects.filter(company=company, plate_no=plate).first()
        defaults = {
            'company': company,
            'store': _existing('store.store', row.get('store_id'), Store),
            'plate_no': plate,
            'current_driver': _existing('water_delivery.delivery_man', row.get('current_driver_id'), DeliveryMan),
            'vehicle_name': _trunc(row.get('vehicle_name'), 50),
            'vehicle_delivery_fee': _as_decimal(row.get('vehicle_delivery_fee'), '2.00'),
            'vehicle_subsidy': _as_decimal(row.get('vehicle_subsidy'), '0.50'),
            'vehicle_pickup_fee': _as_decimal(row.get('vehicle_pickup_fee'), '1.00'),
            'status': _bool(row.get('status')) and not _bool(row.get('is_del')),
            'fence_enabled': _bool(row.get('fence_enabled')),
            'fence_radius': _as_int(row.get('fence_radius'), 2000),
            'fence_latitude': _as_decimal(row.get('fence_latitude'), '0'),
            'fence_longitude': _as_decimal(row.get('fence_longitude'), '0'),
        }
        if target is None:
            target = Vehicle.objects.create(**defaults)
            ctx.bump('vehicles', 'created')
        else:
            for field, value in defaults.items():
                setattr(target, field, value)
            target.save()
            ctx.bump('vehicles', 'updated')
        ctx.bind('water_delivery.vehicle', row.get('id'), target.pk)
        _write_times(target, _ts(row.get('create_time')), _ts(row.get('update_time')))


def _order_status(row):
    if _bool(row.get('is_cancel')):
        return 'cancelled'
    status = _as_int(row.get('status'))
    if _bool(row.get('is_del')):
        return 'cancelled'
    if _as_int(row.get('refund_status')) == 2 or status == -2:
        return 'refunded'
    if not _bool(row.get('paid')):
        return 'pending'
    if status in (2, 3, 4):
        return 'delivered'
    if status == 1:
        return 'shipped'
    if status == 0:
        return 'confirmed'
    return 'pending'


def _payment_method(value):
    raw = str(value or '').strip()
    return {
        'weixin': 'wechat', 'wechat': 'wechat', 'alipay': 'alipay',
        'yue': 'balance', 'ysepay': 'yspay', 'offline': 'cod',
        'cod': 'cod', 'balance': 'balance',
    }.get(raw, 'cod')


def _link_water_base_products(ctx, product_rows, config_rows):
    """旧库 base_product_id 表示促销套餐归属的基础水种；水票/押金/配送/佣金按基础水种归集。"""
    base_map = {}
    base_ids = set()
    for row in product_rows:
        base_id = _as_int(row.get('base_product_id'))
        if base_id <= 0:
            continue
        product = ctx.product(_as_int(row.get('id')))
        base = ctx.product(base_id) or _existing('products.product', base_id, Product)
        if product is None or base is None or product.pk == base.pk:
            ctx.fail('water.product_config', row.get('id'), f'基础商品 {base_id} 未映射或自引用')
            continue
        base_map[product.pk] = base
        base_ids.add(base.pk)
        config, _ = WaterProductConfig.objects.get_or_create(
            product=product, defaults={'water_type': 2, 'status': True},
        )
        changed = []
        if config.water_type != 2:
            config.water_type = 2
            changed.append('water_type')
        if config.base_product_id != base.pk:
            config.base_product = base
            changed.append('base_product')
        if changed:
            config.save(update_fields=changed + ['updated_at'])
        ctx.bump('product_configs', 'updated')
    for row in config_rows:
        product = ctx.product(_as_int(row.get('product_id')))
        if product is None or product.pk in base_map:
            continue
        config = WaterProductConfig.objects.filter(product=product).first()
        if config is not None and config.water_type == 0:
            config.water_type = 1
            config.save(update_fields=['water_type', 'updated_at'])
    for base_id in base_ids:
        config, created = WaterProductConfig.objects.get_or_create(
            product_id=base_id, defaults={'water_type': 1, 'status': True},
        )
        if not created and config.water_type == 0:
            config.water_type = 1
            config.save(update_fields=['water_type', 'updated_at'])
    ctx._base_product_map = base_map


def _import_orders(ctx, rows, cart_rows):
    channel, _ = Channel.objects.get_or_create(
        code='legacy-migration', defaults={'name': '旧系统迁移', 'is_active': True},
    )
    cart_by_order = defaultdict(list)
    for row in cart_rows:
        cart_by_order[_as_int(row.get('oid'))].append(row)
    org = default_org()

    for row in rows:
        legacy_id = row.get('id')
        user = ctx.user(row.get('uid'))
        order_number = _trunc(row.get('order_id'), 50, f"LEGACY-{legacy_id}")
        target = _existing('orders.order', legacy_id, Order)
        if target is None:
            target = Order.objects.filter(order_number=order_number).first()
        total = _as_decimal(row.get('total_price'), '0')
        paid = _as_decimal(row.get('pay_price'), '0')
        discount = total - paid
        if discount < 0:
            discount = Decimal('0')
        defaults = {
            'user': user,
            'channel': channel,
            'order_number': order_number,
            'status': _order_status(row),
            'order_type': 'product',
            'org': org,
            'total_amount': total,
            'discount_amount': discount,
            'final_amount': paid,
            'payment_method': _payment_method(row.get('pay_type')),
            'notes': _trunc(row.get('mark') or row.get('remark'), 5000),
            'merchant_remark': _trunc(row.get('remark'), 5000),
            'service_address': _trunc(row.get('user_address'), 1000),
        }
        created = _ts(row.get('add_time'))
        if target is None:
            target = Order.objects.create(**defaults)
            ctx.bump('orders', 'created')
        else:
            for field, value in defaults.items():
                setattr(target, field, value)
            target.save()
            ctx.bump('orders', 'updated')
        ctx.bind('orders.order', legacy_id, target.pk)
        _write_times(target, created, created)

        MallOrder.objects.update_or_create(
            order=target,
            defaults={
                'receiver_name': _trunc(row.get('real_name'), 100),
                'receiver_phone': _trunc(row.get('user_phone'), 20),
                'province': _trunc(row.get('province'), 50),
                'city': '',
                'district': '',
                'detail': _trunc(row.get('user_address'), 300),
                'postal_code': '',
                'billing_address': '',
            },
        )
        store = _existing('store.store', row.get('store_id'), Store)
        if store is not None:
            StoreOrder.objects.update_or_create(
                order=target,
                defaults={
                    'store': store,
                    'pickup_code': _trunc(row.get('verify_code'), 16),
                    'pickup_status': 'picked_up' if target.status == 'delivered' else 'pending',
                    'contact_name': _trunc(row.get('real_name'), 100),
                    'contact_phone': _trunc(row.get('user_phone'), 20),
                    'remark': _trunc(row.get('mark'), 255),
                },
            )

        if _bool(row.get('paid')):
            payment = Payment.objects.filter(order=target).first()
            pay_defaults = {
                'amount': paid,
                'payment_method': _payment_method(row.get('pay_type')),
                'transaction_id': _trunc(row.get('trade_no'), 100),
                'status': 'success',
                'paid_at': _ts(row.get('pay_time')),
            }
            if payment is None:
                Payment.objects.create(order=target, **pay_defaults)
            else:
                for field, value in pay_defaults.items():
                    setattr(payment, field, value)
                payment.save()

        refund_status = _as_int(row.get('refund_status'))
        if refund_status > 0 or _as_int(row.get('status')) in (-1, -2):
            refund = _existing('orders.refund', legacy_id, Refund)
            if refund is None:
                refund = Refund.objects.filter(order=target).first()
            refund_defaults = {
                'order': target,
                'amount': _as_decimal(row.get('refund_price'), '0'),
                'reason': _trunc(row.get('refund_reason_wap') or row.get('refund_reason'), 5000, '旧系统退款'),
                'status': 'completed' if refund_status == 2 or _as_int(row.get('status')) == -2 else 'pending',
                'handled_at': _ts(row.get('refund_reason_time')),
            }
            if refund is None:
                refund = Refund.objects.create(**refund_defaults)
            else:
                for field, value in refund_defaults.items():
                    setattr(refund, field, value)
                refund.save()
            ctx.bind('orders.refund', legacy_id, refund.pk)

        for cart in cart_by_order.get(_as_int(legacy_id), []):
            _import_order_item(ctx, target, cart, created)
        if not cart_by_order.get(_as_int(legacy_id)):
            ctx.bump('order_items', 'skipped')


def _water_snapshot(product):
    if product is None:
        return {}
    config = WaterProductConfig.objects.filter(product=product).first()
    if config is None:
        return {}
    base = config.base_product or product
    base_config = config
    if base.pk != product.pk:
        base_config = WaterProductConfig.objects.filter(product=base).first() or config
    return {
        'water_type': config.water_type,
        'base_product_id': base.pk,
        'base_product_name': base.title,
        'buy_count': config.buy_count,
        'give_buckets': config.give_buckets,
        'total_buckets': config.total_buckets,
        'expire_days': base_config.expire_days,
        'is_bucket_deposit': base_config.is_bucket_deposit,
        'deposit_price': str(base_config.deposit_price),
        'delivery_fee': str(base_config.delivery_fee),
        'delivery_fee_once': base_config.delivery_fee_once,
        'min_delivery_buckets': base_config.min_delivery_buckets,
        'allow_pickup': base_config.allow_pickup,
        'source': 'legacy_import',
    }


def _import_order_item(ctx, order, row, order_created):
    product_id = _as_int(row.get('product_id'))
    product = ctx.product(product_id) or _existing('products.product', product_id, Product)
    cart = _json_value(row.get('cart_info'), {})
    attr = cart.get('attrInfo') or {}
    attr_id = _as_int(attr.get('id'))
    sku = (getattr(ctx, 'sku_map', None) or {}).get((product_id, attr_id)) if product is not None else None
    if sku is None and product is not None:
        sku = Sku.objects.filter(product=product).order_by('id').first()
    if product is None:
        ctx.fail('orders.order_item', row.get('id'), f'商品 {product_id} 未映射，按快照保留')
    elif sku is None:
        ctx.fail('orders.order_item', row.get('id'), f'商品 {product_id} 无 SKU，按快照保留')
    quantity = _as_int(row.get('cart_num'), 1)
    fallback_price = sku.price if sku is not None else Decimal('0')
    unit_price = _as_decimal(cart.get('pay_price') or attr.get('price') or fallback_price, '0')
    total_price = _as_decimal(cart.get('sum_price'), '0')
    if total_price <= 0:
        total_price = unit_price * quantity
    product_info = attr.get('productInfo') if isinstance(attr.get('productInfo'), dict) else {}
    base_product = None
    if product is not None:
        base_product = getattr(ctx, '_base_product_map', {}).get(product.pk)
    defaults = {
        'order': order,
        'product': product,
        'sku': sku,
        'base_product': base_product,
        'quantity': max(quantity, 0),
        'uom': None,
        'qty_entered': quantity,
        'qty_converted': quantity,
        'unit_price': unit_price,
        'total_price': total_price,
        'sku_code': _trunc(sku.code if sku is not None else '', 100),
        'specs_snapshot': {
            'suk': attr.get('suk', ''),
            'attr_id': attr_id,
            'product_attr_unique': cart.get('product_attr_unique', ''),
            'legacy_product_id': product_id,
            'product_attr': attr.get('attr', '') or '',
        },
        'product_name': _trunc(product_info.get('store_name'), 200, product.title if product else f'旧商品 {product_id}'),
        'product_image': _media_url(attr.get('image') or '')[:500],
        'water_snapshot': _water_snapshot(product),
    }
    item = _upsert(
        ctx, 'order_items', 'orders.order_item', row.get('id'), OrderItem, defaults,
    )
    return item


def _import_delivery_orders(ctx, rows):
    for row in rows:
        legacy_id = row.get('id')
        user = ctx.user(row.get('uid'))
        if user is None:
            ctx.bump('delivery_orders', 'skipped')
            ctx.fail('water_delivery.order', legacy_id, '用户未映射')
            continue
        order_sn = _trunc(row.get('order_sn'), 32, f"LEGACY-WD{legacy_id}")
        target = _existing('water_delivery.order', legacy_id, DeliveryOrder)
        if target is None:
            target = DeliveryOrder.objects.filter(order_sn=order_sn).first()
        proof = _json_value(row.get('proof_photo'), [])
        if isinstance(proof, str):
            proof = [proof] if proof else []
        verified_at = _as_dt(row.get('verify_time'))
        defaults = {
            'order_sn': order_sn,
            'user': user,
            'order': _existing('orders.order', row.get('store_order_id'), Order),
            'store': _existing('store.store', row.get('store_id'), Store),
            'region': _existing('regions.region', row.get('region_id'), Region),
            'transfer_from_store': _existing('store.store', row.get('transfer_from_store_id'), Store),
            'transfer_time': _as_dt(row.get('transfer_time')),
            'delivery_man': _existing('water_delivery.delivery_man', row.get('delivery_man_id'), DeliveryMan),
            'assign_type': _as_int(row.get('assign_type'), 1),
            'vehicle': _existing('water_delivery.vehicle', row.get('vehicle_id'), Vehicle),
            'assign_source': _as_int(row.get('assign_source')),
            'address_id': _as_int(row.get('address_id')),
            'address_name': _trunc(row.get('address_name'), 64),
            'address_phone': _trunc(row.get('address_phone'), 20),
            'province': _trunc(row.get('province'), 32),
            'city': _trunc(row.get('city'), 32),
            'district': _trunc(row.get('district'), 32),
            'address_detail': _trunc(row.get('address_detail'), 255),
            'lat': _as_decimal(row.get('lat'), '0'),
            'lng': _as_decimal(row.get('lng'), '0'),
            'distance': _as_decimal(row.get('distance'), '0'),
            'delivery_time': _trunc(row.get('delivery_time'), 32),
            'total_buckets': _as_int(row.get('total_buckets')),
            'prepaid_deduct_buckets': _as_int(row.get('prepaid_deduct_buckets')),
            'delivery_fee': _as_decimal(row.get('delivery_fee'), '0'),
            'delivery_type': _as_int(row.get('delivery_type'), 2),
            'pickup_code': _trunc(row.get('pickup_code'), 16),
            'pay_type': _as_int(row.get('pay_type'), 1),
            'delivery_service_count': _as_int(row.get('delivery_service_count')),
            'status': _as_int(row.get('status')),
            'unfreeze_status': _as_int(row.get('unfreeze_status')),
            'stock_deducted': _bool(row.get('stock_deducted')),
            'verify_time': verified_at,
            'gps_lat': _as_decimal(row.get('gps_lat'), '0') if str(row.get('gps_lat') or '').strip() else None,
            'gps_lng': _as_decimal(row.get('gps_lng'), '0') if str(row.get('gps_lng') or '').strip() else None,
            'proof_photo': proof,
            'is_location_abnormal': _bool(row.get('is_location_abnormal')),
            'sms_sent': _bool(row.get('sms_sent')),
            'accept_time': _as_dt(row.get('accept_time')),
            'deliver_time': verified_at,
            'remark': _trunc(row.get('remark'), 255),
            'deposit_amount': _as_decimal(row.get('deposit_amount'), '0'),
            'total_amount': _as_decimal(row.get('total_amount'), '0'),
            'is_ad_exchange': _bool(row.get('is_ad_exchange')),
            'is_salesman_gift': _bool(row.get('is_salesman_gift')),
            'product': _existing('products.product', row.get('product_id'), Product),
            'product_name': _trunc(row.get('product_name'), 255),
            'product_sku': _trunc(row.get('product_sku'), 255),
            'floor_fee': _as_decimal(row.get('floor_fee'), '0'),
            'has_elevator': _bool(row.get('has_elevator')),
            'floor': max(1, _as_int(row.get('floor'), 1)),
            'douyin_order_id': _trunc(row.get('douyin_order_id'), 64),
        }
        created = _ts(row.get('create_time'))
        if target is None:
            target = DeliveryOrder.objects.create(**defaults)
            ctx.bump('delivery_orders', 'created')
        else:
            for field, value in defaults.items():
                setattr(target, field, value)
            target.save()
            ctx.bump('delivery_orders', 'updated')
        ctx.bind('water_delivery.order', legacy_id, target.pk)
        # created_at 是普通字段，可直接更新
        DeliveryOrder.objects.filter(pk=target.pk).update(
            created_at=created or timezone.now(),
            updated_at=_ts(row.get('update_time')) or timezone.now(),
        )


def _import_delivery_order_men(ctx, rows):
    for row in rows:
        delivery = _existing('water_delivery.order', row.get('order_id'), DeliveryOrder)
        man = _existing('water_delivery.delivery_man', row.get('delivery_man_id'), DeliveryMan)
        if delivery is None or man is None:
            ctx.bump('delivery_order_men', 'skipped')
            continue
        assignment, created = DeliveryOrderMan.objects.update_or_create(
            order=delivery, delivery_man=man,
            defaults={
                'is_leader': _bool(row.get('is_leader')),
                'assign_time': _as_dt(row.get('assign_time')) or timezone.now(),
            },
        )
        ctx.bump('delivery_order_men', 'created' if created else 'updated')


def _import_water_details(ctx, rows):
    used = set(WaterOrderDetail.objects.values_list('order_id', flat=True))
    for row in rows:
        order = _existing('orders.order', row.get('store_order_id'), Order)
        delivery = _existing('water_delivery.order', row.get('id'), DeliveryOrder)
        if order is None or delivery is None:
            continue
        if order.pk in used:
            ctx.bump('water_details', 'skipped')
            continue
        detail = WaterOrderDetail.objects.filter(order=order).first()
        defaults = {
            'store': delivery.store,
            'product': _existing('products.product', row.get('product_id'), Product),
            'delivery_type': _as_int(row.get('delivery_type'), 2),
            'total_buckets': _as_int(row.get('total_buckets')),
            'prepaid_buckets': _as_int(row.get('prepaid_deduct_buckets')),
            'deposit_count': 0,
            'deposit_amount': _as_decimal(row.get('deposit_amount'), '0'),
            'delivery_fee': _as_decimal(row.get('delivery_fee'), '0'),
            'address_name': _trunc(row.get('address_name'), 64),
            'address_phone': _trunc(row.get('address_phone'), 20),
            'province': _trunc(row.get('province'), 32),
            'city': _trunc(row.get('city'), 32),
            'district': _trunc(row.get('district'), 32),
            'address_detail': _trunc(row.get('address_detail'), 255),
            'lat': _as_decimal(row.get('lat'), '0'),
            'lng': _as_decimal(row.get('lng'), '0'),
            'floor': max(1, _as_int(row.get('floor'), 1)),
            'has_elevator': _bool(row.get('has_elevator')),
            'pay_type': _as_int(row.get('pay_type'), 1),
            'delivery_order': delivery,
            'remark': _trunc(row.get('remark'), 255),
        }
        if detail is None:
            detail = WaterOrderDetail.objects.create(order=order, **defaults)
            ctx.bump('water_details', 'created')
        else:
            for field, value in defaults.items():
                setattr(detail, field, value)
            detail.save()
            ctx.bump('water_details', 'updated')
        used.add(order.pk)


def _import_ticket_verifies(ctx, rows):
    from water_delivery.models import TicketVerify

    used_delivery = set()
    for row in rows:
        legacy_id = row.get('id')
        user = ctx.user(row.get('uid'))
        if user is None:
            ctx.bump('ticket_verifies', 'skipped')
            ctx.fail('water.ticket_verify', legacy_id, '用户未映射')
            continue

        account = _existing(
            'water.ticket_account', row.get('ticket_account_id'), TicketAccount,
        )
        if account is None:
            # 旧数据存在 ticket_account_id=0 的历史核销，按用户最近账户兜底。
            account = TicketAccount.objects.filter(user=user).order_by(
                '-remaining_buckets', 'id',
            ).first()
        if account is None:
            ctx.bump('ticket_verifies', 'skipped')
            ctx.fail('water.ticket_verify', legacy_id, '用户无可用水票账户')
            continue

        delivery = _existing(
            'water_delivery.order', row.get('delivery_order_id'), DeliveryOrder,
        )
        if delivery is not None and (
            delivery.pk in used_delivery
            or TicketVerify.objects.filter(delivery_order=delivery).exists()
        ):
            # 旧库一个配送单可能对应多条部分核销，新模型为 OneToOne，仅首条挂单。
            delivery = None

        target = _existing('water.ticket_verify', legacy_id, TicketVerify)
        if target is None and delivery is not None:
            target = TicketVerify.objects.filter(
                user=user, delivery_order=delivery,
            ).first()
        verify_type = _as_int(row.get('verify_type'), 2)
        if verify_type not in (1, 2):
            verify_type = 2
        defaults = {
            'user': user,
            'ticket_account': account,
            'verify_type': verify_type,
            'store': _existing('store.store', row.get('store_id'), Store),
            'delivery_order': delivery,
            'verify_buckets': max(0, _as_int(row.get('verify_buckets'))),
            'verify_code': _trunc(row.get('verify_code'), 32),
            'qr_code': _trunc(row.get('qr_code'), 255),
            'verify_by': ctx.user(row.get('verify_by')) if _as_int(row.get('verify_by')) else None,
            'verify_time': _ts(row.get('verify_time')) or timezone.now(),
        }
        if target is None:
            target = TicketVerify.objects.create(**defaults)
            ctx.bump('ticket_verifies', 'created')
        else:
            for field, value in defaults.items():
                setattr(target, field, value)
            target.save()
            ctx.bump('ticket_verifies', 'updated')
        ctx.bind('water.ticket_verify', legacy_id, target.pk)
        if delivery is not None:
            used_delivery.add(delivery.pk)
        _write_times(target, _ts(row.get('create_time')))

def _ensure_missing_products(ctx, account_rows):
    """旧库商品被删除但水票仍引用其 product_id，补归档占位商品与 SKU。"""
    for row in account_rows:
        pid = _as_int(row.get('product_id'))
        if pid <= 0 or _existing('products.product', pid, Product) is not None:
            continue
        product = Product.objects.create(
            title=f'旧系统商品 {pid}',
            slug=f'legacy-product-{pid}',
            summary='原商品档案已缺失，随旧水票导入占位',
            content=f'旧系统商品 {pid}，原商品档案已缺失。',
            status='archived',
            material_type='finished',
        )
        sku = Sku.objects.create(
            product=product,
            code=f'L{pid}-D'[:50],
            price=Decimal('0'),
            cost=Decimal('0'),
            is_active=False,
        )
        ctx.bind('products.product', pid, product.pk)
        ctx.bind('legacy.sku', f'{pid}:default', sku.pk)
        ctx.sku_map[(pid, 'default')] = sku
        ctx.bump('products', 'created')


def _import_stored_card_faces(ctx, rows):
    for row in rows:
        _upsert(
            ctx, 'stored_card_faces', 'stored_card.face', row.get('id'), StoredCardFace,
            {
                'name': _trunc(row.get('name'), 50, f"Legacy Card {row.get('id')}"),
                'face_value': _as_decimal(row.get('face_value'), '0'),
                'sale_price': _as_decimal(row.get('sale_price'), '0'),
                'product': _existing('products.product', row.get('product_id'), Product),
                'reward_ratio': _as_decimal(row.get('reward_ratio'), '0'),
                'status': _as_int(row.get('status'), 1),
            },
            created=_ts(row.get('add_time')),
            updated=_ts(row.get('update_time')),
        )


def _import_brokerage(ctx, rule_rows, log_rows, debt_rows, frozen_rows):
    for row in rule_rows:
        _upsert(
            ctx, 'brokerage_rules', 'distribution.brokerage_rule', row.get('id'), BrokerageRule,
            {
                'division_uid': _as_int(row.get('division_uid')),
                'target_type': _as_int(row.get('target_type'), 1),
                'target_id': _as_int(row.get('target_id')),
                'base_product': _existing('products.product', row.get('base_product_id'), Product),
                'brokerage_mode': _as_int(row.get('brokerage_mode'), 1),
                'brokerage_per_bucket': _as_decimal(row.get('brokerage_per_bucket'), '0'),
                'brokerage_new': _as_decimal(row.get('brokerage_new'), '0'),
                'brokerage_repeat': _as_decimal(row.get('brokerage_repeat'), '0'),
                'brokerage_percent': _as_decimal(row.get('brokerage_percent'), '0'),
                'status': _as_int(row.get('status'), 1),
                'remark': _trunc(row.get('remark'), 255),
            },
            created=_ts(row.get('create_time')),
            updated=_ts(row.get('update_time')),
        )

    for row in log_rows:
        user = ctx.user(row.get('uid'))
        if user is None:
            ctx.bump('brokerage_logs', 'skipped')
            continue
        legacy_type = str(row.get('type') or '')
        if legacy_type in ('one_brokerage', 'two_brokerage', 'division_brokerage',
                           'division_chain_brokerage', 'split_brokerage', 'refund'):
            log_type = 4 if legacy_type == 'refund' else 1
        else:
            log_type = 3
        pm = _as_int(row.get('pm'), 1)
        amount = _as_decimal(row.get('number'), '0')
        if pm == 0:
            amount = -abs(amount)
        status = _as_int(row.get('status'), 1)
        if status not in (-1, 0, 1):
            status = 1
        frozen_at = _ts(row.get('frozen_time'))
        defaults = {
            'user': user,
            'link_id': _trunc(row.get('link_id'), 32),
            'log_type': log_type,
            'title': _trunc(row.get('title'), 64, legacy_type),
            'number': amount,
            'balance': _as_decimal(row.get('balance'), '0'),
            'pm': pm,
            'mark': _trunc(row.get('mark'), 512),
            'status': status,
            'take': _bool(row.get('take')),
            'frozen_time': frozen_at,
            'source_type': 'legacy_brokerage',
            'source_id': _as_int(row.get('id')),
            'order_sn': '',
        }
        target = _existing('distribution.brokerage_log', row.get('id'), BrokerageLog)
        if target is None:
            target = BrokerageLog.objects.filter(
                source_type='legacy_brokerage', source_id=_as_int(row.get('id')),
            ).first()
        if target is None:
            target = BrokerageLog.objects.create(**defaults)
            ctx.bump('brokerage_logs', 'created')
        else:
            for field, value in defaults.items():
                setattr(target, field, value)
            target.save()
            ctx.bump('brokerage_logs', 'updated')
        ctx.bind('distribution.brokerage_log', row.get('id'), target.pk)
        _write_times(target, _ts(row.get('add_time')), _ts(row.get('add_time')))

    for row in debt_rows:
        user = ctx.user(row.get('uid'))
        if user is None:
            continue
        _upsert(
            ctx, 'brokerage_debts', 'distribution.brokerage_debt', row.get('id'), BrokerageDebt,
            {
                'user': user,
                'order_sn': _trunc(row.get('order_id'), 64),
                'refund_ref': _trunc(row.get('refund_id'), 64),
                'debt_amount': _as_decimal(row.get('debt_amount'), '0'),
                'repaid_amount': _as_decimal(row.get('repaid_amount'), '0'),
                'status': _as_int(row.get('status')),
                'remark': '',
            },
            created=_as_dt(row.get('create_time')),
            updated=_as_dt(row.get('update_time')),
        )

    for row in frozen_rows:
        user = ctx.user(row.get('uid'))
        log = _existing('distribution.brokerage_log', row.get('log_id'), BrokerageLog)
        if user is None:
            continue
        if log is not None:
            frozen = BrokerageFrozen.objects.filter(log=log).first()
            defaults = {
                'user': user,
                'log': log,
                'price': _as_decimal(row.get('price'), '0'),
                'frozen_time': _ts(row.get('frozen_time')) or timezone.now(),
                'status': _as_int(row.get('status')),
                'order_sn': _trunc(row.get('order_id'), 64),
            }
            if frozen is None:
                BrokerageFrozen.objects.create(**defaults)
            else:
                for field, value in defaults.items():
                    setattr(frozen, field, value)
                frozen.save()


def _import_spread(ctx, relation_rows, apply_rows):
    for row in relation_rows:
        user = ctx.user(row.get('uid'))
        spreader = ctx.user(row.get('spread_uid'))
        if user is None or spreader is None:
            ctx.bump('spread_relations', 'skipped')
            continue
        defaults = {
            'user': user,
            'spreader': spreader,
            'source': 'legacy',
        }
        relation = SpreadRelation.objects.filter(user=user).first()
        if relation is None:
            relation = SpreadRelation.objects.create(**defaults)
            ctx.bump('spread_relations', 'created')
        else:
            for field, value in defaults.items():
                setattr(relation, field, value)
            relation.save()
            ctx.bump('spread_relations', 'updated')
        ctx.bind('distribution.spread_relation', row.get('id'), relation.pk)
        if _ts(row.get('spread_time')):
            SpreadRelation.objects.filter(pk=relation.pk).update(bound_at=_ts(row.get('spread_time')))

    for row in apply_rows:
        applicant = ctx.user(row.get('uid'))
        if applicant is None:
            ctx.bump('spread_applies', 'skipped')
            continue
        status = _as_int(row.get('status'), 0)
        _upsert(
            ctx, 'spread_applies', 'distribution.spread_apply', row.get('id'), SpreadApply,
            {
                'applicant': applicant,
                'nickname': _trunc(row.get('nickname'), 255),
                'real_name': _trunc(row.get('real_name'), 255),
                'phone': _trunc(row.get('phone'), 32),
                'content': _trunc(row.get('content'), 1000),
                'status': status if status in (0, 1, 2) else 0,
                'refusal_reason': _trunc(row.get('refusal_reason'), 1000),
                'apply_leader': _bool(row.get('apply_leader')),
                'leader_supervisor': ctx.user(row.get('leader_supervisor_uid')) if _as_int(row.get('leader_supervisor_uid')) else None,
                'leader_area': _trunc(row.get('leader_area'), 100),
                'audit_time': _ts(row.get('status_time')),
            },
            created=_ts(row.get('add_time')),
            updated=_ts(row.get('status_time')),
        )


def _import_split_master(ctx, account_rows, pool_rows, rule_rows, item_rows):
    for row in account_rows:
        _upsert(
            ctx, 'split_accounts', 'water_split.account', row.get('id'), SplitAccount,
            {
                'account_type': _as_int(row.get('account_type'), 1),
                'ref_id': _as_int(row.get('ref_id')),
                'account_name': _trunc(row.get('account_name'), 100),
                'contact_name': _trunc(row.get('contact_name'), 50),
                'phone': _trunc(row.get('phone'), 20),
                'bank_name': _trunc(row.get('bank_name'), 100),
                'bank_account': _trunc(row.get('bank_account'), 50),
                'withdraw_fee_rate': _as_decimal(row.get('withdraw_fee_rate'), '0.0100'),
                'status': _bool(row.get('status')),
                'ysepay_onboard_status': _as_int(row.get('ysepay_onboard_status')),
                'ysepay_remote_status': _trunc(row.get('ysepay_remote_status'), 8),
                'ysepay_third_flow_id': _trunc(row.get('ysepay_third_flow_id'), 32),
                'ysepay_sys_flow_id': _trunc(row.get('ysepay_sys_flow_id'), 32),
                'ysepay_cust_id': _trunc(row.get('ysepay_cust_id'), 32),
                'ysepay_sign_id': _trunc(row.get('ysepay_sign_id'), 32),
                'ysepay_auth_id': _trunc(row.get('ysepay_auth_id'), 32),
                'ysepay_merc_id': _trunc(row.get('ysepay_merc_id'), 32),
                'ysepay_last_error': _trunc(row.get('ysepay_last_error'), 500),
                'ysepay_onboard_time': _as_dt(row.get('ysepay_onboard_time')),
                'ysepay_sign_time': _as_dt(row.get('ysepay_sign_time')),
            },
            created=_as_dt(row.get('create_time')),
            updated=_as_dt(row.get('update_time')),
        )
    for row in pool_rows:
        pool = FundPool.objects.filter(pool_code=_trunc(row.get('pool_code'), 30)).first()
        defaults = {
            'pool_name': _trunc(row.get('pool_name'), 50),
            'pool_code': _trunc(row.get('pool_code'), 30),
            'pool_type': _as_int(row.get('pool_type'), 1),
            'sort': _as_int(row.get('sort')),
            'status': _bool(row.get('status')),
        }
        if pool is None:
            pool = FundPool.objects.create(**defaults)
        else:
            for field, value in defaults.items():
                setattr(pool, field, value)
            pool.save()
        ctx.bind('water_split.fund_pool', row.get('id'), pool.pk)
    for row in rule_rows:
        _upsert(
            ctx, 'split_rules', 'water_split.rule', row.get('id'), SplitRule,
            {
                'rule_name': _trunc(row.get('rule_name'), 100),
                'product': _existing('products.product', row.get('product_id'), Product),
                'region': _existing('regions.region', row.get('region_id'), Region),
                'status': _bool(row.get('status')),
                'remark': _trunc(row.get('remark'), 255),
            },
            created=_as_dt(row.get('create_time')),
            updated=_as_dt(row.get('update_time')),
        )
    for row in item_rows:
        rule = _existing('water_split.rule', row.get('rule_id'), SplitRule)
        account = _existing('water_split.account', row.get('account_id'), SplitAccount)
        if rule is None or account is None:
            ctx.bump('split_rule_items', 'skipped')
            continue
        _upsert(
            ctx, 'split_rule_items', 'water_split.rule_item', row.get('id'), SplitRuleItem,
            {
                'rule': rule,
                'account': account,
                'fund_pool_code': _trunc(row.get('fund_pool_code'), 30),
                'amount_mode': _as_int(row.get('amount_mode'), 1),
                'amount_value': _as_decimal(row.get('amount_value'), '0'),
                'withdraw_fee_rate': _as_decimal(row.get('withdraw_fee_rate'), '0') if row.get('withdraw_fee_rate') is not None else None,
                'is_custody': _bool(row.get('is_custody')),
                'is_subsidy': _bool(row.get('is_subsidy')),
                'sort': _as_int(row.get('sort')),
            },
            created=_as_dt(row.get('create_time')),
        )


def _order_region(order):
    if order is None:
        return None
    delivery = DeliveryOrder.objects.filter(order=order).exclude(
        region__isnull=True,
    ).select_related('region').first()
    return delivery.region if delivery else None


def _import_split_transactions(ctx, order_rows, record_rows, custody_rows, refund_rows, balance_rows):
    for row in order_rows:
        order = _existing('orders.order', row.get('order_id'), Order)
        region = _order_region(order)
        target = _existing('water_split.order', row.get('id'), SplitOrder)
        if target is None:
            target = SplitOrder.objects.filter(legacy_order_id=_as_int(row.get('order_id'))).first()
        defaults = {
            'order': order,
            'legacy_order_id': _as_int(row.get('order_id')),
            'region': region,
            'region_key': region.pk if region else 0,
            'rule': _existing('water_split.rule', row.get('rule_id'), SplitRule),
            'total_amount': _as_decimal(row.get('total_amount'), '0'),
            'pool_amounts': _json_value(row.get('pool_amounts'), {}),
            'split_detail': _json_value(row.get('split_detail'), {}),
            'status': _as_int(row.get('status')),
            'settle_time': _as_dt(row.get('settle_time')),
        }
        if target is None:
            target = SplitOrder.objects.create(**defaults)
            ctx.bump('split_orders', 'created')
        else:
            for field, value in defaults.items():
                setattr(target, field, value)
            target.save()
            ctx.bump('split_orders', 'updated')
        ctx.bind('water_split.order', row.get('id'), target.pk)
        _write_times(target, _as_dt(row.get('create_time')), _as_dt(row.get('create_time')))

    for row in record_rows:
        split_order = _existing('water_split.order', row.get('split_order_id'), SplitOrder)
        account = _existing('water_split.account', row.get('account_id'), SplitAccount)
        if split_order is None or account is None:
            ctx.bump('split_records', 'skipped')
            continue
        _upsert(
            ctx, 'split_records', 'water_split.record', row.get('id'), SplitRecord,
            {
                'split_order': split_order,
                'account': account,
                'account_type': _as_int(row.get('account_type'), 1),
                'fund_pool_code': _trunc(row.get('fund_pool_code'), 30),
                'gross_amount': _as_decimal(row.get('gross_amount'), '0'),
                'fee_rate': _as_decimal(row.get('fee_rate'), '0'),
                'fee_amount': _as_decimal(row.get('fee_amount'), '0'),
                'net_amount': _as_decimal(row.get('net_amount'), '0'),
                'is_custody': _bool(row.get('is_custody')),
                'is_subsidy': _bool(row.get('is_subsidy')),
                'brokerage_linked': _bool(row.get('brokerage_linked')),
                'settle_status': _as_int(row.get('settle_status')),
                'settle_time': _as_dt(row.get('settle_time')),
                'remark': _trunc(row.get('remark'), 255),
            },
            created=_as_dt(row.get('create_time')),
        )

    for row in custody_rows:
        account = _existing('water_split.account', row.get('account_id'), SplitAccount)
        user = ctx.user(row.get('uid'))
        if account is None or user is None:
            ctx.bump('deposit_custodies', 'skipped')
            continue
        _upsert(
            ctx, 'deposit_custodies', 'water_split.deposit_custody', row.get('id'), DepositCustody,
            {
                'account': account,
                'user': user,
                'order': _existing('orders.order', row.get('order_id'), Order),
                'legacy_order_id': _as_int(row.get('order_id')),
                'deposit_count': _as_int(row.get('deposit_count')),
                'deposit_amount': _as_decimal(row.get('deposit_amount'), '0'),
                'rent_amount': _as_decimal(row.get('rent_amount'), '0'),
                'rent_fee': _as_decimal(row.get('rent_fee'), '0'),
                'returned_amount': _as_decimal(row.get('returned_amount'), '0'),
                'status': _as_int(row.get('status')),
            },
            created=_as_dt(row.get('create_time')),
            updated=_as_dt(row.get('update_time')),
        )

    for row in refund_rows:
        split_order = _existing('water_split.order', row.get('split_order_id'), SplitOrder)
        if split_order is None:
            ctx.bump('split_refund_logs', 'skipped')
            continue
        target = _existing('water_split.refund_log', row.get('id'), SplitRefundLog)
        refund_id = _as_int(row.get('refund_id'))
        if target is None and refund_id:
            target = SplitRefundLog.objects.filter(refund_id=refund_id).first()
        defaults = {
            'split_order': split_order,
            'order': _existing('orders.order', row.get('order_id'), Order),
            'legacy_order_id': _as_int(row.get('order_id')),
            'refund_id': refund_id,
            'refund_price': _as_decimal(row.get('refund_price'), '0'),
            'order_pay_price': _as_decimal(row.get('order_pay_price'), '0'),
            'ratio_delta': _as_decimal(row.get('ratio_delta'), '0'),
            'cum_ratio': _as_decimal(row.get('cum_ratio'), '0'),
            'clawed_detail': _json_value(row.get('clawed_detail'), {}),
            'is_full': _bool(row.get('is_full')),
        }
        if target is None:
            target = SplitRefundLog.objects.create(**defaults)
            ctx.bump('split_refund_logs', 'created')
        else:
            for field, value in defaults.items():
                setattr(target, field, value)
            target.save()
            ctx.bump('split_refund_logs', 'updated')
        ctx.bind('water_split.refund_log', row.get('id'), target.pk)
        _write_times(target, _as_dt(row.get('create_time')), _as_dt(row.get('create_time')))

    for row in balance_rows:
        account = _existing('water_split.account', row.get('account_id'), SplitAccount)
        if account is None:
            ctx.bump('company_balances', 'skipped')
            continue
        defaults = {
            'total_income': _as_decimal(row.get('total_income'), '0'),
            'total_settled': _as_decimal(row.get('total_settled'), '0'),
            'total_fee': _as_decimal(row.get('total_fee'), '0'),
            'total_subsidy': _as_decimal(row.get('total_subsidy'), '0'),
            'balance': _as_decimal(row.get('balance'), '0'),
        }
        target = CompanyBalance.objects.filter(account=account).first()
        if target is None:
            target = CompanyBalance.objects.create(account=account, **defaults)
            ctx.bump('company_balances', 'created')
        else:
            for field, value in defaults.items():
                setattr(target, field, value)
            target.save()
            ctx.bump('company_balances', 'updated')
        ctx.bind('water_split.company_balance', row.get('id'), target.pk)


def _import_bucket_instances(ctx, deposit_rows):
    for row in deposit_rows:
        if _as_int(row.get('status')) != 1:
            continue
        user = ctx.user(row.get('uid'))
        if user is None:
            ctx.bump('bucket_instances', 'skipped')
            continue
        count = _as_int(row.get('deposit_count'))
        if count <= 0:
            continue
        account = TicketAccount.objects.filter(user=user).order_by('-remaining_buckets', 'id').first()
        product = account.product if account else None
        paid_at = _as_dt(row.get('paid_time')) or _as_dt(row.get('create_time')) or timezone.now()
        for index in range(1, count + 1):
            bucket_no = f"LEGACY-{row.get('uid')}-{row.get('id')}-{index}"[:32]
            bucket, created = BucketInstance.objects.update_or_create(
                bucket_no=bucket_no,
                defaults={
                    'spec': '17L',
                    'current_state': BucketState.WITH_CUSTOMER,
                    'current_holder_type': HolderType.CUSTOMER,
                    'current_holder_id': user.pk,
                    'product': product,
                    'customer': user,
                    'deliver_to_customer_time': paid_at,
                    'current_cycle_start': paid_at,
                    'deposit_paid': True,
                    'deposit_order_id': _as_int(row.get('order_id')),
                },
            )
            BucketLifecycleLog.objects.get_or_create(
                bucket=bucket, event='legacy_import',
                defaults={
                    'from_state': None,
                    'to_state': BucketState.WITH_CUSTOMER,
                    'operator_type': 'system',
                    'customer': user,
                    'remark': f"旧押金台账 #{row.get('id')}",
                    'occurred_at': paid_at,
                },
            )
            ctx.bump('bucket_instances', 'created' if created else 'updated')


def _import_vehicle_inventory(ctx, rows):
    for row in rows:
        vehicle = _existing('water_delivery.vehicle', row.get('vehicle_id'), Vehicle)
        if vehicle is None:
            ctx.bump('vehicle_inventory', 'skipped')
            continue
        _upsert(
            ctx, 'vehicle_inventory', 'water_delivery.vehicle_inventory', row.get('id'), VehicleInventory,
            {
                'vehicle': vehicle,
                'product_key': _as_int(row.get('product_id')),
                'product_name': '',
                'current_stock': _as_int(row.get('current_stock')),
                'total_in': _as_int(row.get('total_in')),
                'total_out': _as_int(row.get('total_out')),
                'empty_current': _as_int(row.get('empty_current')),
                'empty_total_in': _as_int(row.get('empty_total_in')),
                'empty_total_out': _as_int(row.get('empty_total_out')),
            },
            created=_as_dt(row.get('create_time')),
            updated=_as_dt(row.get('update_time')),
        )


def _import_vehicle_route_points(ctx, rows):
    for row in rows:
        vehicle = _existing('water_delivery.vehicle', row.get('vehicle_id'), Vehicle)
        if vehicle is None:
            ctx.bump('vehicle_route_points', 'skipped')
            continue
        target = _existing('water_delivery.route_point', row.get('id'), VehicleRoutePoint)
        defaults = {
            'vehicle': vehicle,
            'driver': _existing('water_delivery.delivery_man', row.get('driver_id'), DeliveryMan),
            'latitude': _as_decimal(row.get('latitude'), '0'),
            'longitude': _as_decimal(row.get('longitude'), '0'),
            'speed': _as_decimal(row.get('speed'), '0'),
            'direction': _as_decimal(row.get('direction'), '0'),
            'record_time': _ts(row.get('record_time')) or timezone.now(),
        }
        if target is None:
            target = VehicleRoutePoint.objects.create(**defaults)
            ctx.bump('vehicle_route_points', 'created')
        else:
            for field, value in defaults.items():
                setattr(target, field, value)
            target.save()
            ctx.bump('vehicle_route_points', 'updated')
        ctx.bind('water_delivery.route_point', row.get('id'), target.pk)


def _import_vehicle_locations(ctx, rows):
    for row in rows:
        vehicle = _existing('water_delivery.vehicle', row.get('vehicle_id'), Vehicle)
        if vehicle is None:
            continue
        VehicleLocation.objects.update_or_create(
            vehicle=vehicle,
            defaults={
                'driver': _existing('water_delivery.delivery_man', row.get('driver_id'), DeliveryMan),
                'latitude': _as_decimal(row.get('latitude'), '0'),
                'longitude': _as_decimal(row.get('longitude'), '0'),
                'speed': _as_decimal(row.get('speed'), '0'),
                'direction': _as_decimal(row.get('direction'), '0'),
                'record_time': _ts(row.get('record_time')) or timezone.now(),
            },
        )


def _import_vehicle_income(ctx, rows):
    for row in rows:
        vehicle = _existing('water_delivery.vehicle', row.get('vehicle_id'), Vehicle)
        company = _existing('water_delivery.logistics_company', row.get('company_id'), LogisticsCompany)
        if vehicle is None:
            ctx.bump('vehicle_income', 'skipped')
            continue
        if company is None:
            company = vehicle.company
        _upsert(
            ctx, 'vehicle_income', 'water_delivery.vehicle_income', row.get('id'), VehicleIncomeLog,
            {
                'vehicle': vehicle,
                'company': company,
                'income_type': _as_int(row.get('income_type'), 1),
                'ref_type': _trunc(row.get('ref_type'), 20),
                'ref_id': _as_int(row.get('ref_id')),
                'quantity': _as_int(row.get('quantity')),
                'unit_price': _as_decimal(row.get('unit_price'), '0'),
                'amount': _as_decimal(row.get('amount'), '0'),
                'income_date': _as_dt(row.get('income_date')).date() if _as_dt(row.get('income_date')) else timezone.localdate(),
            },
            created=_ts(row.get('create_time')),
        )


def _sum_field(rows, field):
    return sum((_as_decimal(row.get(field), '0') for row in rows), Decimal('0'))


def _legacy_unmapped(data, user_rows):
    cash_rows = [
        {
            'uid': row.get('uid'),
            'username': _trunc(row.get('phone') or row.get('account'), 150),
            'amount': str(_as_decimal(row.get('now_money'), '0')),
        }
        for row in user_rows
        if _as_decimal(row.get('now_money'), '0') != 0
    ]
    integral_rows = [
        _as_int(row.get('integral'), 0) for row in user_rows
        if _as_int(row.get('integral'), 0) != 0
    ]
    stored_value_rows = [
        _as_decimal(row.get('stored_value'), '0') for row in user_rows
        if _as_decimal(row.get('stored_value'), '0') != 0
    ]
    invoices = data.get('eb_water_invoice', [])
    invoice_links = data.get('eb_water_invoice_order', [])
    stocktake_items = data.get('eb_water_stocktake_item', [])
    transfer_items = data.get('eb_water_store_transfer_item', [])
    store_wallets = data.get('eb_water_store_wallet', [])
    bucket_refunds = data.get('eb_water_bucket_refund', [])
    ticket_refunds = data.get('eb_water_ticket_refund', [])
    delivery_fees = data.get('eb_water_delivery_fee', [])
    inventories = data.get('eb_store_water_inventory', [])
    movements = data.get('eb_water_stock_movement', [])
    old_orders = data.get('eb_store_order', [])
    old_carts = data.get('eb_store_order_cart_info', [])
    order_ids = {str(row.get('id')) for row in old_orders}
    cart_order_ids = {str(row.get('oid')) for row in old_carts}
    return {
        'user_cash': {
            'users': len(cash_rows),
            'amount': str(_sum_field(cash_rows, 'amount')),
            'details': cash_rows,
            'reason': '新库无用户现金钱包模型，未落库',
        },
        'user_stored_value': {
            'users': len(stored_value_rows),
            'amount': str(sum(stored_value_rows, Decimal('0'))),
            'reason': '旧库储值余额；本次储值卡业务走 stored_card，未落用户钱包',
        },
        'user_integral': {
            'users': len(integral_rows),
            'amount': str(sum(integral_rows)),
            'note': '已写入 UserIntegralLog 期初日志',
        },
        'order_lines': {
            'orders_without_items': sum(
                1 for row in old_orders if str(row.get('id')) not in cart_order_ids
            ),
            'orphan_cart_rows': sum(
                1 for row in old_carts if str(row.get('oid')) not in order_ids
            ),
            'reason': '旧订单本身无商品明细/购物车行指向已删除订单，金额已按订单头保留',
        },
        'invoices': {
            'headers': len(data.get('eb_user_invoice', [])),
            'invoices': len(invoices),
            'amount': str(_sum_field(invoices, 'total_amount')),
            'order_links': len(invoice_links),
            'reason': '新库无开票模块，未落库',
        },
        'stocktakes': {
            'sheets': len(data.get('eb_water_stocktake', [])),
            'items': len(stocktake_items),
            'diff_qty': str(sum((_as_int(row.get('diff_qty')) for row in stocktake_items), 0)),
            'reason': '新库无盘点模块，未落库',
        },
        'store_transfers': {
            'transfers': len(data.get('eb_water_store_transfer', [])),
            'items': len(transfer_items),
            'qty': str(sum((_as_int(row.get('qty')) for row in transfer_items), 0)),
            'reason': '新库无门店调拨模块，未落库',
        },
        'store_wallets': {
            'accounts': len(store_wallets),
            'total_balance': str(_sum_field(store_wallets, 'total_balance')),
            'available_balance': str(_sum_field(store_wallets, 'available_balance')),
            'frozen_balance': str(_sum_field(store_wallets, 'frozen_balance')),
            'reason': '新库无门店钱包模块，未落库',
        },
        'store_wallet_withdrawals': {
            'records': len(data.get('eb_store_water_wallet_withdraw', [])),
            'reason': '新库无门店钱包提现模块，未落库',
        },
        'bucket_refunds': {
            'records': len(bucket_refunds),
            'buckets': str(sum((_as_int(row.get('bucket_count')) for row in bucket_refunds), 0)),
            'amount': str(_sum_field(bucket_refunds, 'refund_amount')),
            'reason': '新库押金退款走四本账流水，旧独立退款单未逐单落库',
        },
        'ticket_refunds': {
            'records': len(ticket_refunds),
            'buckets': str(sum((_as_int(row.get('refund_buckets')) for row in ticket_refunds), 0)),
            'amount': str(_sum_field(ticket_refunds, 'refund_amount')),
            'reason': '新库水票退款走账本流水，旧独立退款单未逐单落库',
        },
        'delivery_fees': {
            'records': len(delivery_fees),
            'amount': str(_sum_field(delivery_fees, 'fee_amount')),
            'reason': '新库配送费并入订单/配送流程，旧独立配送费单未逐单落库',
        },
        'store_inventory': {
            'accounts': len(inventories),
            'current_stock': str(sum((_as_int(row.get('current_stock')) for row in inventories), 0)),
            'reason': '新库物理桶库存由车辆库存与桶实例推导，旧门店库存快照未落库',
        },
        'stock_movements': {
            'records': len(movements),
            'quantity': str(sum((_as_int(row.get('quantity')) for row in movements), 0)),
            'reason': '旧库存流水未逐条落库，库存以车辆库存/桶实例为准',
        },
        'bucket_reconcile_logs': {
            'records': len(data.get('eb_water_bucket_reconcile_log', [])),
            'reason': '旧对账日志仅审计用途，未落库',
        },
        'sms_logs': {
            'records': len(data.get('eb_water_sms_log', [])),
            'reason': '旧短信日志仅审计用途，未落库',
        },
        'stored_card_batches': len(data.get('eb_stored_card_batch', [])),
        'stored_cards': len(data.get('eb_stored_card', [])),
        'stored_card_rewards': len(data.get('eb_stored_card_reward', [])),
        'tracked_unmapped_tables_included': True,
    }


def import_legacy_full(dump_path, *, strict=False, dry_run=False):
    """全量导入；事务内执行，dry_run 完成后回滚。"""
    ctx = ImportContext(strict=strict, dry_run=dry_run)
    data, _ = load_dump(dump_path, TABLES)
    unmapped = {}

    with transaction.atomic():
        _import_regions(ctx, data.get('eb_water_region', []))
        _import_users(ctx, data.get('eb_user', []))
        _import_login_aliases(ctx, data.get('eb_user', []))
        _import_integral_openings(ctx, data.get('eb_user', []))
        _ensure_referenced_users(ctx, (
            data.get('eb_water_ticket_account', []),
            data.get('eb_water_bucket_deposit', []),
            data.get('eb_water_ticket_verify', []),
            data.get('eb_store_order', []),
            data.get('eb_store_order_cart_info', []),
        ))
        _import_wechat_bindings(ctx, data.get('eb_wechat_user', []))
        _import_addresses(ctx, data.get('eb_user_address', []))
        _import_stores(ctx, data.get('eb_system_store', []))
        _link_regions_and_stores(ctx, data.get('eb_system_store', []))
        _import_categories(ctx, data.get('eb_store_category', []))
        _import_products(
            ctx, data.get('eb_store_product', []),
            data.get('eb_store_product_attr_value', []),
            data.get('eb_store_product_attr_value', []),
        )
        _link_product_categories(ctx, data.get('eb_store_product_cate', []))
        _ensure_missing_products(ctx, data.get('eb_water_ticket_account', []))
        _import_product_configs(ctx, data.get('eb_water_product_config', []))
        _link_water_base_products(
            ctx, data.get('eb_store_product', []), data.get('eb_water_product_config', []),
        )
        _import_companies(ctx, data.get('eb_logistics_company', []))
        _import_delivery_men(ctx, data.get('eb_water_delivery_man', []))
        _import_vehicles(ctx, data.get('eb_vehicle', []))
        _import_orders(
            ctx, data.get('eb_store_order', []),
            data.get('eb_store_order_cart_info', []),
        )
        _import_delivery_orders(ctx, data.get('eb_water_delivery_order', []))
        _import_delivery_order_men(ctx, data.get('eb_water_delivery_order_man', []))
        _import_water_details(ctx, data.get('eb_water_delivery_order', []))

        ledger_report = import_water_ledgers(
            dump_path, strict=strict, dry_run=False,
        )
        ctx.stats['ticket_ledgers'] = {
            'created': sum(v.get('created', 0) for v in ledger_report['stats'].values()),
            'updated': sum(v.get('updated', 0) for v in ledger_report['stats'].values()),
            'skipped': sum(v.get('skipped', 0) for v in ledger_report['stats'].values()),
        }
        ctx.errors.extend(ledger_report['errors'])
        _import_ticket_verifies(ctx, data.get('eb_water_ticket_verify', []))
        _import_bucket_instances(ctx, data.get('eb_water_bucket_deposit', []))
        _import_stored_card_faces(ctx, data.get('eb_stored_card_face', []))
        _import_brokerage(
            ctx, data.get('eb_division_brokerage_rule', []),
            data.get('eb_user_brokerage', []),
            data.get('eb_user_brokerage_debt', []),
            data.get('eb_user_brokerage_frozen', []),
        )
        _reconcile_brokerage_balances(ctx, data.get('eb_user', []))
        _import_spread(ctx, data.get('eb_user_spread', []), data.get('eb_spread_apply', []))
        _import_split_master(
            ctx, data.get('eb_split_account', []), data.get('eb_split_fund_pool', []),
            data.get('eb_split_rule', []), data.get('eb_split_rule_item', []),
        )
        _import_split_transactions(
            ctx, data.get('eb_split_order', []), data.get('eb_split_record', []),
            data.get('eb_split_deposit_custody', []), data.get('eb_split_refund_log', []),
            data.get('eb_split_company_balance', []),
        )
        _import_vehicle_inventory(ctx, data.get('eb_vehicle_inventory', []))
        _import_vehicle_route_points(ctx, data.get('eb_vehicle_route_point', []))
        _import_vehicle_locations(ctx, data.get('eb_vehicle_location', []))
        _import_vehicle_income(ctx, data.get('eb_vehicle_income_log', []))

        unmapped = _legacy_unmapped(data, data.get('eb_user', []))
        if dry_run:
            transaction.set_rollback(True)

    return {
        'dry_run': dry_run,
        'stats': dict(ctx.stats),
        'errors': ctx.errors,
        'discrepancies': ctx.discrepancies,
        'unmapped': unmapped,
    }
