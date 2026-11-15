"""UOM / 币种 / 汇率 REST 接口（spec §4.5/§4.6）。"""
from decimal import Decimal, InvalidOperation

from django.db.models import ProtectedError, Q
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from . import fx
from .models import ConversionRate, Currency, UOM, UOMConversion
from .serializers import (
    ConversionRateSerializer,
    CurrencySerializer,
    UOMConversionSerializer,
    UOMSerializer,
)
from .uom import UomError

AUTH = [TokenAuthentication, SessionAuthentication]


def _bad_request(payload):
    return Response(payload, status=status.HTTP_400_BAD_REQUEST)


# ---------------------------------------------------------------- UOM


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('settings:uom:view')
def uom_list(request):
    qs = UOM.objects.all()
    is_active = request.query_params.get('is_active')
    if is_active in ('true', 'false'):
        qs = qs.filter(is_active=is_active == 'true')
    search = (request.query_params.get('search') or '').strip()
    if search:
        qs = qs.filter(Q(name__icontains=search) | Q(symbol__icontains=search))
    data = UOMSerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('settings:uom:create')
def uom_create(request):
    serializer = UOMSerializer(data=request.data)
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    uom = serializer.save()
    return Response(UOMSerializer(uom).data, status=status.HTTP_201_CREATED)


@api_view(['PUT', 'PATCH'])
@authentication_classes(AUTH)
@require_permission('settings:uom:update')
def uom_update(request, pk):
    uom = UOM.objects.filter(pk=pk).first()
    if uom is None:
        return Response({'error': '计量单位不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = UOMSerializer(uom, data=request.data, partial=request.method == 'PATCH')
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    serializer.save()
    return Response(UOMSerializer(uom).data)


@api_view(['DELETE'])
@authentication_classes(AUTH)
@require_permission('settings:uom:delete')
def uom_delete(request, pk):
    uom = UOM.objects.filter(pk=pk).first()
    if uom is None:
        return Response({'error': '计量单位不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        uom.delete()
    except ProtectedError:
        return _bad_request({'error': '该计量单位已被物料或单据使用，无法删除'})
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('settings:uom:view')
def uom_conversion_list(request):
    qs = UOMConversion.objects.select_related('from_uom', 'to_uom').all()
    from_uom = request.query_params.get('from_uom')
    if from_uom:
        qs = qs.filter(from_uom_id=from_uom)
    to_uom = request.query_params.get('to_uom')
    if to_uom:
        qs = qs.filter(to_uom_id=to_uom)
    data = UOMConversionSerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('settings:uom:create')
def uom_conversion_create(request):
    serializer = UOMConversionSerializer(data=request.data)
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    conversion = serializer.save()
    return Response(UOMConversionSerializer(conversion).data, status=status.HTTP_201_CREATED)


@api_view(['DELETE'])
@authentication_classes(AUTH)
@require_permission('settings:uom:delete')
def uom_conversion_delete(request, pk):
    conversion = UOMConversion.objects.filter(pk=pk).first()
    if conversion is None:
        return Response({'error': '单位换算不存在'}, status=status.HTTP_404_NOT_FOUND)
    conversion.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------- 币种


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('settings:currency:view')
def currency_list(request):
    qs = Currency.objects.all()
    is_active = request.query_params.get('is_active')
    if is_active in ('true', 'false'):
        qs = qs.filter(is_active=is_active == 'true')
    search = (request.query_params.get('search') or '').strip()
    if search:
        qs = qs.filter(Q(code__icontains=search) | Q(name__icontains=search))
    data = CurrencySerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data), 'base_code': fx.base_currency_code()})


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('settings:currency:create')
def currency_create(request):
    serializer = CurrencySerializer(data=request.data)
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    currency = serializer.save()
    return Response(CurrencySerializer(currency).data, status=status.HTTP_201_CREATED)


@api_view(['PUT', 'PATCH'])
@authentication_classes(AUTH)
@require_permission('settings:currency:update')
def currency_update(request, pk):
    currency = Currency.objects.filter(pk=pk).first()
    if currency is None:
        return Response({'error': '币种不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = CurrencySerializer(currency, data=request.data, partial=request.method == 'PATCH')
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    serializer.save()
    return Response(CurrencySerializer(currency).data)


@api_view(['DELETE'])
@authentication_classes(AUTH)
@require_permission('settings:currency:delete')
def currency_delete(request, pk):
    currency = Currency.objects.filter(pk=pk).first()
    if currency is None:
        return Response({'error': '币种不存在'}, status=status.HTTP_404_NOT_FOUND)
    if currency.is_base or currency.code == fx.base_currency_code():
        return _bad_request({'error': '本位币不可删除'})
    if currency.rates_out.exists() or currency.rates_in.exists():
        return _bad_request({'error': '该币种已维护汇率，请先删除汇率'})
    currency.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------- 汇率


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('settings:currency:view')
def conversion_rate_list(request):
    qs = ConversionRate.objects.select_related('from_currency', 'to_currency').all()
    from_currency = request.query_params.get('from_currency')
    if from_currency:
        qs = qs.filter(
            Q(from_currency_id=from_currency) | Q(from_currency__code__iexact=from_currency)
        )
    to_currency = request.query_params.get('to_currency')
    if to_currency:
        qs = qs.filter(
            Q(to_currency_id=to_currency) | Q(to_currency__code__iexact=to_currency)
        )
    rate_type = request.query_params.get('rate_type')
    if rate_type:
        qs = qs.filter(rate_type=rate_type)
    start = parse_date(request.query_params.get('start') or '')
    if start:
        qs = qs.filter(rate_date__gte=start)
    end = parse_date(request.query_params.get('end') or '')
    if end:
        qs = qs.filter(rate_date__lte=end)
    data = ConversionRateSerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['POST'])
@authentication_classes(AUTH)
@require_permission('settings:currency:create')
def conversion_rate_create(request):
    serializer = ConversionRateSerializer(data=request.data)
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    rate = serializer.save()
    return Response(ConversionRateSerializer(rate).data, status=status.HTTP_201_CREATED)


@api_view(['DELETE'])
@authentication_classes(AUTH)
@require_permission('settings:currency:delete')
def conversion_rate_delete(request, pk):
    rate = ConversionRate.objects.filter(pk=pk).first()
    if rate is None:
        return Response({'error': '汇率不存在'}, status=status.HTTP_404_NOT_FOUND)
    rate.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET'])
@authentication_classes(AUTH)
@require_permission('settings:currency:view')
def fx_convert(request):
    amount_raw = request.query_params.get('amount')
    from_code = request.query_params.get('from') or request.query_params.get('from_currency')
    to_code = request.query_params.get('to') or request.query_params.get('to_currency')
    if amount_raw in (None, '') or not from_code:
        return _bad_request({'error': '参数缺失: amount / from'})
    try:
        amount = Decimal(amount_raw)
    except (InvalidOperation, TypeError):
        return _bad_request({'error': f'金额非法: {amount_raw}'})
    as_of = None
    date_raw = request.query_params.get('date')
    if date_raw:
        as_of = parse_date(date_raw)
        if as_of is None:
            return _bad_request({'error': f'日期非法: {date_raw}'})
    rate_type = request.query_params.get('rate_type') or 'spot'
    try:
        src = fx.coerce_currency(from_code)
        dst = fx.coerce_currency(to_code) if to_code else fx.base_currency()
        if dst is None:
            return _bad_request({'error': '未配置本位币'})
        converted = fx.convert_amount(amount, src, dst, rate_date=as_of, rate_type=rate_type)
        rate = fx.get_rate(src, dst, rate_date=as_of, rate_type=rate_type)
    except (fx.FxError, UomError) as exc:
        return _bad_request({'error': str(exc)})
    return Response({
        'from': src.code,
        'to': dst.code,
        'amount': str(amount),
        'rate': str(rate),
        'converted': str(converted),
        'precision': dst.precision,
        'rate_date': str(as_of or ''),
        'rate_type': rate_type,
    })
