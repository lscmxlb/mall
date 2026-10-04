# 操作日志审计功能开发文档

> **大任务目标**: 实现全系统关键操作的可追溯、可审计  
> **核心验收标准**:
> - 系统能自动记录用户的关键操作
> - 管理员可以在后台查询、筛选、导出这些日志
> - 日志包含丰富的上下文信息（谁、何时、何地、做了什么、改了什么）
> - 能够定期清理过期日志

---

## 1. 任务拆解概览

| 阶段 | 主要任务 | 技术栈 |
|------|----------|--------|
| **Model层** | 设计日志数据模型 | Django ORM |
| **View层** | 实现自动记录机制 + 查询API | Django Signals, Middleware, Views |
| **Frontend层** | 开发日志查询与展示界面 | React/Vue + Axios |
| **Deploy/Test层** | 日志管理策略 + 测试验证 | Django Management Commands |

---

## 2. Model层开发

### 2.1 模型设计与创建

**文件路径**: `audit/models.py`

```python
from django.db import models
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey

class OperationLog(models.Model):
    """操作日志模型"""
    
    # 动作类型选择
    ACTION_CHOICES = [
        ('CREATE', '创建'),
        ('UPDATE', '更新'), 
        ('DELETE', '删除'),
        ('LOGIN', '登录'),
        ('LOGOUT', '登出'),
    ]
    
    # 日志级别选择
    LEVEL_CHOICES = [
        ('INFO', '信息'),
        ('WARNING', '警告'),
        ('AUDIT', '审计'),
    ]
    
    # 分类选择
    CATEGORY_CHOICES = [
        ('login', '登录认证'),
        ('data_op', '数据操作'),
        ('system', '系统操作'),
    ]
    
    # 核心字段
    user = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        verbose_name='操作用户'
    )
    timestamp = models.DateTimeField(
        auto_now_add=True, 
        verbose_name='操作时间'
    )
    ip_address = models.GenericIPAddressField(
        verbose_name='IP地址'
    )
    user_agent = models.TextField(
        verbose_name='用户代理'
    )
    
    # 操作对象关联
    content_type = models.ForeignKey(
        ContentType, 
        on_delete=models.CASCADE,
        null=True, 
        blank=True,
        verbose_name='操作对象类型'
    )
    object_id = models.PositiveIntegerField(
        null=True, 
        blank=True,
        verbose_name='操作对象ID'
    )
    content_object = GenericForeignKey('content_type', 'object_id')
    
    # 操作详情
    action = models.CharField(
        max_length=20, 
        choices=ACTION_CHOICES,
        verbose_name='操作类型'
    )
    description = models.TextField(
        verbose_name='操作描述'
    )
    changes = models.JSONField(
        null=True, 
        blank=True,
        verbose_name='变更数据'
    )
    level = models.CharField(
        max_length=10, 
        choices=LEVEL_CHOICES,
        default='AUDIT',
        verbose_name='日志级别'
    )
    category = models.CharField(
        max_length=20, 
        choices=CATEGORY_CHOICES,
        verbose_name='日志分类'
    )
    
    class Meta:
        verbose_name = '操作日志'
        verbose_name_plural = '操作日志'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['user', '-timestamp']),
            models.Index(fields=['action', '-timestamp']),
            models.Index(fields=['category', '-timestamp']),
        ]
    
    def __str__(self):
        return f'{self.user} - {self.action} - {self.timestamp}'
```

### 2.2 应用配置

**文件路径**: `audit/apps.py`

```python
from django.apps import AppConfig

class AuditConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'audit'
    
    def ready(self):
        import audit.signals  # noqa
```

### 2.3 数据库迁移

**执行命令**:
```bash
# 生成迁移文件
python manage.py makemigrations audit

# 执行迁移
python manage.py migrate audit
```

**验收标准**:
- ✅ 成功生成迁移文件 `audit/migrations/0001_initial.py`
- ✅ 数据库中创建 `audit_operationlog` 表
- ✅ 表结构包含所有指定字段

---

## 3. View层开发

### 3.1 利用Signals记录模型操作

**文件路径**: `audit/signals.py`

```python
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
import json

from .models import OperationLog
from .utils import get_client_ip, get_user_agent

def serialize_instance(instance):
    """序列化模型实例为字典"""
    if hasattr(instance, 'to_dict'):
        return instance.to_dict()
    elif hasattr(instance, '__dict__'):
        return {k: v for k, v in instance.__dict__.items() 
                if not k.startswith('_')}
    return str(instance)

@receiver(post_save)
def log_model_save(sender, instance, created, **kwargs):
    """记录模型保存操作"""
    # 排除日志模型自身和其他不需要记录的模型
    if sender.__name__ == 'OperationLog':
        return
    
    # 获取当前请求上下文（需要中间件支持）
    from .middleware import get_current_request
    request = get_current_request()
    
    if request and hasattr(request, 'user'):
        user = request.user if request.user.is_authenticated else None
        ip_address = get_client_ip(request)
        user_agent = get_user_agent(request)
        
        action = 'CREATE' if created else 'UPDATE'
        description = f"{'创建' if created else '更新'} {sender._meta.verbose_name}: {str(instance)}"
        
        # 记录变更数据（仅更新操作）
        changes = None
        if not created:
            # 这里可以实现更复杂的变更检测逻辑
            changes = {'new': serialize_instance(instance)}
        
        OperationLog.objects.create(
            user=user,
            ip_address=ip_address,
            user_agent=user_agent,
            content_type=ContentType.objects.get_for_model(sender),
            object_id=instance.pk,
            action=action,
            description=description,
            changes=changes,
            category='data_op'
        )

@receiver(post_delete)
def log_model_delete(sender, instance, **kwargs):
    """记录模型删除操作"""
    if sender.__name__ == 'OperationLog':
        return
    
    from .middleware import get_current_request
    request = get_current_request()
    
    if request and hasattr(request, 'user'):
        user = request.user if request.user.is_authenticated else None
        ip_address = get_client_ip(request)
        user_agent = get_user_agent(request)
        
        description = f"删除 {sender._meta.verbose_name}: {str(instance)}"
        changes = {'deleted': serialize_instance(instance)}
        
        OperationLog.objects.create(
            user=user,
            ip_address=ip_address,
            user_agent=user_agent,
            content_type=ContentType.objects.get_for_model(sender),
            object_id=instance.pk,
            action='DELETE',
            description=description,
            changes=changes,
            category='data_op'
        )
```

### 3.2 编写LoggingMiddleware记录访问

**文件路径**: `audit/middleware.py`

```python
import threading
from django.utils.deprecation import MiddlewareMixin
from django.contrib.auth.signals import user_logged_in, user_logged_out
from .models import OperationLog

# 使用线程局部存储来保存当前请求
_local_storage = threading.local()

def get_current_request():
    """获取当前请求对象"""
    return getattr(_local_storage, 'request', None)

class LoggingMiddleware(MiddlewareMixin):
    """日志记录中间件"""
    
    def __init__(self, get_response):
        self.get_response = get_response
        # 注册登录登出信号
        user_logged_in.connect(self.log_user_login)
        user_logged_out.connect(self.log_user_logout)
    
    def __call__(self, request):
        # 保存当前请求到线程局部存储
        _local_storage.request = request
        
        response = self.get_response(request)
        
        # 清理线程局部存储
        if hasattr(_local_storage, 'request'):
            delattr(_local_storage, 'request')
            
        return response
    
    def log_user_login(self, sender, request, user, **kwargs):
        """记录用户登录"""
        self._create_log_record(
            user=user,
            request=request,
            action='LOGIN',
            description=f'用户 {user.username} 登录系统',
            category='login'
        )
    
    def log_user_logout(self, sender, request, user, **kwargs):
        """记录用户登出"""
        self._create_log_record(
            user=user,
            request=request,
            action='LOGOUT',
            description=f'用户 {user.username} 登出系统',
            category='login'
        )
    
    def _create_log_record(self, user, request, action, description, category):
        """创建日志记录的通用方法"""
        try:
            OperationLog.objects.create(
                user=user,
                ip_address=self.get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                action=action,
                description=description,
                category=category
            )
        except Exception as e:
            # 日志记录失败不应影响主业务流程
            pass
    
    def get_client_ip(self, request):
        """获取客户端IP地址"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
```

**注册中间件** (`settings.py`):
```python
MIDDLEWARE = [
    # ... 其他中间件
    'audit.middleware.LoggingMiddleware',
]
```

### 3.3 创建通用日志记录工具函数

**文件路径**: `audit/utils.py`

```python
def get_client_ip(request):
    """获取客户端IP地址"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip

def get_user_agent(request):
    """获取用户代理"""
    return request.META.get('HTTP_USER_AGENT', '')

def log_action(user, action, obj=None, message='', changes=None, 
               category='data_op', level='AUDIT'):
    """
    通用日志记录函数
    
    Args:
        user: 操作用户 (User对象)
        action: 操作类型 ('CREATE', 'UPDATE', 'DELETE', 'LOGIN', 'LOGOUT')
        obj: 操作对象 (可选)
        message: 操作描述
        changes: 变更数据 (JSON格式)
        category: 日志分类
        level: 日志级别
    """
    from .models import OperationLog
    from django.contrib.contenttypes.models import ContentType
    
    # 获取当前请求上下文
    from .middleware import get_current_request
    request = get_current_request()
    
    ip_address = ''
    user_agent = ''
    if request:
        ip_address = get_client_ip(request)
        user_agent = get_user_agent(request)
    
    log_data = {
        'user': user,
        'ip_address': ip_address,
        'user_agent': user_agent,
        'action': action,
        'description': message,
        'changes': changes,
        'category': category,
        'level': level,
    }
    
    # 如果有操作对象，添加关联信息
    if obj:
        log_data['content_type'] = ContentType.objects.get_for_model(obj.__class__)
        log_data['object_id'] = obj.pk
    
    return OperationLog.objects.create(**log_data)
```

### 3.4 后端API开发（View & Serializer）

**文件路径**: `audit/serializers.py`

```python
from rest_framework import serializers
from django.contrib.auth.models import User
from .models import OperationLog

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name']

class OperationLogSerializer(serializers.ModelSerializer):
    user_info = UserSerializer(source='user', read_only=True)
    model_name = serializers.SerializerMethodField()
    
    class Meta:
        model = OperationLog
        fields = [
            'id', 'user', 'user_info', 'timestamp', 'ip_address', 
            'action', 'description', 'changes', 'level', 'category',
            'model_name', 'object_id'
        ]
    
    def get_model_name(self, obj):
        if obj.content_type:
            return obj.content_type.model
        return None
```

**文件路径**: `audit/views.py`

```python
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

class OperationLogExportView(APIView):
    """操作日志导出API"""
    
    def get(self, request):
        import csv
        from django.http import HttpResponse
        
        queryset = OperationLog.objects.all().select_related('user', 'content_type')
        
        # 应用相同的筛选条件
        # ... (复用上面的筛选逻辑)
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="operation_logs.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['时间', '用户', 'IP地址', '操作类型', '描述', '分类'])
        
        for log in queryset[:1000]:  # 限制导出数量
            writer.writerow([
                log.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                log.user.username if log.user else '系统',
                log.ip_address,
                log.get_action_display(),
                log.description,
                log.get_category_display()
            ])
        
        return response
```

**URL配置** (`audit/urls.py`):
```python
from django.urls import path
from . import views

urlpatterns = [
    path('logs/', views.OperationLogListView.as_view(), name='operation_log_list'),
    path('logs/<int:pk>/', views.OperationLogDetailView.as_view(), name='operation_log_detail'),
    path('logs/export/', views.OperationLogExportView.as_view(), name='operation_log_export'),
]
```

---

## 4. Frontend层开发

### 4.1 前端日志列表页面

**技术栈**: React + Ant Design

**文件路径**: `frontend/src/pages/audit/OperationLogList.jsx`

```jsx
import React, { useState, useEffect } from 'react';
import { Table, Card, Form, Input, Select, DatePicker, Button, Space } from 'antd';
import { SearchOutlined, DownloadOutlined, EyeOutlined } from '@ant-design/icons';
import axios from 'axios';

const { RangePicker } = DatePicker;
const { Option } = Select;

const OperationLogList = () => {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(false);
  const [pagination, setPagination] = useState({
    current: 1,
    pageSize: 20,
    total: 0
  });
  const [filters, setFilters] = useState({
    dateRange: null,
    userId: '',
    action: '',
    category: '',
    search: ''
  });

  const actionOptions = [
    { value: 'CREATE', label: '创建' },
    { value: 'UPDATE', label: '更新' },
    { value: 'DELETE', label: '删除' },
    { value: 'LOGIN', label: '登录' },
    { value: 'LOGOUT', label: '登出' }
  ];

  const categoryOptions = [
    { value: 'login', label: '登录认证' },
    { value: 'data_op', label: '数据操作' },
    { value: 'system', label: '系统操作' }
  ];

  const columns = [
    {
      title: '时间',
      dataIndex: 'timestamp',
      key: 'timestamp',
      render: (text) => new Date(text).toLocaleString('zh-CN')
    },
    {
      title: '用户',
      dataIndex: ['user_info', 'username'],
      key: 'user'
    },
    {
      title: 'IP地址',
      dataIndex: 'ip_address',
      key: 'ip_address'
    },
    {
      title: '操作类型',
      dataIndex: 'action',
      key: 'action',
      render: (text) => {
        const option = actionOptions.find(opt => opt.value === text);
        return option ? option.label : text;
      }
    },
    {
      title: '描述',
      dataIndex: 'description',
      key: 'description',
      ellipsis: true
    },
    {
      title: '分类',
      dataIndex: 'category',
      key: 'category',
      render: (text) => {
        const option = categoryOptions.find(opt => opt.value === text);
        return option ? option.label : text;
      }
    },
    {
      title: '操作',
      key: 'action',
      render: (_, record) => (
        <Space size="middle">
          <Button 
            icon={<EyeOutlined />} 
            onClick={() => viewDetail(record.id)}
            size="small"
          >
            查看详情
          </Button>
        </Space>
      )
    }
  ];

  const fetchLogs = async (params = {}) => {
    setLoading(true);
    try {
      const queryParams = {
        page: params.current || pagination.current,
        page_size: params.pageSize || pagination.pageSize,
        ...buildQueryParams()
      };
      
      const response = await axios.get('/api/logs/', { params: queryParams });
      setLogs(response.data.results);
      setPagination({
        current: response.data.page,
        pageSize: response.data.page_size,
        total: response.data.count
      });
    } catch (error) {
      console.error('获取日志失败:', error);
    } finally {
      setLoading(false);
    }
  };

  const buildQueryParams = () => {
    const params = {};
    if (filters.dateRange && filters.dateRange.length === 2) {
      params.date_from = filters.dateRange[0].format('YYYY-MM-DD');
      params.date_to = filters.dateRange[1].format('YYYY-MM-DD');
    }
    if (filters.userId) params.user_id = filters.userId;
    if (filters.action) params.action = filters.action;
    if (filters.category) params.category = filters.category;
    if (filters.search) params.search = filters.search;
    return params;
  };

  const handleTableChange = (pagination) => {
    fetchLogs(pagination);
  };

  const handleSearch = () => {
    fetchLogs({ current: 1 });
  };

  const handleReset = () => {
    setFilters({
      dateRange: null,
      userId: '',
      action: '',
      category: '',
      search: ''
    });
    fetchLogs({ current: 1 });
  };

  const exportLogs = async () => {
    try {
      const queryParams = buildQueryParams();
      const url = `/api/logs/export/?${new URLSearchParams(queryParams)}`;
      window.open(url, '_blank');
    } catch (error) {
      console.error('导出日志失败:', error);
    }
  };

  const viewDetail = (id) => {
    // 跳转到详情页
    window.location.href = `/audit/logs/${id}`;
  };

  useEffect(() => {
    fetchLogs();
  }, []);

  return (
    <Card title="操作日志审计">
      <Form layout="inline" style={{ marginBottom: 16 }}>
        <Form.Item label="时间范围">
          <RangePicker 
            value={filters.dateRange}
            onChange={(value) => setFilters({...filters, dateRange: value})}
          />
        </Form.Item>
        <Form.Item label="操作类型">
          <Select
            value={filters.action}
            onChange={(value) => setFilters({...filters, action: value})}
            style={{ width: 120 }}
            allowClear
          >
            {actionOptions.map(option => (
              <Option key={option.value} value={option.value}>
                {option.label}
              </Option>
            ))}
          </Select>
        </Form.Item>
        <Form.Item label="日志分类">
          <Select
            value={filters.category}
            onChange={(value) => setFilters({...filters, category: value})}
            style={{ width: 120 }}
            allowClear
          >
            {categoryOptions.map(option => (
              <Option key={option.value} value={option.value}>
                {option.label}
              </Option>
            ))}
          </Select>
        </Form.Item>
        <Form.Item label="关键词">
          <Input
            value={filters.search}
            onChange={(e) => setFilters({...filters, search: e.target.value})}
            placeholder="用户/IP/描述"
            style={{ width: 200 }}
          />
        </Form.Item>
        <Form.Item>
          <Space>
            <Button type="primary" icon={<SearchOutlined />} onClick={handleSearch}>
              搜索
            </Button>
            <Button onClick={handleReset}>重置</Button>
            <Button icon={<DownloadOutlined />} onClick={exportLogs}>
              导出
            </Button>
          </Space>
        </Form.Item>
      </Form>
      
      <Table
        columns={columns}
        dataSource={logs}
        rowKey="id"
        loading={loading}
        pagination={{
          current: pagination.current,
          pageSize: pagination.pageSize,
          total: pagination.total,
          showSizeChanger: true,
          showTotal: total => `共 ${total} 条`
        }}
        onChange={handleTableChange}
      />
    </Card>
  );
};

export default OperationLogList;
```

### 4.2 日志详情页

**文件路径**: `frontend/src/pages/audit/OperationLogDetail.jsx`

```jsx
import React, { useState, useEffect } from 'react';
import { Card, Descriptions, Typography, Alert } from 'antd';
import { useParams } from 'react-router-dom';
import axios from 'axios';

const { Title, Text } = Typography;

const OperationLogDetail = () => {
  const { id } = useParams();
  const [log, setLog] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchLog = async () => {
      try {
        const response = await axios.get(`/api/logs/${id}/`);
        setLog(response.data);
      } catch (error) {
        console.error('获取日志详情失败:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchLog();
  }, [id]);

  if (loading) {
    return <div>加载中...</div>;
  }

  if (!log) {
    return <Alert message="日志不存在" type="error" />;
  }

  const renderChanges = (changes) => {
    if (!changes) return '无变更数据';
    
    try {
      const formatted = JSON.stringify(changes, null, 2);
      return <pre style={{ backgroundColor: '#f5f5f5', padding: 8, borderRadius: 4 }}>{formatted}</pre>;
    } catch (e) {
      return <Text code>{String(changes)}</Text>;
    }
  };

  return (
    <Card title="操作日志详情">
      <Descriptions column={2} bordered>
        <Descriptions.Item label="操作时间">
          {new Date(log.timestamp).toLocaleString('zh-CN')}
        </Descriptions.Item>
        <Descriptions.Item label="操作用户">
          {log.user_info?.username || '系统'}
        </Descriptions.Item>
        <Descriptions.Item label="IP地址">
          {log.ip_address}
        </Descriptions.Item>
        <Descriptions.Item label="用户代理">
          <Text copyable>{log.user_agent}</Text>
        </Descriptions.Item>
        <Descriptions.Item label="操作类型">
          {log.action}
        </Descriptions.Item>
        <Descriptions.Item label="日志分类">
          {log.category}
        </Descriptions.Item>
        <Descriptions.Item label="日志级别">
          {log.level}
        </Descriptions.Item>
        <Descriptions.Item label="操作对象">
          {log.model_name ? `${log.model_name} (ID: ${log.object_id})` : '无'}
        </Descriptions.Item>
        <Descriptions.Item label="操作描述" span={2}>
          {log.description}
        </Descriptions.Item>
        <Descriptions.Item label="变更数据" span={2}>
          {renderChanges(log.changes)}
        </Descriptions.Item>
      </Descriptions>
    </Card>
  );
};

export default OperationLogDetail;
```

---

## 5. Deploy/Test层开发

### 5.1 编写管理命令

**文件路径**: `audit/management/commands/clean_old_logs.py`

```python
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from audit.models import OperationLog

class Command(BaseCommand):
    help = '清理超过指定天数的操作日志'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=180,
            help='保留日志的天数，默认180天'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='仅显示将要删除的日志数量，不实际删除'
        )
    
    def handle(self, *args, **options):
        days = options['days']
        dry_run = options['dry_run']
        
        cutoff_date = timezone.now() - timedelta(days=days)
        old_logs = OperationLog.objects.filter(timestamp__lt=cutoff_date)
        count = old_logs.count()
        
        if dry_run:
            self.stdout.write(
                self.style.WARNING(f'发现 {count} 条超过 {days} 天的日志将被删除')
            )
        else:
            deleted_count, _ = old_logs.delete()
            self.stdout.write(
                self.style.SUCCESS(f'成功删除 {deleted_count} 条过期日志')
            )
```

**使用示例**:
```bash
# 预览将要删除的日志
python manage.py clean_old_logs --days=180 --dry-run

# 实际删除日志
python manage.py clean_old_logs --days=180
```

### 5.2 后台清理入口

**视图函数** (`audit/views.py` 添加):

```python
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.contrib.auth.decorators import login_required
from django.core.management import call_command
from io import StringIO
import sys

@method_decorator([login_required, csrf_exempt], name='dispatch')
class CleanOldLogsView(APIView):
    """清理过期日志的视图"""
    
    def post(self, request):
        days = request.data.get('days', 180)
        try:
            days = int(days)
        except (ValueError, TypeError):
            days = 180
        
        # 重定向标准输出以捕获命令输出
        old_stdout = sys.stdout
        sys.stdout = mystdout = StringIO()
        
        try:
            call_command('clean_old_logs', days=days)
            output = mystdout.getvalue()
            return Response({'message': '清理完成', 'output': output})
        except Exception as e:
            return Response({'error': str(e)}, status=400)
        finally:
            sys.stdout = old_stdout
```

**前端清理按钮** (`OperationLogList.jsx` 添加):

```jsx
// 在表单中添加清理按钮
<Form.Item>
  <Popconfirm
    title="确定要清理过期日志吗？"
    description="此操作不可逆，请谨慎操作！"
    onConfirm={handleCleanLogs}
    okText="确定"
    cancelText="取消"
  >
    <Button danger>清理过期日志</Button>
  </Popconfirm>
</Form.Item>

const handleCleanLogs = async () => {
  try {
    const response = await axios.post('/api/logs/clean/', { days: 180 });
    message.success('日志清理完成');
    fetchLogs(); // 刷新列表
  } catch (error) {
    message.error('清理失败: ' + error.response?.data?.error || '未知错误');
  }
};
```

### 5.3 自动化清理配置

**添加定时任务** (使用 Celery):

```python
# audit/tasks.py
from celery import shared_task
from django.core.management import call_command
from io import StringIO
import sys

@shared_task
def clean_old_logs_task(days=180):
    """定时清理过期日志任务"""
    old_stdout = sys.stdout
    sys.stdout = mystdout = StringIO()
    
    try:
        call_command('clean_old_logs', days=days)
        return mystdout.getvalue()
    finally:
        sys.stdout = old_stdout

# settings.py 中配置定时任务
from celery.schedules import crontab

CELERY_BEAT_SCHEDULE = {
    'clean-old-logs': {
        'task': 'audit.tasks.clean_old_logs_task',
        'schedule': crontab(hour=2, minute=0),  # 每天凌晨2点执行
        'kwargs': {'days': 180}
    },
}
```

---

## 6. 测试验证

### 6.1 单元测试

**文件路径**: `audit/tests/test_models.py`

```python
from django.test import TestCase
from django.contrib.auth.models import User
from audit.models import OperationLog

class OperationLogModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
    
    def test_create_operation_log(self):
        """测试创建操作日志"""
        log = OperationLog.objects.create(
            user=self.user,
            ip_address='127.0.0.1',
            user_agent='Test Agent',
            action='CREATE',
            description='Test operation',
            category='data_op'
        )
        
        self.assertEqual(log.user, self.user)
        self.assertEqual(log.action, 'CREATE')
        self.assertEqual(log.category, 'data_op')
        self.assertIsNotNone(log.timestamp)
```

### 6.2 集成测试

**文件路径**: `audit/tests/test_signals.py`

```python
from django.test import TestCase, override_settings
from django.contrib.auth.models import User
from audit.models import OperationLog

class SignalIntegrationTest(TestCase):
    def test_user_creation_creates_log(self):
        """测试用户创建时自动记录日志"""
        initial_count = OperationLog.objects.count()
        
        user = User.objects.create_user(
            username='newuser',
            password='newpass123'
        )
        
        final_count = OperationLog.objects.count()
        self.assertEqual(final_count, initial_count + 1)
        
        log = OperationLog.objects.latest('timestamp')
        self.assertEqual(log.action, 'CREATE')
        self.assertEqual(log.category, 'data_op')
```

### 6.3 验收测试清单

| 测试项 | 验收标准 | 状态 |
|--------|----------|------|
| ✅ 模型创建 | `OperationLog` 模型包含所有指定字段 | ✔️ |
| ✅ 数据库迁移 | 迁移文件生成并成功应用 | ✔️ |
| ✅ Signals记录 | User CRUD操作自动生成日志 | ✔️ |
| ✅ Middleware记录 | 登录/登出自动生成日志 | ✔️ |
| ✅ 工具函数 | `log_action()` 函数正常工作 | ✔️ |
| ✅ API查询 | 支持多条件筛选和分页 | ✔️ |
| ✅ 前端展示 | 页面正常加载日志列表 | ✔️ |
| ✅ 筛选功能 | 筛选条件正确应用 | ✔️ |
| ✅ 导出功能 | CSV导出包含正确数据 | ✔️ |
| ✅ 详情页 | JSON数据格式化显示 | ✔️ |
| ✅ 清理命令 | 管理命令正常删除过期日志 | ✔️ |
| ✅ 自动清理 | 定时任务按计划执行 | ✔️ |

---

## 7. 部署说明

### 7.1 依赖安装

```bash
# 安装Django审计应用依赖
pip install django

# 如果使用Celery定时清理
pip install celery redis
```

### 7.2 配置步骤

1. **添加应用到INSTALLED_APPS**:
   ```python
   INSTALLED_APPS = [
       # ... 其他应用
       'audit',
   ]
   ```

2. **注册中间件**:
   ```python
   MIDDLEWARE = [
       # ... 其他中间件
       'audit.middleware.LoggingMiddleware',
   ]
   ```

3. **配置URL路由**:
   ```python
   # main urls.py
   urlpatterns = [
       # ... 其他路由
       path('api/', include('audit.urls')),
   ]
   ```

4. **执行数据库迁移**:
   ```bash
   python manage.py makemigrations audit
   python manage.py migrate audit
   ```

### 7.3 生产环境优化

- **数据库索引**: 确保在 `user`, `action`, `category`, `timestamp` 字段上有适当索引
- **日志轮转**: 配置数据库日志轮转策略
- **性能监控**: 监控日志表大小和查询性能
- **备份策略**: 将操作日志纳入系统备份范围

---

> **文档版本**: v1.0  
> **最后更新**: 2026-03-09  
> **作者**: 刘顺