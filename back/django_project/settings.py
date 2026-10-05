from pathlib import Path
import os
import sys

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# 本地 .env（可选；缺失时使用开发默认值）。环境变量优先于 .env。
try:
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / '.env')
except ImportError:
    pass

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY',
    'django-insecure-7x8y9z0a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6q7r8s9t0u',
)

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.environ.get('DJANGO_DEBUG', 'true').strip().lower() in ('1', 'true', 'yes', 'on')

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get('DJANGO_ALLOWED_HOSTS', '*').split(',')
    if host.strip()
]



# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'corsheaders',
    'rest_framework',
    'rest_framework.authtoken',
    'tenants',
    'users',
    'roles',
    'audit',
    'content',
    'articles',
    'products',
    'orders',
    'batch',
    'workflow',
    'tools',
    'api_management',
    'data_visualization',
    'merchants',
    'settlement',
    'reviews',
    'authentication',
    'cart',
    'brand',
    'warehouse',
    'express',
    'notifications',
    'display',
    'interaction',
    'store',
    # P3 apps
    'diy',
    'form',
    'plugins',
    'appnav',
    'storage',
    # P4 apps
    'coupon',
    'link',
    'screening',
    # Phase 4 渠道扩展
    'listings',
    # Phase 0 apps
    'finance',
    'console',
    # Phase 1 apps
    'core',
    # Phase 2 apps
    'partners',
    'purchase',
    # Phase 3 apps
    'production',
    # 插件层（控制平面，D25）
    'service_plugins',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'tenants.middleware.TenantRoutingMiddleware',
    'tenants.middleware.ModuleSwitchMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'audit.middleware.LoggingMiddleware',
    'django_project.middleware.api_permissions.GlobalAPIPermissionMiddleware',
    'django_project.middleware.security.SecurityMiddleware',
    'django_project.middleware.security.InputValidationMiddleware',
]

# Allow Vite dev server origins for CSRF (3300 admin / 3301 H5 / 3302 uniapp H5)
CSRF_TRUSTED_ORIGINS = [
    'http://localhost:3300', 'http://127.0.0.1:3300',
    'http://localhost:3301', 'http://127.0.0.1:3301',
    'http://localhost:3302', 'http://127.0.0.1:3302',
]

ROOT_URLCONF = 'django_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'django_project.wsgi.application'

# Database（双平面）
#  default = 租户平面（当前租户库，后续由域名路由中间件按请求切换）
#  control = 控制平面库（租户/域名/订阅/模块注册表，仅 tenants app 使用）
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    },
    'control': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db_control.sqlite3',
    },
}
CONTROL_DB_ALIAS = 'control'
TENANT_DB_ALIAS = 'default'
TENANT_HOST_CACHE_TTL = 60  # 域名→租户路由缓存秒数

# 测试环境（manage.py test / pytest）关闭域名路由中间件的租户解析：
# 测试请求走 default（测试库即租户 #1），避免查询控制库触发 DatabaseOperationForbidden。
TESTING = 'test' in sys.argv or 'PYTEST_VERSION' in os.environ
TENANT_ROUTING_ENABLED = not TESTING

DATABASE_ROUTERS = ['django_project.db_routers.ControlPlaneRouter']

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Shanghai'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = 'static/'

# Media files (本地存储降级：OSS 插件未启用时上传落盘到 BASE_DIR/media)
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# REST Framework settings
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

# Session configuration
SESSION_ENGINE = 'django.contrib.sessions.backends.signed_cookies'
SESSION_COOKIE_AGE = 3600  # 1 hour
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
SESSION_SAVE_EVERY_REQUEST = True

# Cache configuration
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
    }
}

# SMS configuration
# 设置为 True 使用阿里云短信服务，False 时开发模式打印验证码到控制台
SMS_USE_ALIYUN = True

# Configuration cache timeout
CONFIG_CACHE_TIMEOUT = 3600

# Disable CSP in DEBUG mode to avoid conflicts with Vite dev server
if DEBUG:
    SECURITY_CSP_ENABLED = False
    # Disable COOP header in dev mode - causes Firefox fetch issues
    SECURE_CROSS_ORIGIN_OPENER_POLICY = None

# CORS configuration for H5 client development
CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOWED_ORIGINS = [
    'http://localhost:3300',
    'http://127.0.0.1:3300',
]