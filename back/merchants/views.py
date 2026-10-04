from django.utils import timezone
from django.core.cache import cache
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Q
import hashlib

from .models import Merchant, MerchantApplication, MerchantCategory, MerchantStaff
from .serializers import (
    MerchantListSerializer, MerchantDetailSerializer, MerchantCreateSerializer,
    MerchantStaffSerializer,
    MerchantApplicationListSerializer, MerchantApplicationDetailSerializer,
    MerchantCategorySerializer,
)

CACHE_TIMEOUT = 300


# ========== 商户管理（平台端） ==========

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def merchant_list(request):
    """商户列表，支持筛选"""
    key_params = f"status={request.GET.get('status','')}&category={request.GET.get('category','')}&city={request.GET.get('city','')}&page={request.GET.get('page','1')}&search={request.GET.get('search','')}"
    cache_key = f'merchant_list:{hashlib.md5(key_params.encode()).hexdigest()[:12]}'
    cached = cache.get(cache_key)
    if cached:
        return Response(cached)

    qs = Merchant.objects.select_related('category', 'logo').all()

    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)
    category_id = request.GET.get('category')
    if category_id:
        qs = qs.filter(category_id=category_id)
    city = request.GET.get('city')
    if city:
        qs = qs.filter(city=city)
    search = request.GET.get('search')
    if search:
        qs = qs.filter(Q(name__icontains=search) | Q(phone__icontains=search))

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    merchants = qs[start:end]
    result = {
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': MerchantListSerializer(merchants, many=True).data,
    }
    cache.set(cache_key, result, CACHE_TIMEOUT)
    return Response(result)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def merchant_detail(request, pk):
    """商户详情"""
    try:
        merchant = Merchant.objects.select_related('category', 'logo', 'banner').get(pk=pk)
    except Merchant.DoesNotExist:
        return Response({'error': 'Merchant not found'}, status=404)
    return Response(MerchantDetailSerializer(merchant).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def merchant_create(request):
    """平台管理员创建商户"""
    serializer = MerchantCreateSerializer(data=request.data, context={'request': request})
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['PUT', 'PATCH'])
@permission_classes([IsAuthenticated])
def merchant_update(request, pk):
    """更新商户信息"""
    try:
        merchant = Merchant.objects.get(pk=pk)
    except Merchant.DoesNotExist:
        return Response({'error': 'Merchant not found'}, status=404)

    serializer = MerchantDetailSerializer(merchant, data=request.data, partial=True, context={'request': request})
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def merchant_suspend(request, pk):
    """暂停商户"""
    try:
        merchant = Merchant.objects.get(pk=pk)
    except Merchant.DoesNotExist:
        return Response({'error': 'Merchant not found'}, status=404)
    merchant.status = 'suspended'
    merchant.save()
    return Response({'status': 'suspended', 'message': '商户已暂停'})


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def merchant_resume(request, pk):
    """恢复商户"""
    try:
        merchant = Merchant.objects.get(pk=pk)
    except Merchant.DoesNotExist:
        return Response({'error': 'Merchant not found'}, status=404)
    merchant.status = 'approved'
    merchant.save()
    return Response({'status': 'approved', 'message': '商户已恢复'})


# ========== 入驻申请 ==========

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def application_list(request):
    """入驻申请列表（平台审核用）"""
    qs = MerchantApplication.objects.select_related('applicant', 'category').all()

    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    applications = qs[start:end]
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': MerchantApplicationListSerializer(applications, many=True).data,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def application_detail(request, pk):
    """申请详情"""
    try:
        application = MerchantApplication.objects.select_related(
            'applicant', 'category', 'business_license',
            'id_card_front', 'id_card_back', 'created_merchant'
        ).get(pk=pk)
    except MerchantApplication.DoesNotExist:
        return Response({'error': 'Application not found'}, status=404)
    return Response(MerchantApplicationDetailSerializer(application).data)


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def application_approve(request, pk):
    """审核通过入驻申请"""
    try:
        application = MerchantApplication.objects.get(pk=pk)
    except MerchantApplication.DoesNotExist:
        return Response({'error': 'Application not found'}, status=404)

    if application.status != 'pending':
        return Response({'error': 'Application already reviewed'}, status=400)

    merchant = Merchant.objects.create(
        name=application.merchant_name,
        slug=application.merchant_name.lower().replace(' ', '-'),
        description=application.description,
        phone=application.phone,
        address=application.address,
        city=application.city,
        district=application.district,
        category=application.category,
        owner=application.applicant,
        status='approved',
        business_license=application.business_license,
        license_number=application.license_number,
        approved_at=timezone.now(),
        approved_by=request.user,
    )

    application.status = 'approved'
    application.reviewed_at = timezone.now()
    application.reviewed_by = request.user
    application.review_comment = request.data.get('comment', '')
    application.created_merchant = merchant
    application.save()

    return Response({
        'message': '申请已通过，商户已创建',
        'merchant_id': merchant.id,
    })


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def application_reject(request, pk):
    """审核拒绝入驻申请"""
    try:
        application = MerchantApplication.objects.get(pk=pk)
    except MerchantApplication.DoesNotExist:
        return Response({'error': 'Application not found'}, status=404)

    if application.status != 'pending':
        return Response({'error': 'Application already reviewed'}, status=400)

    application.status = 'rejected'
    application.reviewed_at = timezone.now()
    application.reviewed_by = request.user
    application.review_comment = request.data.get('comment', '')
    application.save()

    return Response({'message': '申请已拒绝'})


# ========== 入驻申请（商户端） ==========

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def submit_application(request):
    """提交入驻申请"""
    serializer = MerchantApplicationDetailSerializer(data=request.data, context={'request': request})
    if serializer.is_valid():
        existing = MerchantApplication.objects.filter(
            applicant=request.user, status='pending'
        ).exists()
        if existing:
            return Response({'error': '您已有待审核的申请'}, status=400)
        serializer.save()
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


# ========== 商户员工 ==========

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def merchant_staff_list(request, merchant_id):
    """商户员工列表 / 添加员工"""
    if request.method == 'GET':
        staff = MerchantStaff.objects.filter(merchant_id=merchant_id).select_related('user')
        return Response(MerchantStaffSerializer(staff, many=True).data)
    elif request.method == 'POST':
        data = request.data.copy()
        data['merchant'] = merchant_id
        serializer = MerchantStaffSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def merchant_staff_delete(request, staff_id):
    """删除商户员工"""
    try:
        staff = MerchantStaff.objects.get(pk=staff_id)
        staff.delete()
        return Response({'message': '员工已移除'})
    except MerchantStaff.DoesNotExist:
        return Response({'error': 'Staff not found'}, status=404)


# ========== 商户类目 ==========

@api_view(['GET'])
def merchant_category_list(request):
    """商户类目列表（公开）"""
    qs = MerchantCategory.objects.filter(parent__isnull=True)
    return Response(MerchantCategorySerializer(qs, many=True).data)


@api_view(['GET', 'POST', 'PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
def merchant_category_manage(request, pk=None):
    """商户类目管理（平台端）"""
    if request.method == 'GET':
        if pk:
            try:
                cat = MerchantCategory.objects.get(pk=pk)
            except MerchantCategory.DoesNotExist:
                return Response({'error': 'Category not found'}, status=404)
            return Response(MerchantCategorySerializer(cat).data)
        qs = MerchantCategory.objects.all()
        return Response(MerchantCategorySerializer(qs, many=True).data)
    elif request.method == 'POST':
        serializer = MerchantCategorySerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)
    elif request.method == 'PUT':
        try:
            cat = MerchantCategory.objects.get(pk=pk)
        except MerchantCategory.DoesNotExist:
            return Response({'error': 'Category not found'}, status=404)
        serializer = MerchantCategorySerializer(cat, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=400)
    elif request.method == 'DELETE':
        try:
            cat = MerchantCategory.objects.get(pk=pk)
            cat.delete()
            return Response({'message': 'Category deleted'})
        except MerchantCategory.DoesNotExist:
            return Response({'error': 'Category not found'}, status=404)
