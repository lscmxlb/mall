# 配置修复指南

## 1. Audit模块配置修复

### 问题描述
Audit模块在`INSTALLED_APPS`中已正确配置，但中间件配置需要确保正确的加载顺序。

### 修复步骤

#### 1.1 确认INSTALLED_APPS配置
确保`audit`应用在`INSTALLED_APPS`列表中：

```python
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework.authtoken',
    'users',
    'roles',
    'audit',  # 确保audit在正确位置
    # ... 其他应用
]
```

#### 1.2 修正MIDDLEWARE配置
确保Audit中间件在正确的顺序位置，并添加新的API权限中间件：

```python
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'audit.middleware.LoggingMiddleware',  # Audit中间件位置
    'django_project.middleware.api_permissions.GlobalAPIPermissionMiddleware',  # 新增的API权限中间件
]
```

### 1.3 验证Audit模型迁移
确保Audit模型的数据库迁移已正确执行：

```bash
python manage.py makemigrations audit
python manage.py migrate audit
```

## 2. REST Framework安全配置

### 2.1 默认认证和权限类
确保REST Framework的默认配置包含适当的认证和权限：

```python
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.TokenAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
}
```

### 2.2 API版本控制（可选）
为更好的API管理，建议添加版本控制：

```python
REST_FRAMEWORK.update({
    'DEFAULT_VERSIONING_CLASS': 'rest_framework.versioning.URLPathVersioning',
    'DEFAULT_VERSION': 'v1',
    'ALLOWED_VERSIONS': ['v1', 'v2'],
})
```

## 3. 数据可视化应用配置

### 3.1 应用注册
确保`data_visualization`应用已在`INSTALLED_APPS`中注册：

```python
INSTALLED_APPS = [
    # ... 其他应用
    'data_visualization',
]
```

### 3.2 URL配置
确保在主URL配置中包含数据可视化应用的路由：

```python
# django_project/urls.py
from django.urls import path, include

urlpatterns = [
    # ... 其他路由
    path('api/data-visualization/', include('data_visualization.urls')),
]
```

### 3.3 缓存配置
数据可视化应用使用Django缓存来提高性能，确保缓存配置正确：

```python
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
    }
}

# 配置缓存超时时间
CONFIG_CACHE_TIMEOUT = 3600  # 1小时
```

## 4. 前端安全配置

### 4.1 安全工具函数
前端已实现以下安全工具函数：

- `escapeHtml(str)`: HTML转义防止XSS
- `validateInput(input, options)`: 输入验证
- `sanitizeCsvData(data)`: CSV数据安全处理
- `isSafeUrl(url)`: URL安全验证

### 4.2 组件安全增强
所有可视化组件都已包装在`withSecurityEnhancement`高阶组件中，自动应用输入验证和输出转义。

### 4.3 TypeScript类型安全
确保TypeScript配置启用了严格的类型检查：

```json
// tsconfig.json
{
  "compilerOptions": {
    "strict": true,
    "noImplicitAny": true,
    "strictNullChecks": true,
    "strictFunctionTypes": true,
    "strictBindCallApply": true,
    "strictPropertyInitialization": true,
    "noImplicitThis": true,
    "alwaysStrict": true
  }
}
```

## 5. 部署前检查清单

- [ ] 确认所有中间件按正确顺序加载
- [ ] 验证Audit模块数据库迁移完成
- [ ] 测试API端点的认证和授权
- [ ] 验证数据可视化功能正常工作
- [ ] 运行前端安全测试
- [ ] 检查日志记录是否正常工作
- [ ] 验证缓存机制正常工作

## 6. 回滚方案

如果配置出现问题，可以按以下步骤回滚：

1. 恢复`settings.py`到之前的版本
2. 注释掉新增的中间件行
3. 如果有数据库迁移问题，运行：`python manage.py migrate audit <previous_migration>`
4. 重启Django应用服务器

## 7. 监控和日志

配置完成后，监控以下日志：

- Audit日志：`audit.models.OperationLog`
- API访问日志：通过`GlobalAPIPermissionMiddleware`记录
- 前端错误日志：浏览器控制台和错误报告

确保日志级别设置为INFO或DEBUG以捕获所有安全相关事件。