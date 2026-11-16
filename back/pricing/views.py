from datetime import date
from decimal import Decimal, InvalidOperation

from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from common_doc.models import Currency, UOM
from partners.models import BusinessPartner
from products.models import Sku
from roles.permissions import has_permission, require_permission

from . import services
from .models import DiscountBreak, DiscountSchema, PriceList, PriceListVersion, ProductPrice
from .serializers import (
    DiscountBreakSerializer,
    DiscountSchemaSerializer,
    PriceListSerializer,
    PriceListVersionSerializer,
    ProductPriceSerializer,
)


def _paginate(request, queryset):
    page = max(int(request.GET.get('page', 1) or 1), 1)
    page_size = min(max(int(request.GET.get('page_size', 20) or 20), 1), 200)
    start = (page - 1) * page_size
    return {
        'count': queryset.count(),
        'page': page,
        'page_size': page_size,
        'results': queryset[start:start + page_size],
    }


def _not_found(message):
    return Response({'error': message}, status=status.HTTP_404_NOT_FOUND)


def _guard(request, permission_key):
    """同一端点按方法区分权限时的守卫，返回错误响应或 None。"""
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return Response({'detail': '需要身份认证'}, status=status.HTTP_401_UNAUTHORIZED)
    if not has_permission(user, permission_key):
        return Response(
            {'detail': f'权限不足：{permission_key}', 'permission': permission_key},
            status=status.HTTP_403_FORBIDDEN,
        )
    return None


def _get_or_404(Model, pk, message):
    obj = Model.objects.filter(pk=pk).first()
    if obj is None:
        return None, _not_found(message)
    return obj, None


# ---------------------------------------------------------------------------
# 价目表
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('pricing:list:view')
def list_price_lists(request):
    qs = PriceList.objects.select_related('currency', 'discount_schema').all()
    list_type = request.GET.get('list_type')
    if list_type:
        qs = qs.filter(list_type=list_type)
    active = request.GET.get('is_active')
    if active in ('0', '1'):
        qs = qs.filter(is_active=active == '1')
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(code__icontains=q) | qs.filter(name__icontains=q)
    page = _paginate(request, qs)
    page['results'] = PriceListSerializer(page['results'], many=True).data
    return Response(page)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('pricing:list:create')
def create_price_list(request):
    serializer = PriceListSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    serializer.save(created_by=request.user)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def price_list_detail(request, pk):
    price_list, error = _get_or_404(PriceList, pk, '价目表不存在')
    if error:
        return error
    if request.method == 'GET':
        if err := _guard(request, 'pricing:list:view'):
            return err
        return Response(PriceListSerializer(price_list).data)
    if request.method == 'PUT':
        if err := _guard(request, 'pricing:list:update'):
            return err
        serializer = PriceListSerializer(price_list, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save()
        return Response(serializer.data)
    if err := _guard(request, 'pricing:list:delete'):
        return err
    price_list.delete()
    return Response({'message': '删除成功'})


# ---------------------------------------------------------------------------
# 价目表版本
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('pricing:version:view')
def list_versions(request, price_list_id):
    price_list, error = _get_or_404(PriceList, price_list_id, '价目表不存在')
    if error:
        return error
    qs = price_list.versions.all()
    page = _paginate(request, qs)
    page['results'] = PriceListVersionSerializer(page['results'], many=True).data
    return Response(page)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('pricing:version:create')
def create_version(request, price_list_id):
    price_list, error = _get_or_404(PriceList, price_list_id, '价目表不存在')
    if error:
        return error
    serializer = PriceListVersionSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    version_no = serializer.validated_data.get('version_no') or 1
    if price_list.versions.filter(version_no=version_no).exists():
        return Response({'error': f'版本号 {version_no} 已存在'}, status=status.HTTP_400_BAD_REQUEST)
    serializer.save(price_list=price_list)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def version_detail(request, pk):
    version, error = _get_or_404(PriceListVersion, pk, '价目表版本不存在')
    if error:
        return error
    if request.method == 'GET':
        if err := _guard(request, 'pricing:version:view'):
            return err
        return Response(PriceListVersionSerializer(version).data)
    if request.method == 'PUT':
        if err := _guard(request, 'pricing:version:update'):
            return err
        serializer = PriceListVersionSerializer(version, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save()
        return Response(serializer.data)
    if err := _guard(request, 'pricing:version:delete'):
        return err
    version.delete()
    return Response({'message': '删除成功'})


# ---------------------------------------------------------------------------
# 商品价格
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('pricing:price:view')
def list_prices(request):
    qs = ProductPrice.objects.select_related(
        'sku__product', 'partner', 'uom', 'discount_schema', 'version__price_list',
    ).all()
    version_id = request.GET.get('version_id')
    if version_id:
        qs = qs.filter(version_id=version_id)
    price_list_id = request.GET.get('price_list_id')
    if price_list_id:
        qs = qs.filter(version__price_list_id=price_list_id)
    sku_id = request.GET.get('sku_id')
    if sku_id:
        qs = qs.filter(sku_id=sku_id)
    page = _paginate(request, qs)
    page['results'] = ProductPriceSerializer(page['results'], many=True).data
    return Response(page)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('pricing:price:create')
def create_price(request, version_id):
    version, error = _get_or_404(PriceListVersion, version_id, '价目表版本不存在')
    if error:
        return error
    serializer = ProductPriceSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    serializer.save(version=version)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def price_detail(request, pk):
    price, error = _get_or_404(ProductPrice, pk, '商品价格不存在')
    if error:
        return error
    if request.method == 'GET':
        if err := _guard(request, 'pricing:price:view'):
            return err
        return Response(ProductPriceSerializer(price).data)
    if request.method == 'PUT':
        if err := _guard(request, 'pricing:price:update'):
            return err
        serializer = ProductPriceSerializer(price, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save()
        return Response(serializer.data)
    if err := _guard(request, 'pricing:price:delete'):
        return err
    price.delete()
    return Response({'message': '删除成功'})


# ---------------------------------------------------------------------------
# 折扣方案
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('pricing:discount:view')
def list_discount_schemas(request):
    qs = DiscountSchema.objects.all()
    schema_type = request.GET.get('schema_type')
    if schema_type:
        qs = qs.filter(schema_type=schema_type)
    page = _paginate(request, qs)
    page['results'] = DiscountSchemaSerializer(page['results'], many=True).data
    return Response(page)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('pricing:discount:create')
def create_discount_schema(request):
    serializer = DiscountSchemaSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def discount_schema_detail(request, pk):
    schema, error = _get_or_404(DiscountSchema, pk, '折扣方案不存在')
    if error:
        return error
    if request.method == 'GET':
        if err := _guard(request, 'pricing:discount:view'):
            return err
        return Response(DiscountSchemaSerializer(schema).data)
    if request.method == 'PUT':
        if err := _guard(request, 'pricing:discount:update'):
            return err
        serializer = DiscountSchemaSerializer(schema, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save()
        return Response(serializer.data)
    if err := _guard(request, 'pricing:discount:delete'):
        return err
    schema.delete()
    return Response({'message': '删除成功'})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('pricing:discount:view')
def list_discount_breaks(request, schema_id):
    schema, error = _get_or_404(DiscountSchema, schema_id, '折扣方案不存在')
    if error:
        return error
    qs = schema.breaks.select_related('category', 'partner').all()
    page = _paginate(request, qs)
    page['results'] = DiscountBreakSerializer(page['results'], many=True).data
    return Response(page)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('pricing:discount:create')
def create_discount_break(request, schema_id):
    schema, error = _get_or_404(DiscountSchema, schema_id, '折扣方案不存在')
    if error:
        return error
    serializer = DiscountBreakSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    serializer.save(schema=schema)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def discount_break_detail(request, pk):
    brk, error = _get_or_404(DiscountBreak, pk, '折扣档不存在')
    if error:
        return error
    if request.method == 'PUT':
        if err := _guard(request, 'pricing:discount:update'):
            return err
        serializer = DiscountBreakSerializer(brk, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save()
        return Response(serializer.data)
    if err := _guard(request, 'pricing:discount:delete'):
        return err
    brk.delete()
    return Response({'message': '删除成功'})


# ---------------------------------------------------------------------------
# 取价
# ---------------------------------------------------------------------------

def _decimal_param(request, name, default=None):
    raw = request.GET.get(name)
    if raw in (None, ''):
        return default
    try:
        return Decimal(raw)
    except InvalidOperation:
        raise ValueError(f'{name} 不是合法数字')


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('pricing:quote:view')
def quote_price(request):
    sku_id = request.GET.get('sku_id')
    if not sku_id:
        return Response({'error': '缺少 sku_id'}, status=status.HTTP_400_BAD_REQUEST)
    sku = Sku.objects.select_related('product').filter(pk=sku_id).first()
    if sku is None:
        return Response({'error': 'SKU 不存在'}, status=status.HTTP_400_BAD_REQUEST)

    partner = None
    if request.GET.get('partner_id'):
        partner = BusinessPartner.objects.filter(pk=request.GET.get('partner_id')).first()
        if partner is None:
            return Response({'error': '客户不存在'}, status=status.HTTP_400_BAD_REQUEST)

    currency = None
    if request.GET.get('currency_id'):
        currency = Currency.objects.filter(pk=request.GET.get('currency_id')).first()
        if currency is None:
            return Response({'error': '币种不存在'}, status=status.HTTP_400_BAD_REQUEST)

    uom = None
    if request.GET.get('uom_id'):
        uom = UOM.objects.filter(pk=request.GET.get('uom_id')).first()
        if uom is None:
            return Response({'error': '计量单位不存在'}, status=status.HTTP_400_BAD_REQUEST)

    on_date = None
    if request.GET.get('date'):
        try:
            on_date = date.fromisoformat(request.GET['date'])
        except ValueError:
            return Response({'error': 'date 必须是 YYYY-MM-DD'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        qty = _decimal_param(request, 'qty', Decimal('1'))
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    list_type = request.GET.get('list_type') or PriceList.ListType.SALES
    if list_type not in PriceList.ListType.values:
        return Response({'error': 'list_type 必须是 purchase/sales'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        result = services.resolve_price(
            sku, qty=qty, list_type=list_type, partner=partner,
            on_date=on_date, currency=currency, uom=uom,
        )
    except services.PricingError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    return Response({
        'sku_id': sku.pk,
        'sku_code': sku.code,
        'list_type': list_type,
        'price_list_id': result['price_list'].pk,
        'price_list_code': result['price_list'].code,
        'version_id': result['version'].pk,
        'version_no': result['version'].version_no,
        'pricing_mode': result['version'].pricing_mode,
        'base_price': str(result['base_price']),
        'discount_percent': str(result['discount_percent']),
        'final_price': str(result['final_price']),
        'currency_code': result['currency'].code,
        'uom_id': result['uom'].pk if result['uom'] else None,
        'uom_symbol': result['uom'].symbol if result['uom'] else '',
        'partner_id': partner.pk if partner else None,
        'qty': str(qty),
        'date': (on_date or date.today()).isoformat(),
    })
