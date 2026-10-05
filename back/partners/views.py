from rest_framework import status
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.response import Response

from roles.permissions import require_permission

from .models import BusinessPartner
from .serializers import BusinessPartnerSerializer


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('partners:partner:view')
def partner_list(request):
    """往来单位列表：type / is_active / q（名称、编码、联系人模糊）筛选。"""
    qs = BusinessPartner.objects.all()
    partner_type = request.GET.get('type')
    if partner_type:
        qs = qs.filter(type=partner_type)
    is_active = request.GET.get('is_active')
    if is_active is not None:
        qs = qs.filter(is_active=is_active.lower() == 'true')
    q = request.GET.get('q', '').strip()
    if q:
        from django.db.models import Q
        qs = qs.filter(Q(name__icontains=q) | Q(code__icontains=q) | Q(contact_person__icontains=q))

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    serializer = BusinessPartnerSerializer(qs.order_by('-created_at')[start:start + page_size], many=True)
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('partners:partner:create')
def partner_create(request):
    """新建往来单位（编码缺省自动取号 D20）。"""
    serializer = BusinessPartnerSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('partners:partner:view')
def partner_detail(request, pk):
    partner = BusinessPartner.objects.filter(pk=pk).first()
    if partner is None:
        return Response({'error': '往来单位不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(BusinessPartnerSerializer(partner).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('partners:partner:update')
def partner_update(request, pk):
    partner = BusinessPartner.objects.filter(pk=pk).first()
    if partner is None:
        return Response({'error': '往来单位不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = BusinessPartnerSerializer(partner, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('partners:partner:delete')
def partner_delete(request, pk):
    """删除往来单位（被期初/采购/应付引用时禁删，返回 400 引导停用）。"""
    from django.db.models.deletion import ProtectedError

    partner = BusinessPartner.objects.filter(pk=pk).first()
    if partner is None:
        return Response({'error': '往来单位不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        partner.delete()
    except ProtectedError:
        return Response(
            {'error': '该往来单位已被期初余额或业务单据引用，不能删除；如需停用请将状态改为「停用」'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return Response(status=status.HTTP_204_NO_CONTENT)
