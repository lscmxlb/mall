# Django 管理后台开发文档

> **产品名称**: 管理后台系统  
> **目标**: 为管理员提供安全、易用的Web界面，用于管理系统中的用户、角色及其权限  
> **后台端口**: 8877  
> **前端端口**: 3377 (预留)

---

## 目录结构
```
django-project/
├── manage.py
├── django_project/          # 项目主目录
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── users/                   # 用户管理应用
│   ├── __init__.py
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   └── serializers.py
├── roles/                   # 角色管理应用
│   ├── __init__.py
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   └── serializers.py
├── api/                     # API 接口
│   ├── __init__.py
│   ├── urls.py
│   └── views.py
├── docs/
│   └── DEVELOPMENT_DOC.md   # 本文件
└── requirements.txt
```

---

## 1. 产品需求拆解

### 1.1 产品概述
- **核心目标**: 安全、易用的Web管理界面
- **目标用户**:
  - 超级管理员 (Admin): 最高权限，创建用户、定义角色、分配权限
  - 普通管理员: 根据角色拥有特定管理权限

### 1.2 功能需求

#### 1.2.1 用户管理模块
| 功能 | 描述 |
|------|------|
| 用户列表 | 分页展示：用户名、姓名、邮箱、所属角色、状态 |
| 新增用户 | 表单创建：基本信息 + 初始角色 |
| 编辑用户 | 修改基本信息和所属角色 |
| 删除用户 | 禁用或删除账号 |
| 重置密码 | 管理员重置用户密码 |

#### 1.2.2 角色管理模块
| 功能 | 描述 |
|------|------|
| 角色列表 | 展示角色 + 权限概览 |
| 新增角色 | 创建角色：命名 + 描述 |
| 编辑角色 | 修改名称/描述 + 分配/取消权限 |
| 删除角色 | 删除未被使用的角色 |

#### 1.2.3 权限管理
- 基于 `django.contrib.auth` 权限系统
- 权限通过"角色"分配（非直接给用户）
- 细粒度控制：模型级别的增删改查权限

#### 1.2.4 登录与认证
- 独立登录页面
- 安全会话管理 + 登出功能
- 动态权限校验

### 1.3 非功能性需求
| 类别 | 要求 |
|------|------|
| 性能 | 主要操作 ≤ 3秒 |
| 安全性 | 密码加密存储、防CSRF/XSS、敏感操作二次确认 |
| 可用性 | 界面清晰、导航直观 |
| 兼容性 | Chrome/Firefox/Safari/Edge |

---

## 2. 开发需求拆解

### 2.1 项目初始化与配置

#### 2.1.1 创建项目
```bash
cd /root/.openclaw/workspace/code/django
source django-env/bin/activate
python -m django startproject django_project .
```

#### 2.1.2 settings.py 配置
```python
# django_project/settings.py
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SECRET_KEY = 'your-secret-key-here'

DEBUG = True

ALLOWED_HOSTS = ['localhost', '127.0.0.1', '0.0.0.0']

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # 自定义应用
    'users',
    'roles',
    'rest_framework',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'django_project.urls'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': os.path.join(BASE_DIR, 'db.sqlite3'),
    }
}

LANGUAGE_CODE = 'zh-hans'
TIME_ZONE = 'Asia/Shanghai'
USE_I18N = True
USE_L10N = True
USE_TZ = True

STATIC_URL = '/static/'

# REST Framework 配置
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.SessionAuthentication',
        'rest_framework.authentication.BasicAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
}
```

### 2.2 用户模型扩展

#### 2.2.1 自定义用户模型（可选）
```python
# users/models.py
from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    name = models.CharField(max_length=100, verbose_name='姓名')
    phone = models.CharField(max_length=20, blank=True, verbose_name='电话号码')
    is_active = models.BooleanField(default=True, verbose_name='是否激活')
    
    class Meta:
        verbose_name = '用户'
        verbose_name_plural = '用户'
    
    def __str__(self):
        return f'{self.username} - {self.name}'
```

### 2.3 后端API开发

#### 2.3.1 模型设计
```python
# roles/models.py
from django.db import models
from django.contrib.auth.models import Group, Permission

class Role(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name='角色名称')
    description = models.TextField(blank=True, verbose_name='描述')
    permissions = models.ManyToManyField(
        Permission, 
        blank=True,
        verbose_name='权限'
    )
    
    class Meta:
        verbose_name = '角色'
        verbose_name_plural = '角色'
    
    def __str__(self):
        return self.name
```

#### 2.3.2 序列化器
```python
# users/serializers.py
from rest_framework import serializers
from .models import User

class UserSerializer(serializers.ModelSerializer):
    role_name = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = ['id', 'username', 'name', 'email', 'role_name', 'is_active']
        read_only_fields = ['id']
    
    def get_role_name(self, obj):
        if hasattr(obj, 'groups') and obj.groups.exists():
            return obj.groups.first().name
        return '无角色'
```

#### 2.3.3 视图
```python
# users/views.py
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import User
from .serializers import UserSerializer

@api_view(['GET'])
def user_list(request):
    """获取用户列表"""
    users = User.objects.all()
    serializer = UserSerializer(users, many=True)
    return Response(serializer.data)

@api_view(['POST'])
def user_create(request):
    """创建用户"""
    serializer = UserSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
```

#### 2.3.4 URL路由
```python
# api/urls.py
from django.urls import path, include
from . import views

urlpatterns = [
    path('users/', include('users.urls')),
    path('roles/', include('roles.urls')),
]
```

### 2.4 前端页面开发

#### 2.4.1 技术栈建议
- **框架**: React + Ant Design 或 Vue + Element Plus
- **状态管理**: Redux 或 Pinia
- **HTTP客户端**: Axios
- **构建工具**: Vite

#### 2.4.2 页面结构
```
frontend/
├── public/
├── src/
│   ├── assets/
│   ├── components/
│   │   ├── layout/
│   │   │   ├── Sidebar.vue
│   │   │   └── Header.vue
│   │   ├── auth/
│   │   │   └── Login.vue
│   │   └── management/
│   │       ├── UserList.vue
│   │       ├── UserForm.vue
│   │       ├── RoleList.vue
│   │       └── RoleForm.vue
│   ├── views/
│   │   ├── Login.vue
│   │   ├── Dashboard.vue
│   │   ├── Users.vue
│   │   └── Roles.vue
│   ├── router/index.js
│   ├── store/index.js
│   └── main.js
├── package.json
└── vite.config.js
```

### 2.5 测试与部署

#### 2.5.1 单元测试示例
```python
# users/tests/test_views.py
from django.test import TestCase
from django.contrib.auth.models import User
from rest_framework.test import APIClient

class UserAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser(
            username='admin', password='test123', email='admin@example.com'
        )
    
    def test_user_list_unauthenticated(self):
        response = self.client.get('/api/users/')
        self.assertEqual(response.status_code, 401)
    
    def test_user_list_authenticated(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.get('/api/users/')
        self.assertEqual(response.status_code, 200)
```

#### 2.5.2 部署配置
```bash
# 启动命令（后台服务端口8877）
python manage.py runserver 0.0.0.0:8877

# 或使用 gunicorn（生产环境）
gunicorn django_project.wsgi:application --bind 0.0.0.0:8877 --workers 3
```

---

## 3. 开发里程碑

| 阶段 | 任务 | 预计时间 |
|------|------|----------|
1 | 项目初始化 + 基础配置 | 1天 |
2 | 用户管理模块开发 | 2天 |
3 | 角色管理模块开发 | 2天 |
4 | 权限系统集成 | 1天 |
5 | 前端基础框架搭建 | 2天 |
6 | 用户/角色页面开发 | 3天 |
7 | API联调 + 测试 | 2天 |
8 | 文档完善 + 部署准备 | 1天 |

**总预估**: 12天

---

## 5. 微信支付接入

### 5.1 架构概述

微信支付采用"后端统一下单 + 前端调起支付 + 异步回调确认"的模式：

```
前端 OrderDetail.tsx
  │ 点击"去支付"，调用 POST /api/orders/<id>/pay/
  ▼
后端 order_pay (orders/views.py)
  │ 检测 payment_method=wechat
  │ 调用 WechatPayService.jsapi_prepay(order)
  │   → 配置不全/DEBUG: 返回模拟 pay_params
  │   → 配置齐全: 调用微信 JSAPI 统一下单 API
  │ 返回 pay_params (appId, timeStamp, nonceStr, package, signType, paySign)
  ▼
前端根据环境调起支付:
  - 微信内浏览器: WeixinJSBridge.invoke('getBrandWCPayRequest', pay_params)
  - 外部浏览器: 跳转微信 H5 支付链接 (mweb_url)
  ▼
支付完成 → 前端调用 POST /api/orders/<id>/pay/confirm/ 确认
  ▼
后端更新 Payment.status='success' + Order.status='confirmed'
  （微信异步回调 POST /api/orders/wechat/notify/ 时也执行相同更新）
```

### 5.2 配置项

在 SystemConfig 后台页面（`/system/configs`）的"支付配置" Tab 中配置：

| Config key | 说明 | 获取方式 |
|---|---|---|
| `wechat_app_id` | 微信公众号/小程序 AppID | 微信公众平台 → 基本配置 |
| `wechat_mch_id` | 商户号 | 微信商户平台 → 账户中心 |
| `wechat_api_v3_key` | APIv3 密钥（32位字符串） | 商户平台 → 账户安全 → APIv3 密钥 |
| `wechat_serial_no` | 商户证书序列号 | 商户平台 → 账户安全 → API 证书 |
| `wechat_private_key` | 商户私钥 PEM 文本内容 | 下载 API 证书后获取（apiclient_key.pem） |
| `wechat_notify_url` | 微信支付回调地址 | 公网可达的 URL，如 `https://yourdomain.com/api/orders/wechat/notify/` |

### 5.3 开发模式

当上述配置**不全**或 Django 处于 `DEBUG=True` 模式时，自动进入开发模式：
- `jsapi_prepay()` 返回模拟的 `pay_params`（含 `wx_mock_appid` 和 `prepay_id=wx_mock_prepay_xxx`）
- 前端可正常调起支付流程（微信内 WeixinJSBridge 会收到模拟参数）
- 前端调用 `/pay/confirm/` 确认支付完成，订单状态正常更新
- **不需要真实的微信商户配置即可测试完整支付流程**

### 5.4 生产模式

当 6 个配置项**全部齐全**且 `DEBUG=False` 时，自动切换为真实调用：
- 使用 `wechatpayv3` SDK 调用微信统一下单 API
- 真实的 prepay_id 和签名
- 微信回调通知自动验证签名并更新订单

### 5.5 文件清单

| 文件 | 说明 |
|------|------|
| `orders/wechat_pay.py` | 微信支付 Service 层（WechatPayService 类） |
| `orders/views_pay.py` | 支付回调通知视图 + 前端确认支付视图 |
| `orders/urls_pay.py` | 支付 URL 路由 |
| `orders/views.py` | `order_pay` 视图（已接入微信支付） |
| `frontend/src/client-h5/pages/OrderDetail.tsx` | 订单详情页支付交互 |
| `frontend/src/client-h5/api/order.ts` | 支付相关 API 调用（pay, confirmPay） |

### 5.6 启动命令

```bash
# 后端
cd /home/liu/django_project/django
source django-env/bin/activate
python manage.py runserver 127.0.0.1:8020

# 前端
cd /home/liu/django_project/django/frontend
npm run dev
# 访问 http://localhost:3300/h5/login
```

### 5.7 依赖

```
wechatpayv3>=2.0.2
```

已写入 `requirements.txt`。

---

## 6. 注意事项

1. **安全性**: 所有敏感操作必须添加二次确认
2. **权限校验**: 后端必须进行权限验证，前端仅做UI控制
3. **错误处理**: 统一的错误响应格式
4. **日志记录**: 关键操作需记录日志
5. **性能优化**: 使用分页、缓存等技术

> 文档版本: v2.0  
> 最后更新: 2026-06-14  
> 作者: 刘顺  
> 更新记录: v2.0 - 新增微信支付接入章节（第5节）