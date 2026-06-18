# Django 管理后台开发文档 - 第三至第八阶段

> **模块**: 业务数据管理 + 效率工具 + 工作流 + 定时任务 + 数据可视化 + 系统维护  
> **目标**: 构建企业级管理后台系统  
> **集成方式**: 模块化设计，逐步集成

---

## 目录结构更新
```
django-project/
├── manage.py
├── django_project/
├── users/
├── roles/
├── audit/
├── config/
├── content/                 # 通用内容管理模块 ← 新增
│   ├── __init__.py
│   ├── models.py           # Article, Product, Order等
│   ├── views.py
│   ├── urls.py
│   ├── forms.py
│   ├── widgets.py          # 自定义组件
│   └── media/              # 文件管理
├── tools/                   # 效率与高级功能模块 ← 新增
│   ├── __init__.py
│   ├── views.py
│   ├── management/
│   │   └── commands/
│   │       └── run_task.py
│   └── tasks.py            # Celery任务
├── workflow/                # 工作流与审批模块 ← 新增
│   ├── __init__.py
│   ├── models.py           # ApprovalFlow, ApprovalRecord
│   ├── views.py
│   └── signals.py
├── dashboard/               # 数据仪表盘模块 ← 新增
│   ├── __init__.py
│   ├── views.py
│   ├── metrics.py          # 指标计算
│   └── charts.py           # 图表配置
├── reports/                 # 报表生成模块 ← 新增
│   ├── __init__.py
│   ├── models.py           # ReportTemplate, ReportHistory
│   ├── views.py
│   └── query_builder.py    # 查询构建器
├── api/                     # API管理模块 ← 新增
│   ├── __init__.py
│   ├── views.py
│   ├── serializers.py
│   └── permissions.py
├── monitoring/              # 系统监控模块 ← 新增
│   ├── __init__.py
│   ├── views.py
│   ├── health_check.py
│   └── celery_monitor.py
└── requirements.txt        # 添加新依赖
```

---

## 11. 通用内容管理模块

### 11.1 业务模型CRUD管理界面

#### 11.1.1 核心业务模型设计
```python
# content/models.py
from django.db import models
from django.contrib.auth.models import User
from django.urls import reverse

class BaseModel(models.Model):
    """基础模型，包含通用字段"""
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    created_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL,
        null=True,
        related_name='%(class)s_created',
        verbose_name='创建人'
    )
    updated_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL,
        null=True,
        related_name='%(class)s_updated',
        verbose_name='更新人'
    )
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    
    class Meta:
        abstract = True

class Article(BaseModel):
    title = models.CharField(max_length=200, verbose_name='标题')
    slug = models.SlugField(max_length=200, unique=True, verbose_name='别名')
    content = models.TextField(verbose_name='内容')
    summary = models.TextField(blank=True, verbose_name='摘要')
    category = models.ForeignKey(
        'Category', 
        on_delete=models.PROTECT,
        verbose_name='分类'
    )
    tags = models.ManyToManyField('Tag', blank=True, verbose_name='标签')
    featured_image = models.ImageField(upload_to='articles/', blank=True, verbose_name='特色图片')
    
    class Meta:
        verbose_name = '文章'
        verbose_name_plural = '文章'
        ordering = ['-created_at']
    
    def __str__(self):
        return self.title
    
    def get_absolute_url(self):
        return reverse('article_detail', kwargs={'slug': self.slug})

class Product(BaseModel):
    name = models.CharField(max_length=100, verbose_name='产品名称')
    code = models.CharField(max_length=50, unique=True, verbose_name='产品编码')
    description = models.TextField(blank=True, verbose_name='描述')
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='价格')
    stock = models.PositiveIntegerField(default=0, verbose_name='库存')
    category = models.ForeignKey('ProductCategory', on_delete=models.PROTECT, verbose_name='产品分类')
    images = models.ManyToManyField('MediaFile', blank=True, verbose_name='图片')
    
    class Meta:
        verbose_name = '产品'
        verbose_name_plural = '产品'
    
    def __str__(self):
        return f'{self.name} ({self.code})'

class Order(BaseModel):
    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('processing', '处理中'),
        ('shipped', '已发货'),
        ('delivered', '已送达'),
        ('cancelled', '已取消'),
        ('refunded', '已退款'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.PROTECT, verbose_name='用户')
    order_number = models.CharField(max_length=50, unique=True, verbose_name='订单号')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='总金额')
    shipping_address = models.TextField(verbose_name='收货地址')
    
    class Meta:
        verbose_name = '订单'
        verbose_name_plural = '订单'
        ordering = ['-created_at']
    
    def __str__(self):
        return f'订单 #{self.order_number} - {self.user.username}'
```

#### 11.1.2 通用CRUD视图基类
```python
# content/views.py
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
from django.urls import reverse_lazy
from django.contrib import messages
from django.http import JsonResponse
from django.db import transaction
from .models import BaseModel

class BaseListView(ListView):
    """通用列表视图基类"""
    paginate_by = 20
    search_fields = []
    filter_fields = []
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # 搜索过滤
        search_query = self.request.GET.get('q')
        if search_query and self.search_fields:
            from django.db.models import Q
            q_objects = Q()
            for field in self.search_fields:
                q_objects |= Q(**{f'{field}__icontains': search_query})
            queryset = queryset.filter(q_objects)
        
        # 状态过滤
        status_filter = self.request.GET.get('status')
        if status_filter:
            queryset = queryset.filter(is_active=(status_filter == 'active'))
        
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['search_query'] = self.request.GET.get('q', '')
        context['status_filter'] = self.request.GET.get('status', '')
        return context

class BaseCreateView(CreateView):
    """通用创建视图基类"""
    success_message = "创建成功"
    
    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)
    
    def get_success_url(self):
        messages.success(self.request, self.success_message)
        return reverse_lazy(self.success_url_name)

class BaseUpdateView(UpdateView):
    """通用更新视图基类"""
    success_message = "更新成功"
    
    def form_valid(self, form):
        form.instance.updated_by = self.request.user
        return super().form_valid(form)
    
    def get_success_url(self):
        messages.success(self.request, self.success_message)
        return reverse_lazy(self.success_url_name)

class BaseDeleteView(DeleteView):
    """通用删除视图基类"""
    success_message = "删除成功"
    
    def delete(self, request, *args, **kwargs):
        messages.success(self.request, self.success_message)
        return super().delete(request, *args, **kwargs)
```

#### 11.1.3 列表页功能实现
```python
# content/templates/content/list_base.html
{% extends "base.html" %}

{% block content %}
<div class="container-fluid">
    <!-- 搜索和筛选区域 -->
    <div class="card mb-4">
        <div class="card-body">
            <form method="get" class="row g-3">
                <div class="col-md-6">
                    <input type="text" name="q" class="form-control" placeholder="搜索..." value="{{ search_query }}">
                </div>
                <div class="col-md-3">
                    <select name="status" class="form-select">
                        <option value="">全部状态</option>
                        <option value="active" {% if status_filter == 'active' %}selected{% endif %}>启用</option>
                        <option value="inactive" {% if status_filter == 'inactive' %}selected{% endif %}>禁用</option>
                    </select>
                </div>
                <div class="col-md-3">
                    <button type="submit" class="btn btn-primary w-100">搜索</button>
                </div>
            </form>
        </div>
    </div>

    <!-- 批量操作区域 -->
    <div class="card mb-4">
        <div class="card-body">
            <div class="d-flex justify-content-between align-items-center">
                <div>
                    <div class="form-check">
                        <input class="form-check-input" type="checkbox" id="select-all">
                        <label class="form-check-label" for="select-all">全选</label>
                    </div>
                </div>
                <div>
                    <div class="btn-group">
                        <button class="btn btn-outline-secondary dropdown-toggle" type="button" data-bs-toggle="dropdown">
                            批量操作
                        </button>
                        <ul class="dropdown-menu">
                            <li><a class="dropdown-item" href="#" data-action="enable">启用</a></li>
                            <li><a class="dropdown-item" href="#" data-action="disable">禁用</a></li>
                            <li><a class="dropdown-item text-danger" href="#" data-action="delete">删除</a></li>
                        </ul>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <!-- 数据表格 -->
    <div class="card">
        <div class="card-body">
            <table class="table table-hover">
                <thead>
                    <tr>
                        <th><input type="checkbox" class="form-check-input select-all-checkbox"></th>
                        {% for field in list_display %}
                            <th>{{ field.verbose_name }}</th>
                        {% endfor %}
                        <th>操作</th>
                    </tr>
                </thead>
                <tbody>
                    {% for obj in object_list %}
                    <tr data-id="{{ obj.id }}">
                        <td><input type="checkbox" class="form-check-input row-checkbox" data-id="{{ obj.id }}"></td>
                        {% for field in list_display %}
                            <td>{% if field.name == 'is_active' %}{% if obj.is_active %}✓{% else %}✗{% endif %}{% elif field.name == 'created_at' %}{{ obj.created_at|date:"Y-m-d H:i" }}{% else %}{{ obj|getattr:field.name }}{% endif %}</td>
                        {% endfor %}
                        <td>
                            <a href="{% url 'article_edit' obj.slug %}" class="btn btn-sm btn-outline-primary">编辑</a>
                            <a href="{% url 'article_detail' obj.slug %}" class="btn btn-sm btn-outline-secondary">查看</a>
                        </td>
                    </tr>
                    {% empty %}
                    <tr>
                        <td colspan="100%" class="text-center">暂无数据</td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
            
            <!-- 分页 -->
            {% if is_paginated %}
            <nav aria-label="Page navigation">
                <ul class="pagination justify-content-center">
                    {% if page_obj.has_previous %}
                    <li class="page-item"><a class="page-link" href="?page={{ page_obj.previous_page_number }}&q={{ search_query }}&status={{ status_filter }}">上一页</a></li>
                    {% endif %}
                    
                    {% for num in page_obj.paginator.page_range %}
                    {% if page_obj.number == num %}
                    <li class="page-item active"><span class="page-link">{{ num }}</span></li>
                    {% elif num > page_obj.number|add:'-3' and num < page_obj.number|add:'3' %}
                    <li class="page-item"><a class="page-link" href="?page={{ num }}&q={{ search_query }}&status={{ status_filter }}">{{ num }}</a></li>
                    {% endif %}
                    {% endfor %}
                    
                    {% if page_obj.has_next %}
                    <li class="page-item"><a class="page-link" href="?page={{ page_obj.next_page_number }}&q={{ search_query }}&status={{ status_filter }}">下一页</a></li>
                    {% endif %}
                </ul>
            </nav>
            {% endif %}
        </div>
    </div>
</div>

<script>
$(document).ready(function() {
    // 全选功能
    $('#select-all').on('change', function() {
        $('.row-checkbox').prop('checked', this.checked);
    });
    
    // 批量操作
    $('.dropdown-menu a').on('click', function(e) {
        e.preventDefault();
        var action = $(this).data('action');
        var selectedIds = [];
        
        $('.row-checkbox:checked').each(function() {
            selectedIds.push($(this).data('id'));
        });
        
        if (selectedIds.length === 0) {
            alert('请先选择要操作的记录');
            return;
        }
        
        if (action === 'delete') {
            if (!confirm('确定要删除选中的记录吗？此操作不可恢复！')) {
                return;
            }
        }
        
        // AJAX 批量操作
        $.ajax({
            url: '{% url "batch_action" %}',
            method: 'POST',
            data: {
                'action': action,
                'ids': JSON.stringify(selectedIds),
                'csrfmiddlewaretoken': '{{ csrf_token }}'
            },
            success: function(response) {
                alert('操作成功');
                location.reload();
            },
            error: function() {
                alert('操作失败');
            }
        });
    });
});
</script>
</body>
</html>
```

### 11.2 富媒体与文件管理集成

#### 11.2.1 文件模型
```python
# content/models.py
class MediaFile(models.Model):
    FILE_TYPE_CHOICES = [
        ('image', '图片'),
        ('document', '文档'),
        ('video', '视频'),
        ('audio', '音频'),
        ('other', '其他'),
    ]
    
    file = models.FileField(upload_to='uploads/%Y/%m/%d/', verbose_name='文件')
    name = models.CharField(max_length=255, verbose_name='文件名')
    file_type = models.CharField(max_length=20, choices=FILE_TYPE_CHOICES, verbose_name='文件类型')
    size = models.PositiveIntegerField(verbose_name='文件大小')
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name='上传者')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='上传时间')
    
    class Meta:
        verbose_name = '媒体文件'
        verbose_name_plural = '媒体文件'
    
    def __str__(self):
        return self.name
    
    def save(self, *args, **kwargs):
        if not self.name:
            self.name = self.file.name
        if not self.size:
            self.size = self.file.size
        super().save(*args, **kwargs)
```

#### 11.2.2 文件上传组件
```javascript
// static/js/upload.js
class FileUploader {
    constructor(options) {
        this.element = document.querySelector(options.element);
        this.url = options.url;
        this.maxFileSize = options.maxFileSize || 10 * 1024 * 1024; // 10MB
        this.allowedTypes = options.allowedTypes || [];
        this.onUploadComplete = options.onUploadComplete || function() {};
        
        this.init();
    }
    
    init() {
        const dropZone = this.element.querySelector('.drop-zone');
        const fileInput = this.element.querySelector('input[type="file"]');
        
        // 拖拽事件
        dropZone.addEventListener('dragover', (e) => {
            e.preventDefault();
            dropZone.classList.add('drag-over');
        });
        
        dropZone.addEventListener('dragleave', () => {
            dropZone.classList.remove('drag-over');
        });
        
        dropZone.addEventListener('drop', (e) => {
            e.preventDefault();
            dropZone.classList.remove('drag-over');
            this.handleFiles(e.dataTransfer.files);
        });
        
        // 点击选择文件
        dropZone.addEventListener('click', () => {
            fileInput.click();
        });
        
        fileInput.addEventListener('change', (e) => {
            this.handleFiles(e.target.files);
        });
    }
    
    handleFiles(files) {
        const validFiles = Array.from(files).filter(file => {
            if (this.maxFileSize && file.size > this.maxFileSize) {
                alert(`文件 ${file.name} 大小超过限制 (${this.maxFileSize / 1024 / 1024}MB)`);
                return false;
            }
            
            if (this.allowedTypes.length > 0 && !this.allowedTypes.includes(file.type.split('/')[0])) {
                alert(`文件 ${file.name} 类型不支持`);
                return false;
            }
            
            return true;
        });
        
        if (validFiles.length > 0) {
            this.uploadFiles(validFiles);
        }
    }
    
    uploadFiles(files) {
        const formData = new FormData();
        
        files.forEach(file => {
            formData.append('files', file);
        });
        
        const xhr = new XMLHttpRequest();
        xhr.open('POST', this.url, true);
        xhr.upload.onprogress = (e) => {
            if (e.lengthComputable) {
                const percent = (e.loaded / e.total) * 100;
                console.log(`上传进度: ${percent}%`);
            }
        };
        
        xhr.onload = () => {
            if (xhr.status === 200) {
                const response = JSON.parse(xhr.responseText);
                this.onUploadComplete(response);
            } else {
                alert('上传失败');
            }
        };
        
        xhr.send(formData);
    }
}
```

#### 11.2.3 富文本编辑器集成
```python
# content/forms.py
from django import forms
from .models import Article
from django.forms.widgets import Textarea

class ArticleForm(forms.ModelForm):
    content = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'tinymce-editor',
            'rows': 15,
            'placeholder': '请输入文章内容...'
        }),
        label='内容'
    )
    
    class Meta:
        model = Article
        fields = ['title', 'slug', 'summary', 'content', 'category', 'tags', 'featured_image']
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 添加富文本编辑器配置
        self.fields['content'].widget.attrs.update({
            'data-tinymce-init': json.dumps({
                'selector': '.tinymce-editor',
                'plugins': 'lists link image paste code table',
                'toolbar': 'undo redo | formatselect | bold italic | alignleft aligncenter alignright | bullist numlist outdent indent | link image | code',
                'height': 500,
                'images_upload_url': '/api/media/upload/',
                'automatic_uploads': True,
                'images_reuse_filename': True,
                'relative_urls': False,
                'remove_script_host': False,
                'convert_urls': True,
            })
        })
```

### 11.3 数据关联与选择器

#### 11.3.1 下拉搜索选择器
```javascript
// static/js/select2-search.js
class SearchSelect {
    constructor(element, options) {
        this.element = element;
        this.options = options;
        this.init();
    }
    
    init() {
        const select = this.element;
        const container = document.createElement('div');
        container.className = 'search-select-container';
        
        const input = document.createElement('input');
        input.type = 'text';
        input.placeholder = '搜索...';
        input.className = 'form-control search-input';
        
        const dropdown = document.createElement('div');
        dropdown.className = 'dropdown-menu search-dropdown show';
        dropdown.style.display = 'none';
        
        container.appendChild(input);
        container.appendChild(dropdown);
        select.parentNode.insertBefore(container, select);
        select.style.display = 'none';
        
        this.dropdown = dropdown;
        this.input = input;
        this.container = container;
        
        this.bindEvents();
    }
    
    bindEvents() {
        this.input.addEventListener('input', (e) => {
            this.search(e.target.value);
        });
        
        document.addEventListener('click', (e) => {
            if (!this.container.contains(e.target)) {
                this.hideDropdown();
            }
        });
    }
    
    search(query) {
        if (!query.trim()) {
            this.hideDropdown();
            return;
        }
        
        // AJAX 搜索
        fetch(this.options.apiUrl + '?q=' + encodeURIComponent(query))
            .then(response => response.json())
            .then(data => {
                this.renderResults(data);
                this.showDropdown();
            });
    }
    
    renderResults(results) {
        let html = '';
        results.forEach(item => {
            html += `<a href="#" class="dropdown-item" data-value="${item.id}">${item.text}</a>`;
        });
        
        this.dropdown.innerHTML = html;
        
        // 绑定点击事件
        this.dropdown.querySelectorAll('.dropdown-item').forEach(item => {
            item.addEventListener('click', (e) => {
                e.preventDefault();
                this.selectItem(item);
            });
        });
    }
    
    selectItem(item) {
        const value = item.dataset.value;
        const text = item.textContent;
        
        this.input.value = text;
        this.element.value = value;
        
        this.hideDropdown();
        this.element.dispatchEvent(new Event('change'));
    }
    
    showDropdown() {
        this.dropdown.style.display = 'block';
    }
    
    hideDropdown() {
        this.dropdown.style.display = 'none';
    }
}
```

---

## 12. 批量操作与数据工具模块

### 12.1 通用批量操作功能

#### 12.1.1 批量操作视图
```python
# tools/views.py
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.views import View
import json

@method_decorator(csrf_exempt, name='dispatch')
class BatchActionView(View):
    def post(self, request):
        try:
            data = json.loads(request.body)
            action = data.get('action')
            ids = data.get('ids', [])
            
            if not ids:
                return JsonResponse({'error': '请选择要操作的记录'}, status=400)
            
            # 验证权限
            if not request.user.has_perm('content.can_batch_action'):
                return JsonResponse({'error': '权限不足'}, status=403)
            
            # 执行批量操作
            if action == 'enable':
                result = self.batch_enable(ids)
            elif action == 'disable':
                result = self.batch_disable(ids)
            elif action == 'delete':
                result = self.batch_delete(ids)
            else:
                return JsonResponse({'error': '不支持的操作'}, status=400)
            
            return JsonResponse({'success': True, 'message': f'成功处理 {result} 条记录'})
            
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
    
    def batch_enable(self, ids):
        from content.models import BaseModel
        return BaseModel.objects.filter(id__in=ids).update(is_active=True)
    
    def batch_disable(self, ids):
        from content.models import BaseModel
        return BaseModel.objects.filter(id__in=ids).update(is_active=False)
    
    def batch_delete(self, ids):
        from content.models import BaseModel
        return BaseModel.objects.filter(id__in=ids).delete()[0]
```

### 12.2 数据导入导出

#### 12.2.1 导出功能
```python
# tools/views.py
import csv
import openpyxl
from django.http import HttpResponse
from django.contrib.contenttypes.models import ContentType

def export_data(request, model_name):
    """导出数据为CSV或Excel"""
    # 获取模型
    try:
        app_label, model_name = model_name.split('.')
        content_type = ContentType.objects.get(app_label=app_label, model=model_name)
        model_class = content_type.model_class()
    except (ContentType.DoesNotExist, ValueError):
        return HttpResponse('模型不存在', status=404)
    
    # 获取查询集
    queryset = model_class.objects.all()
    
    # 应用筛选条件
    if request.GET.get('q'):
        # 简单搜索（可扩展为复杂搜索）
        pass
    
    # 选择导出格式
    format_type = request.GET.get('format', 'csv')
    
    if format_type == 'excel':
        return self.export_excel(queryset, model_class)
    else:
        return self.export_csv(queryset, model_class)

def export_csv(self, queryset, model_class):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{model_class.__name__.lower()}_export.csv"'
    
    writer = csv.writer(response)
    
    # 获取字段
    fields = [f.name for f in model_class._meta.fields if not f.auto_created]
    writer.writerow(fields)
    
    # 写入数据
    for obj in queryset[:10000]:  # 限制数量
        row = []
        for field in fields:
            value = getattr(obj, field, '')
            if hasattr(value, '__str__'):
                value = str(value)
            row.append(value)
        writer.writerow(row)
    
    return response
```

### 12.3 后台任务执行器

#### 12.3.1 任务执行管理命令
```python
# tools/management/commands/run_task.py
from django.core.management.base import BaseCommand
from django.core.cache import cache
import subprocess
import json

class Command(BaseCommand):
    help = '执行后台任务'
    
    def add_arguments(self, parser):
        parser.add_argument('task_name', type=str, help='任务名称')
        parser.add_argument('--args', type=str, help='任务参数 (JSON格式)')
        parser.add_argument('--timeout', type=int, default=300, help='超时时间 (秒)')
    
    def handle(self, *args, **options):
        task_name = options['task_name']
        args_json = options['args']
        timeout = options['timeout']
        
        # 任务注册表
        task_registry = {
            'backup_db': {
                'command': ['python', 'manage.py', 'backup_db'],
                'description': '数据库备份'
            },
            'clean_logs': {
                'command': ['python', 'manage.py', 'clean_logs', '--days=90'],
                'description': '清理旧日志'
            },
            'send_daily_report': {
                'command': ['python', 'manage.py', 'send_daily_report'],
                'description': '发送日报'
            }
        }
        
        if task_name not in task_registry:
            self.stdout.write(self.style.ERROR(f'任务 {task_name} 不存在'))
            return
        
        task_info = task_registry[task_name]
        command = task_info['command']
        
        if args_json:
            try:
                args_dict = json.loads(args_json)
                # 将参数添加到命令
                for key, value in args_dict.items():
                    command.extend([f'--{key}', str(value)])
            except json.JSONDecodeError:
                self.stdout.write(self.style.ERROR('参数格式错误，应为JSON'))
                return
        
        # 执行任务
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            
            if result.returncode == 0:
                self.stdout.write(self.style.SUCCESS(f'任务 "{task_name}" 执行成功'))
                self.stdout.write(result.stdout)
            else:
                self.stdout.write(self.style.ERROR(f'任务 "{task_name}" 执行失败'))
                self.stdout.write(result.stderr)
                
        except subprocess.TimeoutExpired:
            self.stdout.write(self.style.ERROR(f'任务 "{task_name}" 超时'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'执行任务时发生错误: {e}'))
```

---

## 13. 工作流与审批模块

### 13.1 审批流模型设计
```python
# workflow/models.py
from django.db import models
from django.contrib.auth.models import User
from django.urls import reverse

class ApprovalFlow(models.Model):
    """审批流程定义"""
    name = models.CharField(max_length=100, verbose_name='流程名称')
    description = models.TextField(blank=True, verbose_name='描述')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name='创建人')
    
    class Meta:
        verbose_name = '审批流程'
        verbose_name_plural = '审批流程'
    
    def __str__(self):
        return self.name

class ApprovalNode(models.Model):
    """审批节点"""
    flow = models.ForeignKey(ApprovalFlow, on_delete=models.CASCADE, verbose_name='所属流程')
    name = models.CharField(max_length=100, verbose_name='节点名称')
    order = models.PositiveIntegerField(verbose_name='顺序')
    approver_type = models.CharField(max_length=20, choices=[
        ('user', '指定用户'),
        ('role', '角色'),
        ('auto', '自动通过'),
    ], verbose_name='审批人类型')
    approver_id = models.PositiveIntegerField(verbose_name='审批人ID')
    required = models.BooleanField(default=True, verbose_name='是否必需')
    
    class Meta:
        verbose_name = '审批节点'
        verbose_name_plural = '审批节点'
        ordering = ['flow', 'order']
    
    def __str__(self):
        return f'{self.flow.name} - {self.name}'

class ApprovalRecord(models.Model):
    """审批记录"""
    STATUS_CHOICES = [
        ('pending', '待审批'),
        ('approved', '已通过'),
        ('rejected', '已驳回'),
        ('cancelled', '已取消'),
    ]
    
    flow = models.ForeignKey(ApprovalFlow, on_delete=models.PROTECT, verbose_name='审批流程')
    content_type = models.ForeignKey('contenttypes.ContentType', on_delete=models.PROTECT)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    current_node = models.ForeignKey(ApprovalNode, on_delete=models.SET_NULL, null=True, verbose_name='当前节点')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name='发起人')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '审批记录'
        verbose_name_plural = '审批记录'
    
    def __str__(self):
        return f'{self.content_object} - {self.get_status_display()}'

class ApprovalLog(models.Model):
    """审批日志"""
    record = models.ForeignKey(ApprovalRecord, on_delete=models.CASCADE, verbose_name='审批记录')
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name='审批人')
    action = models.CharField(max_length=20, choices=[
        ('approve', '通过'),
        ('reject', '驳回'),
        ('comment', '评论'),
    ], verbose_name='操作')
    comment = models.TextField(blank=True, verbose_name='意见')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='时间')
    
    class Meta:
        verbose_name = '审批日志'
        verbose_name_plural = '审批日志'
    
    def __str__(self):
        return f'{self.record} - {self.get_action_display()}'
```

---

## 14. 定时任务管理模块

### 14.1 Celery + Celery Beat 集成

#### 14.1.1 Celery 配置
```python
# django_project/celery.py
import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')

app = Celery('django_project')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')
```

#### 14.1.2 定时任务定义
```python
# tools/tasks.py
from celery import shared_task
from django.core.mail import send_mail
from django.contrib.auth.models import User
from datetime import datetime, timedelta
from .models import SystemConfig

@shared_task
def send_daily_report():
    """发送日报"""
    # 获取配置
    report_recipients = SystemConfig.get('daily_report_recipients', '').split(',')
    
    subject = f'日报 - {datetime.now().strftime("%Y-%m-%d")}'
    message = f'这是今天的系统日报。\n\n时间: {datetime.now()}'
    
    send_mail(subject, message, 'admin@example.com', report_recipients)

@shared_task
def cleanup_old_logs():
    """清理旧日志"""
    from audit.models import OperationLog
    from datetime import datetime, timedelta
    
    cutoff_date = datetime.now() - timedelta(days=90)
    count = OperationLog.objects.filter(timestamp__lt=cutoff_date).delete()[0]
    print(f'清理了 {count} 条旧日志')

@shared_task
def check_system_health():
    """系统健康检查"""
    # 实现健康检查逻辑
    pass
```

#### 14.1.3 Celery Beat 配置
```python
# django_project/settings.py
CELERY_BEAT_SCHEDULE = {
    'send-daily-report': {
        'task': 'tools.tasks.send_daily_report',
        'schedule': 60 * 60 * 24,  # 每天一次
        'args': (),
    },
    'cleanup-old-logs': {
        'task': 'tools.tasks.cleanup_old_logs',
        'schedule': 60 * 60 * 24 * 7,  # 每周一次
        'args': (),
    },
    'check-system-health': {
        'task': 'tools.tasks.check_system_health',
        'schedule': 60 * 5,  # 每5分钟一次
        'args': (),
    },
}
```

---

## 15. 数据可视化与洞察模块

### 15.1 核心指标卡片设计
```python
# dashboard/metrics.py
from django.contrib.auth.models import User
from django.db.models import Count, Sum, Q
from datetime import datetime, timedelta
from content.models import Article, Product, Order

def get_dashboard_metrics():
    """获取仪表盘核心指标"""
    now = datetime.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    yesterday_start = today_start - timedelta(days=1)
    
    metrics = {
        'total_users': User.objects.count(),
        'today_new_users': User.objects.filter(date_joined__gte=today_start).count(),
        'total_articles': Article.objects.count(),
        'today_new_articles': Article.objects.filter(created_at__gte=today_start).count(),
        'total_products': Product.objects.count(),
        'total_orders': Order.objects.count(),
        'today_orders': Order.objects.filter(created_at__gte=today_start).count(),
        'today_revenue': Order.objects.filter(created_at__gte=today_start).aggregate(Sum('total_amount'))['total_amount__sum'] or 0,
        'active_orders': Order.objects.filter(status='processing').count(),
        'pending_approvals': ApprovalRecord.objects.filter(status='pending').count(),
    }
    
    # 计算增长率
    metrics['users_growth'] = calculate_growth_rate(
        User.objects.filter(date_joined__gte=yesterday_start).count(),
        User.objects.filter(date_joined__gte=today_start).count()
    )
    
    return metrics

def calculate_growth_rate(old_value, new_value):
    """计算增长率"""
    if old_value == 0:
        return 100 if new_value > 0 else 0
    return ((new_value - old_value) / old_value) * 100
```

### 15.2 图表可视化
```javascript
// static/js/charts.js
class DashboardCharts {
    constructor() {
        this.initCharts();
    }
    
    initCharts() {
        // 用户增长图表
        this.createLineChart('user-growth-chart', {
            title: '用户增长趋势',
            labels: ['周一', '周二', '周三', '周四', '周五', '周六', '周日'],
            datasets: [{
                label: '新增用户',
                data: [12, 19, 3, 5, 2, 3, 10],
                borderColor: '#3b82f6',
                backgroundColor: 'rgba(59, 130, 246, 0.1)',
                tension: 0.4
            }]
        });
        
        // 订单状态分布
        this.createPieChart('order-status-chart', {
            title: '订单状态分布',
            labels: ['待处理', '处理中', '已发货', '已送达', '已取消'],
            data: [15, 25, 30, 20, 10],
            colors: ['#ef4444', '#f59e0b', '#10b981', '#3b82f6', '#6366f1']
        });
        
        // 收入趋势
        this.createBarChart('revenue-chart', {
            title: '收入趋势',
            labels: ['1月', '2月', '3月', '4月', '5月', '6月'],
            datasets: [{
                label: '收入',
                data: [12000, 15000, 18000, 22000, 25000, 28000],
                backgroundColor: '#8b5cf6',
                borderColor: '#7c3aed'
            }]
        });
    }
    
    createLineChart(elementId, config) {
        const ctx = document.getElementById(elementId).getContext('2d');
        new Chart(ctx, {
            type: 'line',
            data: {
                labels: config.labels,
                datasets: config.datasets
            },
            options: {
                responsive: true,
                plugins: {
                    legend: { position: 'top' },
                    title: { display: true, text: config.title }
                },
                scales: {
                    y: { beginAtZero: true }
                }
            }
        });
    }
    
    createPieChart(elementId, config) {
        const ctx = document.getElementById(elementId).getContext('2d');
        new Chart(ctx, {
            type: 'pie',
            data: {
                labels: config.labels,
                datasets: [{
                    data: config.data,
                    backgroundColor: config.colors
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: { position: 'right' },
                    title: { display: true, text: config.title }
                }
            }
        });
    }
    
    createBarChart(elementId, config) {
        const ctx = document.getElementById(elementId).getContext('2d');
        new Chart(ctx, {
            type: 'bar',
            data: {
                labels: config.labels,
                datasets: config.datasets
            },
            options: {
                responsive: true,
                plugins: {
                    legend: { position: 'top' },
                    title: { display: true, text: config.title }
                },
                scales: {
                    y: { beginAtZero: true }
                }
            }
        });
    }
}
```

---

## 16. API管理模块

### 16.1 API端点与文档集成
```python
# api/views.py
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth.models import User
from django.db.models import Count
from rest_framework.schemas import SchemaGenerator
from rest_framework_swagger.renderers import OpenAPIRenderer, SwaggerUIRenderer
from rest_framework.decorators import api_view, renderer_classes

@api_view(['GET'])
@renderer_classes([OpenAPIRenderer, SwaggerUIRenderer])
def api_schema(request):
    """API 文档"""
    generator = SchemaGenerator(title='管理后台 API 文档')
    schema = generator.get_schema(request=request)
    return Response(schema)

class APIStatsView(APIView):
    """API 统计信息"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        stats = {
            'total_requests': 12543,
            'successful_requests': 12489,
            'error_requests': 54,
            'average_response_time': 125,
            'top_endpoints': [
                {'endpoint': '/api/users/', 'calls': 3452},
                {'endpoint': '/api/orders/', 'calls': 2891},
                {'endpoint': '/api/articles/', 'calls': 2103},
            ]
        }
        return Response(stats)
```

### 16.2 API密钥管理
```python
# api/models.py
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import uuid

class APIKey(models.Model):
    key = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    name = models.CharField(max_length=100, verbose_name='名称')
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name='所属用户')
    description = models.TextField(blank=True, verbose_name='描述')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    rate_limit = models.PositiveIntegerField(default=1000, verbose_name='请求限制/分钟')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    expires_at = models.DateTimeField(null=True, blank=True, verbose_name='过期时间')
    
    class Meta:
        verbose_name = 'API密钥'
        verbose_name_plural = 'API密钥'
    
    def __str__(self):
        return f'{self.name} - {self.key}'
    
    def is_expired(self):
        if self.expires_at:
            return timezone.now() > self.expires_at
        return False
```

---

## 17. 系统健康与监控模块

### 17.1 系统信息面板
```python
# monitoring/views.py
import platform
import psutil
import django
from django.conf import settings
from django.contrib.auth.models import User
from django.db import connection
from django.views.generic import TemplateView

class SystemInfoView(TemplateView):
    template_name = 'monitoring/system_info.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # 系统信息
        context['system_info'] = {
            'os': platform.system() + ' ' + platform.release(),
            'python_version': platform.python_version(),
            'django_version': django.get_version(),
            'server_time': timezone.now().strftime('%Y-%m-%d %H:%M:%S'),
            'uptime': self.get_uptime(),
        }
        
        # 服务器资源
        context['server_resources'] = {
            'cpu_percent': psutil.cpu_percent(),
            'memory_percent': psutil.virtual_memory().percent,
            'disk_percent': psutil.disk_usage('/').percent,
        }
        
        # 数据库信息
        context['database_info'] = {
            'engine': settings.DATABASES['default']['ENGINE'],
            'name': settings.DATABASES['default']['NAME'],
            'connections': connection.connection and connection.connection.closed == 0,
        }
        
        # 应用统计
        context['app_stats'] = {
            'total_users': User.objects.count(),
            'active_sessions': 12,  # 实际需要从 session 表获取
            'total_requests_today': 12543,
        }
        
        return context
    
    def get_uptime(self):
        boot_time = psutil.boot_time()
        uptime_seconds = time.time() - boot_time
        hours = int(uptime_seconds // 3600)
        minutes = int((uptime_seconds % 3600) // 60)
        return f'{hours}小时{minutes}分钟'
```

### 17.2 健康检查与告警
```python
# monitoring/health_check.py
import requests
import redis
from django.conf import settings
from django.db import connections
from django.core.cache import cache

class HealthChecker:
    @staticmethod
    def check_database():
        """检查数据库连接"""
        try:
            with connections['default'].cursor() as cursor:
                cursor.execute("SELECT 1")
            return True, "数据库连接正常"
        except Exception as e:
            return False, f"数据库连接失败: {e}"
    
    @staticmethod
    def check_cache():
        """检查缓存服务"""
        try:
            cache.set('health_check', 'ok', 10)
            if cache.get('health_check') == 'ok':
                return True, "缓存服务正常"
            return False, "缓存服务异常"
        except Exception as e:
            return False, f"缓存服务错误: {e}"
    
    @staticmethod
    def check_redis():
        """检查Redis"""
        try:
            r = redis.Redis(
                host=settings.CACHES['default']['LOCATION'].split(':')[0],
                port=int(settings.CACHES['default']['LOCATION'].split(':')[1]),
                db=0
            )
            r.ping()
            return True, "Redis 连接正常"
        except Exception as e:
            return False, f"Redis 连接失败: {e}"
    
    @staticmethod
    def check_external_services():
        """检查外部服务"""
        services = [
            ('邮件服务', lambda: requests.get('http://localhost:8000/api/health/mail', timeout=5)),
            ('文件存储', lambda: requests.get('http://localhost:8000/api/health/storage', timeout=5)),
        ]
        
        results = []
        for name, check_func in services:
            try:
                response = check_func()
                results.append((name, True, '正常'))
            except Exception as e:
                results.append((name, False, f'错误: {e}'))
        
        return results
    
    @classmethod
    def run_all_checks(cls):
        """运行所有健康检查"""
        checks = []
        
        # 基础服务检查
        checks.append(('数据库', *cls.check_database()))
        checks.append(('缓存', *cls.check_cache()))
        
        # 外部服务检查
        external_checks = cls.check_external_services()
        checks.extend(external_checks)
        
        return checks
```

---

## 18. 开发里程碑（第三至第八阶段）

| 阶段 | 任务 | 预计时间 |
|------|------|----------|
| 第三阶段 | 通用内容管理 | 8天 |
| 第四阶段 | 批量操作与数据工具 | 6天 |
| 第五阶段 | 工作流与审批 | 6天 |
| 第六阶段 | 定时任务管理 | 4天 |
| 第七阶段 | 数据可视化与洞察 | 6天 |
| 第八阶段 | API管理 + 系统维护 | 6天 |
| **总计** | | **36天** |

---

## 19. 系统架构总结

### 19.1 技术栈
- **后端**: Django 6.0 + DRF + Celery + Redis
- **前端**: React/Vue + Ant Design/Element Plus + ECharts
- **数据库**: SQLite (开发) / MySQL/PostgreSQL (生产)
- **部署**: Gunicorn + Nginx + Docker

### 19.2 安全特性
- RBAC 权限控制
- 操作日志审计
- 敏感操作二次确认
- API 请求频率限制
- 密码加密存储

### 19.3 性能优化
- 配置缓存
- 数据库索引优化
- 异步任务处理
- 分页和懒加载
- CDN 静态资源

> 文档版本: v3.0  
> 最后更新: 2026-03-09  
> 作者: 刘顺