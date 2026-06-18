# Django 管理后台开发文档 - 第二阶段

> **模块**: 操作日志审计 + 系统配置管理  
> **目标**: 增强系统的可审计性和可配置性  
> **集成方式**: 作为独立应用模块集成到主项目

---

## 目录结构更新
```
django-project/
├── manage.py
├── django_project/          # 项目主目录
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── users/                   # 用户管理应用
├── roles/                   # 角色管理应用
├── audit/                   # 操作日志审计模块 ← 新增
│   ├── __init__.py
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   ├── middleware.py
│   ├── utils.py
│   ├── management/
│   │   └── commands/
│   │       └── clean_logs.py
│   └── templates/
│       └── audit/
├── config/                  # 系统配置管理模块 ← 新增
│   ├── __init__.py
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   ├── config_manager.py
│   ├── management/
│   │   └── commands/
│   │       └── backup_db.py
│   └── migrations/
│       └── 0001_populate_system_config.py
├── api/
├── docs/
└── requirements.txt
```

---

## 5. 操作日志审计模块

### 5.1 日志数据模型设计

#### 5.1.1 OperationLog 模型
```python
# audit/models.py
from django.db import models
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType

class OperationLog(models.Model):
    ACTION_CHOICES = [
        ('CREATE', '创建'),
        ('UPDATE', '更新'),
        ('DELETE', '删除'),
        ('LOGIN', '登录'),
        ('LOGOUT', '登出'),
    ]
    
    LEVEL_CHOICES = [
        ('INFO', '信息'),
        ('WARNING', '警告'),
        ('AUDIT', '审计'),
    ]
    
    user = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        verbose_name='操作用户'
    )
    timestamp = models.DateTimeField(auto_now_add=True, verbose_name='操作时间')
    ip_address = models.GenericIPAddressField(null=True, verbose_name='IP地址')
    user_agent = models.TextField(blank=True, verbose_name='用户代理')
    model_name = models.CharField(max_length=100, blank=True, verbose_name='模型名称')
    object_id = models.PositiveIntegerField(null=True, verbose_name='对象ID')
    action = models.CharField(max_length=20, choices=ACTION_CHOICES, verbose_name='操作类型')
    description = models.TextField(blank=True, verbose_name='操作描述')
    changes = models.JSONField(default=dict, blank=True, verbose_name='变更详情')
    level = models.CharField(max_length=10, choices=LEVEL_CHOICES, default='INFO', verbose_name='日志级别')
    category = models.CharField(max_length=50, blank=True, verbose_name='分类')
    
    class Meta:
        verbose_name = '操作日志'
        verbose_name_plural = '操作日志'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['user', '-timestamp']),
            models.Index(fields=['action', '-timestamp']),
            models.Index(fields=['model_name', 'object_id']),
        ]
    
    def __str__(self):
        return f'{self.user} - {self.action} - {self.timestamp}'
```

### 5.2 自动记录机制实现

#### 5.2.1 信号监听器
```python
# audit/signals.py
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import OperationLog
from .utils import log_action

@receiver(post_save)
def log_model_save(sender, instance, created, **kwargs):
    """记录模型保存操作"""
    if sender._meta.app_label in ['users', 'roles']:  # 只监听关键模型
        action = 'CREATE' if created else 'UPDATE'
        log_action(
            user=getattr(instance, 'created_by', None) or getattr(instance, 'updated_by', None),
            action=action,
            obj=instance,
            description=f"{'创建' if created else '更新'} {sender._meta.verbose_name}: {str(instance)}"
        )

@receiver(post_delete)
def log_model_delete(sender, instance, **kwargs):
    """记录模型删除操作"""
    if sender._meta.app_label in ['users', 'roles']:
        log_action(
            user=getattr(instance, 'deleted_by', None),
            action='DELETE',
            obj=instance,
            description=f"删除 {sender._meta.verbose_name}: {str(instance)}"
        )
```

#### 5.2.2 LoggingMiddleware 中间件
```python
# audit/middleware.py
import json
from django.utils.deprecation import MiddlewareMixin
from .utils import log_action
from django.contrib.auth.models import User

class LoggingMiddleware(MiddlewareMixin):
    def process_request(self, request):
        # 记录登录操作
        if request.path == '/login/' and request.method == 'POST':
            username = request.POST.get('username')
            if username:
                try:
                    user = User.objects.get(username=username)
                    log_action(user, 'LOGIN', description=f"用户 {username} 登录")
                except User.DoesNotExist:
                    pass
        
        # 记录登出操作
        if request.path == '/logout/' and request.user.is_authenticated:
            log_action(request.user, 'LOGOUT', description=f"用户 {request.user.username} 登出")
    
    def process_response(self, request, response):
        return response
```

#### 5.2.3 通用日志工具函数
```python
# audit/utils.py
import json
from django.contrib.auth.models import User
from .models import OperationLog
from django.http import HttpRequest

def log_action(user, action, obj=None, message='', changes=None, request=None, level='INFO', category=''):
    """
    通用日志记录函数
    
    Args:
        user: User 对象或 None
        action: 操作类型 (CREATE/UPDATE/DELETE/LOGIN/LOGOUT)
        obj: 被操作的对象 (可选)
        message: 操作描述
        changes: 变更详情字典 {'before': {}, 'after': {}}
        request: HttpRequest 对象 (用于获取 IP 和 User-Agent)
        level: 日志级别
        category: 分类
    """
    try:
        log_data = {
            'user': user,
            'action': action,
            'description': message,
            'changes': changes or {},
            'level': level,
            'category': category,
        }
        
        # 从请求中获取额外信息
        if request:
            log_data['ip_address'] = get_client_ip(request)
            log_data['user_agent'] = request.META.get('HTTP_USER_AGENT', '')
        
        # 从对象中获取模型信息
        if obj:
            log_data['model_name'] = obj.__class__.__name__
            log_data['object_id'] = getattr(obj, 'pk', None)
        
        OperationLog.objects.create(**log_data)
    except Exception as e:
        # 日志记录失败不应影响主业务流程
        print(f"日志记录失败: {e}")

def get_client_ip(request):
    """获取客户端真实IP"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip
```

### 5.3 后台日志查询与展示界面

#### 5.3.1 日志列表视图
```python
# audit/views.py
from django.shortcuts import render
from django.core.paginator import Paginator
from django.db.models import Q
from .models import OperationLog
from datetime import datetime

def log_list(request):
    """日志列表页面"""
    logs = OperationLog.objects.all().select_related('user')
    
    # 筛选条件
    user_id = request.GET.get('user')
    action = request.GET.get('action')
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    level = request.GET.get('level')
    
    if user_id:
        logs = logs.filter(user_id=user_id)
    if action:
        logs = logs.filter(action=action)
    if start_date:
        logs = logs.filter(timestamp__gte=datetime.strptime(start_date, '%Y-%m-%d'))
    if end_date:
        logs = logs.filter(timestamp__lte=datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1))
    if level:
        logs = logs.filter(level=level)
    
    # 分页
    paginator = Paginator(logs, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # 获取所有用户用于筛选
    users = User.objects.all()
    
    context = {
        'logs': page_obj,
        'users': users,
        'filter_params': {
            'user': user_id,
            'action': action,
            'start_date': start_date,
            'end_date': end_date,
            'level': level,
        }
    }
    return render(request, 'audit/log_list.html', context)
```

#### 5.3.2 日志详情视图
```python
def log_detail(request, log_id):
    """日志详情页面"""
    log = OperationLog.objects.get(id=log_id)
    changes = log.changes
    
    # 格式化 JSON 数据显示
    formatted_changes = {}
    if changes:
        for key, value in changes.items():
            if isinstance(value, dict):
                formatted_changes[key] = json.dumps(value, indent=2, ensure_ascii=False)
            else:
                formatted_changes[key] = str(value)
    
    context = {
        'log': log,
        'formatted_changes': formatted_changes,
    }
    return render(request, 'audit/log_detail.html', context)
```

#### 5.3.3 CSV 导出功能
```python
import csv
from django.http import HttpResponse

def export_logs_csv(request):
    """导出日志为 CSV"""
    logs = OperationLog.objects.all()
    
    # 应用相同的筛选条件
    # ... (同 log_list 中的筛选逻辑)
    
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="operation_logs.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['时间', '用户', 'IP地址', '操作类型', '模型', '对象ID', '描述', '日志级别'])
    
    for log in logs[:10000]:  # 限制导出数量
        writer.writerow([
            log.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            log.user.username if log.user else '匿名',
            log.ip_address or '',
            log.get_action_display(),
            log.model_name or '',
            log.object_id or '',
            log.description,
            log.get_level_display(),
        ])
    
    return response
```

### 5.4 日志管理与保留策略

#### 5.4.1 清理日志管理命令
```python
# audit/management/commands/clean_logs.py
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from audit.models import OperationLog

class Command(BaseCommand):
    help = '清理旧的操作日志'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=90,
            help='保留多少天的日志 (默认: 90天)'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='仅显示将要删除的日志数量，不实际删除'
        )
    
    def handle(self, *args, **options):
        days = options['days']
        cutoff_date = timezone.now() - timedelta(days=days)
        
        old_logs = OperationLog.objects.filter(timestamp__lt=cutoff_date)
        count = old_logs.count()
        
        if options['dry_run']:
            self.stdout.write(f'将删除 {count} 条 {days} 天前的日志')
        else:
            deleted_count, _ = old_logs.delete()
            self.stdout.write(f'成功删除 {deleted_count} 条日志')
```

---

## 6. 系统配置管理模块

### 6.1 动态配置模型设计

#### 6.1.1 SystemConfig 模型
```python
# config/models.py
from django.db import models
import json

class SystemConfig(models.Model):
    VALUE_TYPE_CHOICES = [
        ('string', '字符串'),
        ('integer', '整数'),
        ('boolean', '布尔值'),
        ('json', 'JSON'),
    ]
    
    key = models.CharField(max_length=100, unique=True, verbose_name='配置键')
    value = models.TextField(verbose_name='配置值')
    value_type = models.CharField(max_length=20, choices=VALUE_TYPE_CHOICES, default='string', verbose_name='值类型')
    group = models.CharField(max_length=50, default='general', verbose_name='分组')
    description = models.TextField(blank=True, verbose_name='描述')
    is_public = models.BooleanField(default=False, verbose_name='是否公开')
    
    class Meta:
        verbose_name = '系统配置'
        verbose_name_plural = '系统配置'
        indexes = [
            models.Index(fields=['group']),
            models.Index(fields=['is_public']),
        ]
    
    def __str__(self):
        return f'{self.group}.{self.key}'
    
    def get_typed_value(self):
        """根据 value_type 返回正确类型的值"""
        try:
            if self.value_type == 'integer':
                return int(self.value)
            elif self.value_type == 'boolean':
                return self.value.lower() in ('true', '1', 'yes', 'on')
            elif self.value_type == 'json':
                return json.loads(self.value)
            else:
                return self.value
        except (ValueError, json.JSONDecodeError):
            return self.value
```

### 6.2 配置管理后台界面

#### 6.2.1 配置管理视图
```python
# config/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.cache import cache
from .models import SystemConfig
from .forms import SystemConfigForm

def config_list(request):
    """配置列表页面"""
    configs = SystemConfig.objects.all().order_by('group', 'key')
    groups = configs.values_list('group', flat=True).distinct()
    
    grouped_configs = {}
    for group in groups:
        grouped_configs[group] = configs.filter(group=group)
    
    context = {
        'grouped_configs': grouped_configs,
    }
    return render(request, 'config/config_list.html', context)

def config_edit(request, config_id=None):
    """编辑配置项"""
    if config_id:
        config = get_object_or_404(SystemConfig, id=config_id)
        title = f'编辑配置: {config.key}'
    else:
        config = None
        title = '新增配置'
    
    if request.method == 'POST':
        form = SystemConfigForm(request.POST, instance=config)
        if form.is_valid():
            saved_config = form.save()
            # 清除缓存
            cache.delete(f'system_config_{saved_config.key}')
            messages.success(request, '配置保存成功')
            return redirect('config_list')
    else:
        form = SystemConfigForm(instance=config)
    
    context = {
        'form': form,
        'title': title,
    }
    return render(request, 'config/config_form.html', context)
```

#### 6.2.2 配置表单
```python
# config/forms.py
from django import forms
from .models import SystemConfig

class SystemConfigForm(forms.ModelForm):
    class Meta:
        model = SystemConfig
        fields = ['key', 'value', 'value_type', 'group', 'description', 'is_public']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'value': forms.Textarea(attrs={'rows': 4}),
        }
    
    def clean_key(self):
        key = self.cleaned_data['key']
        if not key.replace('_', '').replace('-', '').isalnum():
            raise forms.ValidationError('配置键只能包含字母、数字、下划线和连字符')
        return key
```

### 6.3 配置读取与缓存封装

#### 6.3.1 配置管理工具类
```python
# config/config_manager.py
from django.core.cache import cache
from django.conf import settings
from .models import SystemConfig
import logging

logger = logging.getLogger(__name__)

class ConfigManager:
    CACHE_TIMEOUT = getattr(settings, 'CONFIG_CACHE_TIMEOUT', 3600)  # 1小时
    
    @classmethod
    def get(cls, key, default=None):
        """
        获取配置值
        
        Args:
            key: 配置键
            default: 默认值
            
        Returns:
            配置值（已转换为正确类型）或默认值
        """
        cache_key = f'system_config_{key}'
        cached_value = cache.get(cache_key)
        
        if cached_value is not None:
            return cached_value
        
        try:
            config = SystemConfig.objects.get(key=key)
            typed_value = config.get_typed_value()
            # 缓存结果
            cache.set(cache_key, typed_value, cls.CACHE_TIMEOUT)
            return typed_value
        except SystemConfig.DoesNotExist:
            logger.warning(f'配置项 {key} 不存在，返回默认值')
            return default
    
    @classmethod
    def get_all_public(cls):
        """获取所有公开配置"""
        cache_key = 'system_config_all_public'
        cached_configs = cache.get(cache_key)
        
        if cached_configs is not None:
            return cached_configs
        
        configs = {}
        public_configs = SystemConfig.objects.filter(is_public=True)
        for config in public_configs:
            configs[config.key] = config.get_typed_value()
        
        cache.set(cache_key, configs, cls.CACHE_TIMEOUT)
        return configs

# 便捷函数
def get_config(key, default=None):
    return ConfigManager.get(key, default)
```

#### 6.3.2 缓存刷新信号
```python
# config/signals.py
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.core.cache import cache
from .models import SystemConfig

@receiver(post_save, sender=SystemConfig)
@receiver(post_delete, sender=SystemConfig)
def refresh_config_cache(sender, instance, **kwargs):
    """配置变更时刷新缓存"""
    cache.delete(f'system_config_{instance.key}')
    cache.delete('system_config_all_public')
```

### 6.4 配置项初始化与迁移

#### 6.4.1 默认配置迁移文件
```python
# config/migrations/0001_populate_system_config.py
from django.db import migrations
from django.conf import settings

def create_default_configs(apps, schema_editor):
    SystemConfig = apps.get_model('config', 'SystemConfig')
    
    default_configs = [
        {
            'key': 'site_title',
            'value': '管理后台系统',
            'value_type': 'string',
            'group': 'site',
            'description': '网站标题',
            'is_public': True,
        },
        {
            'key': 'maintenance_mode',
            'value': 'false',
            'value_type': 'boolean',
            'group': 'system',
            'description': '维护模式开关',
            'is_public': False,
        },
        {
            'key': 'max_login_attempts',
            'value': '5',
            'value_type': 'integer',
            'group': 'security',
            'description': '最大登录尝试次数',
            'is_public': False,
        },
        {
            'key': 'default_page_size',
            'value': '20',
            'value_type': 'integer',
            'group': 'ui',
            'description': '默认分页大小',
            'is_public': True,
        },
    ]
    
    for config_data in default_configs:
        SystemConfig.objects.get_or_create(
            key=config_data['key'],
            defaults=config_data
        )

def reverse_create_default_configs(apps, schema_editor):
    SystemConfig = apps.get_model('config', 'SystemConfig')
    SystemConfig.objects.filter(key__in=[
        'site_title', 'maintenance_mode', 'max_login_attempts', 'default_page_size'
    ]).delete()

class Migration(migrations.Migration):
    dependencies = [
        ('config', '0001_initial'),
    ]
    
    operations = [
        migrations.RunPython(create_default_configs, reverse_create_default_configs),
    ]
```

### 6.5 数据库备份和迁移

#### 6.5.1 数据库备份管理命令
```python
# config/management/commands/backup_db.py
import os
import subprocess
import datetime
from django.core.management.base import BaseCommand
from django.conf import settings
from django.db import connection

class Command(BaseCommand):
    help = '备份数据库'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--output-dir',
            type=str,
            default='/backups',
            help='备份文件输出目录 (默认: /backups)'
        )
        parser.add_argument(
            '--compress',
            action='store_true',
            help='压缩备份文件'
        )
    
    def handle(self, *args, **options):
        output_dir = options['output_dir']
        compress = options['compress']
        
        # 创建备份目录
        os.makedirs(output_dir, exist_ok=True)
        
        # 生成备份文件名
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        db_name = settings.DATABASES['default']['NAME']
        backup_filename = f"{os.path.basename(db_name)}_{timestamp}.sql"
        backup_path = os.path.join(output_dir, backup_filename)
        
        # 根据数据库类型执行备份
        db_engine = settings.DATABASES['default']['ENGINE']
        
        if 'sqlite3' in db_engine:
            # SQLite 直接复制文件
            import shutil
            shutil.copy2(db_name, backup_path)
            self.stdout.write(f'SQLite 备份完成: {backup_path}')
            
        elif 'mysql' in db_engine:
            # MySQL 使用 mysqldump
            db_settings = settings.DATABASES['default']
            cmd = [
                'mysqldump',
                f"--host={db_settings.get('HOST', 'localhost')}",
                f"--port={db_settings.get('PORT', '3306')}",
                f"--user={db_settings['USER']}",
                f"--password={db_settings['PASSWORD']}",
                db_settings['NAME']
            ]
            
            try:
                with open(backup_path, 'w') as f:
                    result = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE, text=True, timeout=300)
                    if result.returncode != 0:
                        raise subprocess.CalledProcessError(result.returncode, cmd, result.stderr)
                
                if compress:
                    # 压缩备份文件
                    subprocess.run(['gzip', backup_path], check=True)
                    backup_path += '.gz'
                    self.stdout.write(f'MySQL 备份完成并压缩: {backup_path}')
                else:
                    self.stdout.write(f'MySQL 备份完成: {backup_path}')
                    
            except subprocess.TimeoutExpired:
                self.stdout.write(self.style.ERROR('备份超时'))
            except subprocess.CalledProcessError as e:
                self.stdout.write(self.style.ERROR(f'备份失败: {e.stderr}'))
            except FileNotFoundError:
                self.stdout.write(self.style.ERROR('mysqldump 命令未找到，请确保 MySQL 客户端已安装'))
                
        else:
            self.stdout.write(self.style.ERROR(f'不支持的数据库引擎: {db_engine}'))
```

---

## 7. 集成与部署

### 7.1 settings.py 更新
```python
# django_project/settings.py
INSTALLED_APPS = [
    # ... 其他应用
    'audit',
    'config',
]

MIDDLEWARE = [
    # ... 其他中间件
    'audit.middleware.LoggingMiddleware',
]

# 缓存配置
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
    }
}

# 配置缓存超时时间
CONFIG_CACHE_TIMEOUT = 3600
```

### 7.2 URL 配置
```python
# django_project/urls.py
from django.urls import path, include

urlpatterns = [
    # ... 其他URL
    path('audit/', include('audit.urls')),
    path('config/', include('config.urls')),
]
```

### 7.3 开发里程碑（第二阶段）

| 阶段 | 任务 | 预计时间 |
|------|------|----------|
1 | 操作日志模型 + 信号监听器 | 2天 |
2 | 日志中间件 + 工具函数 | 1天 |
3 | 日志查询界面 + 导出功能 | 2天 |
4 | 日志清理管理命令 | 1天 |
5 | 系统配置模型 + 管理界面 | 2天 |
6 | 配置缓存 + 信号刷新 | 1天 |
7 | 默认配置迁移 + 数据库备份 | 1天 |
8 | 集成测试 + 文档完善 | 2天 |

**第二阶段总预估**: 12天

---

## 8. 注意事项

### 8.1 性能考虑
- 日志表需要定期清理，避免数据量过大
- 配置项使用缓存，减少数据库查询
- 日志查询页面使用分页和索引优化

### 8.2 安全性
- 敏感配置项设置 `is_public=False`
- 日志中的敏感信息需要脱敏处理
- 数据库备份文件需要适当的权限控制

### 8.3 扩展性
- 日志模块支持自定义分类和级别
- 配置模块支持动态添加新的配置项
- 备份命令支持多种数据库类型

> 文档版本: v2.0  
> 最后更新: 2026-03-09  
> 作者: 刘顺