"""DIY 页面组件协议：校验、规范化与公开端数据注入。"""
import copy
import re
import uuid
from datetime import timedelta

from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers

from .sanitizer import is_safe_url, sanitize_html

MAX_COMPONENTS = 60
MAX_LIST_ITEMS = 24
MAX_MENU_GROUPS = 15
MAX_MENU_PRODUCTS = 20

COMPONENT_TYPES = {
    'banner': '轮播图',
    'image': '单图',
    'text': '文本',
    'nav': '图标导航',
    'product_grid': '商品橱窗',
    'category_nav': '分类导航',
    'menu_products': '分类点单',
    'spacer': '辅助空白',
    'notice': '公告条',
    'countdown': '倒计时',
    'video': '视频',
    'coupon': '优惠券',
    'rich_text': '富文本',
}

ALIGN_CHOICES = ('left', 'center', 'right')
COLOR_RE = re.compile(r'^(#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6}|rgba?\([\d\s.,%]+\)|transparent|[a-zA-Z]{3,20})$')
CODE_RE = re.compile(r'^[a-zA-Z][a-zA-Z0-9_-]{1,49}$')


def _error(index, message):
    raise serializers.ValidationError(f'第 {index + 1} 个区块：{message}')


def _text(value, max_len, label, required=False, default=''):
    if value is None:
        value = default
    if not isinstance(value, str):
        raise serializers.ValidationError(f'{label}必须是字符串')
    value = value.strip()
    if required and not value:
        raise serializers.ValidationError(f'{label}不能为空')
    if len(value) > max_len:
        raise serializers.ValidationError(f'{label}不能超过 {max_len} 个字符')
    return value


def _int(value, default, low, high, label):
    if value is None or value == '':
        return default
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise serializers.ValidationError(f'{label}必须是整数')
    if number < low or number > high:
        raise serializers.ValidationError(f'{label}需在 {low}-{high} 之间')
    return number


def _optional_int(value, label):
    if value is None or value == '':
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise serializers.ValidationError(f'{label}必须是整数')
    if number <= 0:
        raise serializers.ValidationError(f'{label}不合法')
    return number


def _bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).lower() in ('1', 'true', 'yes', 'on')


def _color(value, label):
    value = (value or '').strip()
    if value and not COLOR_RE.match(value):
        raise serializers.ValidationError(f'{label}不是合法颜色值')
    return value


def _image(value, label='图片', required=True):
    value = (value or '').strip()
    if not value:
        if required:
            raise serializers.ValidationError(f'{label}不能为空')
        return ''
    if not is_safe_url(value):
        raise serializers.ValidationError(f'{label}地址不合法')
    return value


def _link(value):
    value = (value or '').strip()
    if not value:
        return ''
    if not is_safe_url(value, schemes=('http', 'https', 'tel', 'mailto')):
        raise serializers.ValidationError('跳转链接不合法')
    return value


def _int_list(value, label, max_items):
    if value is None:
        return []
    if not isinstance(value, list):
        raise serializers.ValidationError(f'{label}必须是数组')
    result = []
    for item in value:
        try:
            number = int(item)
        except (TypeError, ValueError):
            raise serializers.ValidationError(f'{label}包含非法 ID')
        if number <= 0:
            raise serializers.ValidationError(f'{label}包含非法 ID')
        if number not in result:
            result.append(number)
    if len(result) > max_items:
        raise serializers.ValidationError(f'{label}最多 {max_items} 项')
    return result


def _items(value, label, min_items, max_items):
    if not isinstance(value, list) or len(value) < min_items:
        raise serializers.ValidationError(f'{label}至少需要 {min_items} 项')
    if len(value) > max_items:
        raise serializers.ValidationError(f'{label}最多 {max_items} 项')
    return value


def _normalize_banner(props, index):
    items = _items(props.get('items'), '轮播图片', 1, 10)
    clean = []
    for item in items:
        if not isinstance(item, dict):
            _error(index, '轮播项格式不正确')
        clean.append({
            'image': _image(item.get('image'), '轮播图片'),
            'title': _text(item.get('title'), 60, '轮播标题'),
            'link': _link(item.get('link')),
        })
    return {
        'items': clean,
        'height': _int(props.get('height'), 160, 80, 600, '轮播高度'),
        'radius': _int(props.get('radius'), 0, 0, 32, '圆角'),
    }


def _normalize_image(props, index):
    return {
        'image': _image(props.get('image'), '图片'),
        'link': _link(props.get('link')),
        'alt': _text(props.get('alt'), 100, '图片描述'),
        'bg_color': _color(props.get('bg_color'), '背景色'),
    }

def _normalize_text(props, index):
    align = (props.get('align') or 'left').strip()
    if align not in ALIGN_CHOICES:
        _error(index, '对齐方式不合法')
    return {
        'content': _text(props.get('content'), 2000, '文本内容', required=True),
        'align': align,
        'color': _color(props.get('color'), '文字颜色'),
        'bg_color': _color(props.get('bg_color'), '背景色'),
        'font_size': _int(props.get('font_size'), 16, 12, 40, '字号'),
        'padding': _int(props.get('padding'), 12, 0, 40, '内边距'),
    }


def _normalize_nav(props, index):
    items = _items(props.get('items'), '导航项', 1, 12)
    clean = []
    for item in items:
        if not isinstance(item, dict):
            _error(index, '导航项格式不正确')
        icon = _text(item.get('icon'), 500, '导航图标')
        if icon and (icon.startswith('http') or icon.startswith('/')) and not is_safe_url(icon):
            _error(index, '导航图标地址不合法')
        clean.append({
            'title': _text(item.get('title'), 20, '导航标题', required=True),
            'icon': icon,
            'link': _link(item.get('link')),
        })
    return {
        'items': clean,
        'columns': _int(props.get('columns'), 4, 3, 5, '每行数量'),
        'bg_color': _color(props.get('bg_color'), '背景色'),
    }


def _normalize_product_grid(props, index):
    return {
        'title': _text(props.get('title'), 60, '橱窗标题'),
        'product_ids': _int_list(props.get('product_ids'), '商品', MAX_LIST_ITEMS),
        'columns': _int(props.get('columns'), 2, 2, 3, '每行数量'),
        'show_price': _bool(props.get('show_price'), True),
    }


def _normalize_category_nav(props, index):
    return {
        'title': _text(props.get('title'), 60, '分类导航标题'),
        'category_ids': _int_list(props.get('category_ids'), '分类', 20),
        'columns': _int(props.get('columns'), 4, 4, 5, '每行数量'),
    }


def _normalize_menu_products(props, index):
    groups = _items(props.get('groups'), '分类分组', 1, MAX_MENU_GROUPS)
    clean = []
    for group_index, group in enumerate(groups):
        if not isinstance(group, dict):
            _error(index, f'第 {group_index + 1} 个分类分组格式不正确')
        title = _text(group.get('title'), 20, '分组标题', required=True)
        icon = _text(group.get('icon'), 20, '分组图标')
        if icon and (icon.startswith('http') or icon.startswith('/')) and not is_safe_url(icon):
            _error(index, f'分组「{title}」的图标地址不合法')
        clean.append({
            'category_id': _optional_int(group.get('category_id'), '分组分类'),
            'title': title,
            'subtitle': _text(group.get('subtitle'), 60, '分组副标题'),
            'badge': _text(group.get('badge'), 10, '分组角标'),
            'icon': icon,
            'product_ids': _int_list(
                group.get('product_ids'), f'分组「{title}」的商品', MAX_MENU_PRODUCTS
            ),
        })
    return {
        'groups': clean,
        'show_description': _bool(props.get('show_description'), True),
        'show_tags': _bool(props.get('show_tags'), True),
        'show_original_price': _bool(props.get('show_original_price'), True),
        'height': _int(props.get('height'), 520, 300, 900, '区块高度'),
        'bg_color': _color(props.get('bg_color'), '背景色'),
    }


def _normalize_spacer(props, index):
    return {
        'height': _int(props.get('height'), 20, 4, 200, '空白高度'),
        'bg_color': _color(props.get('bg_color'), '背景色'),
    }


def _normalize_notice(props, index):
    return {
        'text': _text(props.get('text'), 200, '公告内容', required=True),
        'icon': _text(props.get('icon'), 20, '公告图标'),
        'link': _link(props.get('link')),
        'bg_color': _color(props.get('bg_color'), '背景色'),
        'color': _color(props.get('color'), '文字颜色'),
    }


def _normalize_countdown(props, index):
    end_time = _text(props.get('end_time'), 40, '结束时间', required=True)
    parsed = parse_datetime(end_time.replace('Z', '+00:00'))
    if parsed is None:
        _error(index, '结束时间格式不正确')
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed)
    return {
        'title': _text(props.get('title'), 60, '倒计时标题'),
        'end_time': parsed.isoformat(),
        'bg_color': _color(props.get('bg_color'), '背景色'),
        'text_color': _color(props.get('text_color'), '文字颜色'),
    }


def _normalize_video(props, index):
    url = (props.get('url') or '').strip()
    if not url or not is_safe_url(url):
        raise serializers.ValidationError('视频地址不合法')
    poster = (props.get('poster') or '').strip()
    if poster and not is_safe_url(poster):
        raise serializers.ValidationError('视频封面地址不合法')
    return {
        'title': _text(props.get('title'), 60, '视频标题'),
        'url': url,
        'poster': poster,
    }


def _normalize_coupon(props, index):
    return {
        'title': _text(props.get('title'), 60, '优惠券标题'),
        'coupon_ids': _int_list(props.get('coupon_ids'), '优惠券', 10),
        'columns': _int(props.get('columns'), 1, 1, 2, '每行数量'),
    }


def _normalize_rich_text(props, index):
    html = props.get('html')
    if not isinstance(html, str) or not html.strip():
        raise serializers.ValidationError('富文本内容不能为空')
    if len(html) > 20000:
        raise serializers.ValidationError('富文本内容不能超过 20000 个字符')
    clean = sanitize_html(html)
    if not clean:
        raise serializers.ValidationError('富文本内容清洗后为空')
    return {'html': clean}


NORMALIZERS = {
    'banner': _normalize_banner,
    'image': _normalize_image,
    'text': _normalize_text,
    'nav': _normalize_nav,
    'product_grid': _normalize_product_grid,
    'category_nav': _normalize_category_nav,
    'menu_products': _normalize_menu_products,
    'spacer': _normalize_spacer,
    'notice': _normalize_notice,
    'countdown': _normalize_countdown,
    'video': _normalize_video,
    'coupon': _normalize_coupon,
    'rich_text': _normalize_rich_text,
}


def normalize_components(raw):
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise serializers.ValidationError('组件配置必须是数组')
    if len(raw) > MAX_COMPONENTS:
        raise serializers.ValidationError(f'单页最多 {MAX_COMPONENTS} 个区块')
    result = []
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            _error(index, '区块格式不正确')
        component_type = item.get('type')
        if component_type not in COMPONENT_TYPES:
            _error(index, f'不支持的区块类型 {component_type}')
        props = item.get('props') or {}
        if not isinstance(props, dict):
            _error(index, '区块属性必须是对象')
        try:
            normalized = NORMALIZERS[component_type](props, index)
        except serializers.ValidationError as exc:
            detail = exc.detail
            if isinstance(detail, list):
                detail = detail[0]
            _error(index, str(detail))
        component_id = item.get('id') or f'c{uuid.uuid4().hex[:10]}'
        if not isinstance(component_id, str) or len(component_id) > 64:
            _error(index, '区块 ID 不合法')
        result.append({'id': component_id, 'type': component_type, 'props': normalized})
    return result


def _product_card(product):
    skus = [sku for sku in product.skus.all() if sku.is_active]
    prices = [sku.price for sku in skus]
    cheapest = min(skus, key=lambda sku: sku.price) if skus else None
    original_price = getattr(cheapest, 'original_price', None)
    spec_names = []
    for sku in skus:
        for spec in sku.specs.all():
            if spec.name not in spec_names:
                spec_names.append(spec.name)
    image = getattr(product, 'featured_image', None)
    return {
        'id': product.id,
        'title': product.title,
        'summary': product.summary or '',
        'tags': [tag.name for tag in product.tags.all()][:6],
        'spec_display': ' / '.join(spec_names[:8]),
        'price_min': str(min(prices)) if prices else '0',
        'price_max': str(max(prices)) if prices else '0',
        'original_price': str(original_price) if original_price else '',
        'featured_image': {'url': image.url} if image else None,
    }


def _enrich_product_grid(props):
    from products.models import Product

    ids = props.get('product_ids') or []
    if not ids:
        props['products'] = []
        return
    products = (
        Product.objects.filter(id__in=ids, status='published', mall_listing__status='on_sale')
        .select_related('featured_image')
        .prefetch_related('skus__specs', 'tags')
    )
    found = {product.id: product for product in products}
    props['products'] = [_product_card(found[pid]) for pid in ids if pid in found]


def _enrich_menu_products(props):
    from products.models import Product

    groups = props.get('groups') or []
    all_ids = []
    for group in groups:
        for pid in group.get('product_ids') or []:
            if pid not in all_ids:
                all_ids.append(pid)
    found = {}
    if all_ids:
        products = (
            Product.objects.filter(id__in=all_ids, status='published', mall_listing__status='on_sale')
            .select_related('featured_image')
            .prefetch_related('skus__specs', 'tags')
        )
        found = {product.id: product for product in products}
    for group in groups:
        group['products'] = [
            _product_card(found[pid])
            for pid in group.get('product_ids') or []
            if pid in found
        ]


def _enrich_category_nav(props):
    from content.models import Category

    ids = props.get('category_ids') or []
    categories = Category.objects.filter(parent__isnull=True)
    if ids:
        categories = categories.filter(id__in=ids)
    categories = categories.order_by('name')[:10]
    props['categories'] = [
        {'id': category.id, 'name': category.name, 'slug': category.slug}
        for category in categories
    ]


def _enrich_coupon(props):
    from coupon.models import Coupon

    now = timezone.now()
    ids = props.get('coupon_ids') or []
    coupons = Coupon.objects.filter(status='active', start_at__lte=now, end_at__gte=now)
    if ids:
        coupons = coupons.filter(id__in=ids)
    props['coupons'] = [
        {
            'id': coupon.id,
            'name': coupon.name,
            'type': coupon.type,
            'value': str(coupon.value),
            'min_order_amount': str(coupon.min_order_amount),
            'description': coupon.description,
            'end_at': coupon.end_at.isoformat(),
        }
        for coupon in coupons[:10]
    ]


def _enrich_countdown(props):
    try:
        end = parse_datetime(props.get('end_time', ''))
    except (TypeError, ValueError):
        end = None
    if end is not None and timezone.is_naive(end):
        end = timezone.make_aware(end)
    now = timezone.now()
    if end is not None and end <= now:
        props['end_time'] = (now + timedelta(seconds=1)).isoformat()
    props['server_time'] = now.isoformat()


def enrich_components(components):
    """公开端注入实时商品/分类/优惠券数据；商品以已发布且商城在售为准。"""
    result = copy.deepcopy(components or [])
    for component in result:
        component_type = component.get('type')
        props = component.get('props')
        if not isinstance(props, dict):
            continue
        if component_type == 'product_grid':
            _enrich_product_grid(props)
        elif component_type == 'menu_products':
            _enrich_menu_products(props)
        elif component_type == 'category_nav':
            _enrich_category_nav(props)
        elif component_type == 'coupon':
            _enrich_coupon(props)
        elif component_type == 'countdown':
            _enrich_countdown(props)
    return result
