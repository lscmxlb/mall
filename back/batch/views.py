from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone
from django.contrib.auth import get_user_model
from .models import BatchOperation, BatchOperationItem, SystemConfig, CacheEntry, Config
from .serializers import BatchOperationSerializer, BatchOperationItemSerializer, SystemConfigSerializer, CacheEntrySerializer, ConfigSerializer

User = get_user_model()


# ========== BatchOperation ==========

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def batch_operation_list(request):
    operations = BatchOperation.objects.select_related('user').all().order_by('-created_at')

    status_filter = request.GET.get('status')
    if status_filter:
        operations = operations.filter(status=status_filter)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = operations.count()
    serializer = BatchOperationSerializer(operations[start:end], many=True)
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': serializer.data,
    })


@api_view(['POST'])
@permission_classes([IsAdminUser])
def batch_operation_create(request):
    serializer = BatchOperationSerializer(data=request.data)
    if serializer.is_valid():
        operation = serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def batch_operation_detail(request, pk):
    try:
        operation = BatchOperation.objects.select_related('user').prefetch_related(
            'batchoperationitem_set__content_type'
        ).get(pk=pk)
    except BatchOperation.DoesNotExist:
        return Response({'error': '批量操作不存在'}, status=status.HTTP_404_NOT_FOUND)

    serializer = BatchOperationSerializer(operation)
    return Response(serializer.data)


@api_view(['PUT', 'PATCH'])
@permission_classes([IsAdminUser])
def batch_operation_update(request, pk):
    try:
        operation = BatchOperation.objects.get(pk=pk)
    except BatchOperation.DoesNotExist:
        return Response({'error': '批量操作不存在'}, status=status.HTTP_404_NOT_FOUND)

    serializer = BatchOperationSerializer(operation, data=request.data, partial=True)
    if serializer.is_valid():
        operation = serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def batch_operation_delete(request, pk):
    try:
        operation = BatchOperation.objects.get(pk=pk)
    except BatchOperation.DoesNotExist:
        return Response({'error': '批量操作不存在'}, status=status.HTTP_404_NOT_FOUND)

    operation.delete()
    return Response({'message': '批量操作已删除'}, status=status.HTTP_204_NO_CONTENT)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def batch_execute(request):
    """执行批量操作：对选中的商品执行删除/启用/禁用"""
    operation_type = request.data.get('operation_type')  # delete / enable / disable
    model_name = request.data.get('model_name')  # 'products' / 'articles' / etc.
    object_ids = request.data.get('object_ids', [])  # list of IDs to operate on
    description = request.data.get('description', '')

    if not operation_type or operation_type not in ['delete', 'enable', 'disable']:
        return Response({'error': '无效的操作类型'}, status=400)
    if not model_name:
        return Response({'error': '请指定模型名称'}, status=400)
    if not object_ids or not isinstance(object_ids, list):
        return Response({'error': '请指定要操作的对象ID列表'}, status=400)

    # Map model_name to Django model
    model_map = {
        'products': ('products', 'Product'),
        'articles': ('articles', 'Article'),
        'orders': ('orders', 'Order'),
        'users': ('users', 'User'),
    }
    if model_name not in model_map:
        return Response({'error': '不支持的模型类型'}, status=400)

    app_label, model_cls_name = model_map[model_name]

    # Get ContentType for the model
    try:
        ct = ContentType.objects.get(app_label=app_label, model=model_cls_name.lower())
    except ContentType.DoesNotExist:
        return Response({'error': '模型不存在'}, status=400)

    model_cls = ct.model_class()

    # Create BatchOperation record
    operation = BatchOperation.objects.create(
        user=request.user,
        operation_type=operation_type,
        status='pending',
        total_items=len(object_ids),
        description=description or f'批量{dict(BatchOperation.OPERATION_TYPES).get(operation_type, operation_type)} {len(object_ids)} 个{model_cls._meta.verbose_name}',
    )

    # Execute batch operation
    success_count = 0
    fail_count = 0

    for obj_id in object_ids:
        try:
            obj = model_cls.objects.get(pk=obj_id)
            item = BatchOperationItem.objects.create(
                batch_operation=operation,
                content_type=ct,
                object_id=obj_id,
                status='pending',
            )

            # Perform the operation
            if operation_type == 'delete':
                obj.delete()
            elif operation_type == 'enable':
                if hasattr(obj, 'is_active'):
                    obj.is_active = True
                    obj.save(update_fields=['is_active'])
                elif hasattr(obj, 'status'):
                    # Map to model-specific status values
                    status_field = obj._meta.get_field('status')
                    choices = [c[0] for c in status_field.choices]
                    if 'published' in choices:
                        obj.status = 'published'
                    elif 'active' in choices:
                        obj.status = 'active'
                    else:
                        obj.status = choices[0] if choices else 'active'
                    obj.save(update_fields=['status'])
                elif hasattr(obj, 'is_deleted'):
                    obj.is_deleted = False
                    obj.save(update_fields=['is_deleted'])
            elif operation_type == 'disable':
                if hasattr(obj, 'is_active'):
                    obj.is_active = False
                    obj.save(update_fields=['is_active'])
                elif hasattr(obj, 'status'):
                    status_field = obj._meta.get_field('status')
                    choices = [c[0] for c in status_field.choices]
                    if 'archived' in choices:
                        obj.status = 'archived'
                    elif 'inactive' in choices:
                        obj.status = 'inactive'
                    else:
                        obj.status = 'draft'
                    obj.save(update_fields=['status'])
                elif hasattr(obj, 'is_deleted'):
                    obj.is_deleted = True
                    obj.save(update_fields=['is_deleted'])

            item.status = 'success'
            item.processed_at = timezone.now()
            item.save()
            success_count += 1
        except model_cls.DoesNotExist:
            BatchOperationItem.objects.create(
                batch_operation=operation,
                content_type=ct,
                object_id=obj_id,
                status='failed',
                error_message='对象不存在',
                processed_at=timezone.now(),
            )
            fail_count += 1
        except Exception as e:
            BatchOperationItem.objects.create(
                batch_operation=operation,
                content_type=ct,
                object_id=obj_id,
                status='failed',
                error_message=str(e),
                processed_at=timezone.now(),
            )
            fail_count += 1

    # Update operation status
    operation.status = 'failed' if fail_count > 0 and success_count == 0 else 'completed'
    operation.processed_items = success_count + fail_count
    operation.failed_items = fail_count
    operation.completed_at = timezone.now()
    operation.save(update_fields=['status', 'processed_items', 'failed_items', 'completed_at'])

    return Response({
        'operation_id': str(operation.id),
        'total': len(object_ids),
        'success': success_count,
        'failed': fail_count,
        'status': operation.status,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def batch_operation_items(request, operation_id):
    try:
        operation = BatchOperation.objects.get(id=operation_id)
    except BatchOperation.DoesNotExist:
        return Response({'error': '批量操作不存在'}, status=status.HTTP_404_NOT_FOUND)

    items = operation.batchoperationitem_set.select_related('content_type').all().order_by('-processed_at')

    status_filter = request.GET.get('status')
    if status_filter:
        items = items.filter(status=status_filter)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 50))
    start = (page - 1) * page_size
    end = start + page_size

    total = items.count()
    serializer = BatchOperationItemSerializer(items[start:end], many=True)
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': serializer.data,
    })


# ========== SystemConfig ==========

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def system_config_list(request):
    configs = SystemConfig.objects.all()
    serializer = SystemConfigSerializer(configs, many=True)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def system_config_detail(request, key):
    try:
        config = SystemConfig.objects.get(key=key)
    except SystemConfig.DoesNotExist:
        return Response({'error': '系统配置不存在'}, status=status.HTTP_404_NOT_FOUND)

    serializer = SystemConfigSerializer(config)
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def system_config_create(request):
    serializer = SystemConfigSerializer(data=request.data)
    if serializer.is_valid():
        config = serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['PUT', 'PATCH'])
@permission_classes([IsAdminUser])
def system_config_update(request, key):
    try:
        config = SystemConfig.objects.get(key=key)
    except SystemConfig.DoesNotExist:
        return Response({'error': '系统配置不存在'}, status=status.HTTP_404_NOT_FOUND)

    serializer = SystemConfigSerializer(config, data=request.data, partial=True)
    if serializer.is_valid():
        config = serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def system_config_delete(request, key):
    try:
        config = SystemConfig.objects.get(key=key)
    except SystemConfig.DoesNotExist:
        return Response({'error': '系统配置不存在'}, status=status.HTTP_404_NOT_FOUND)

    config.delete()
    return Response({'message': '系统配置已删除'}, status=status.HTTP_204_NO_CONTENT)


# ========== CacheEntry ==========

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def cache_entries(request):
    entries = CacheEntry.objects.all()
    serializer = CacheEntrySerializer(entries, many=True)
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def cache_entry_create(request):
    serializer = CacheEntrySerializer(data=request.data)
    if serializer.is_valid():
        entry = serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def cache_entry_detail(request, key):
    try:
        entry = CacheEntry.objects.get(key=key)
    except CacheEntry.DoesNotExist:
        return Response({'error': '缓存条目不存在'}, status=status.HTTP_404_NOT_FOUND)

    serializer = CacheEntrySerializer(entry)
    return Response(serializer.data)


@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def cache_entry_delete(request, key):
    try:
        entry = CacheEntry.objects.get(key=key)
    except CacheEntry.DoesNotExist:
        return Response({'error': '缓存条目不存在'}, status=status.HTTP_404_NOT_FOUND)

    entry.delete()
    return Response({'message': '缓存条目已删除'}, status=status.HTTP_204_NO_CONTENT)


# ========== Config (全局配置) ==========

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def config_list(request):
    """配置列表（可按分组筛选）"""
    qs = Config.objects.all()
    group = request.GET.get('group')
    if group:
        qs = qs.filter(group=group)
    serializer = ConfigSerializer(qs, many=True)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def config_detail(request, pk):
    try:
        config = Config.objects.get(pk=pk)
    except Config.DoesNotExist:
        return Response({'error': '配置不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = ConfigSerializer(config)
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def config_create(request):
    serializer = ConfigSerializer(data=request.data)
    if serializer.is_valid():
        config = serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['PUT', 'PATCH'])
@permission_classes([IsAdminUser])
def config_update(request, pk):
    try:
        config = Config.objects.get(pk=pk)
    except Config.DoesNotExist:
        return Response({'error': '配置不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = ConfigSerializer(config, data=request.data, partial=True)
    if serializer.is_valid():
        config = serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def config_delete(request, pk):
    try:
        config = Config.objects.get(pk=pk)
    except Config.DoesNotExist:
        return Response({'error': '配置不存在'}, status=status.HTTP_404_NOT_FOUND)
    config.delete()
    return Response({'message': '配置已删除'}, status=status.HTTP_204_NO_CONTENT)
