from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from django.db.models import Q
from django.utils import timezone
from datetime import datetime
import json

from .models import OperationLog
from .serializers import OperationLogSerializer

class StandardResultsSetPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100

class OperationLogListView(APIView):
    """操作日志列表API"""
    pagination_class = StandardResultsSetPagination
    
    def get(self, request):
        queryset = OperationLog.objects.all().select_related('user', 'content_type')
        
        # 时间范围筛选
        date_from = request.GET.get('date_from')
        date_to = request.GET.get('date_to')
        if date_from:
            try:
                date_from = datetime.strptime(date_from, '%Y-%m-%d')
                queryset = queryset.filter(timestamp__gte=date_from)
            except ValueError:
                pass
        if date_to:
            try:
                date_to = datetime.strptime(date_to, '%Y-%m-%d')
                # 包含整天
                date_to = date_to.replace(hour=23, minute=59, second=59)
                queryset = queryset.filter(timestamp__lte=date_to)
            except ValueError:
                pass
        
        # 用户筛选
        user_id = request.GET.get('user_id')
        if user_id and user_id.isdigit():
            queryset = queryset.filter(user_id=user_id)
        
        # 操作类型筛选
        action = request.GET.get('action')
        if action:
            queryset = queryset.filter(action=action)
        
        # 日志分类筛选
        category = request.GET.get('category')
        if category:
            queryset = queryset.filter(category=category)
        
        # 关键词搜索
        search = request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(description__icontains=search) |
                Q(user__username__icontains=search) |
                Q(ip_address__icontains=search)
            )
        
        # 排序
        queryset = queryset.order_by('-timestamp')
        
        # 分页
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        if page is not None:
            serializer = OperationLogSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)
        
        serializer = OperationLogSerializer(queryset, many=True)
        return Response(serializer.data)

class OperationLogDetailView(APIView):
    """操作日志详情API"""
    
    def get(self, request, pk):
        try:
            log = OperationLog.objects.select_related('user', 'content_type').get(pk=pk)
            serializer = OperationLogSerializer(log)
            return Response(serializer.data)
        except OperationLog.DoesNotExist:
            return Response({'error': '日志不存在'}, status=404)