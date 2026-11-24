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
    'regions',
    'water',
    'water_delivery',
    'water_split',
    'stored_card',
    'distribution',
    'water_orders',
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
    'procurement',
    'sales',
    # Phase 3 apps
    'production',
    # M4-2 项目 + 工时费用
    'project',
    # M4-3 资产 + 折旧
    'asset',
    # M4-5 打印引擎与归档
    'print_engine',
    # M4-6 CRM
    'crm',
    # M4-7 HR 人力薪资
    'hr',
    # M4-8 请求工单与 SLA
    'request',
    # M4-9 绩效与 SLA
    'performance',
    # M4-10 知识库
    'knowledge',
    # M4-11 竞价拍卖
    'auction',
    # M4-13 告警规则与通知（租户平面）
    'alerting',
    # M4-14 数据导入导出
    'impexp',
    # M5-3 移动 ERP 基座
    'mobile_erp',
    # 插件层（控制平面，D25）
    'service_plugins',
    # M0 基础设施（D26 统一单据框架 / D30 Celery 调度）
    'common_doc',
    'scheduling',
    # M1 财务会计（Compiere 复刻，spec §5）
    'accounting',
    # M3 采购销售单据链（Compiere 复刻，spec §7）
    'pricing',
    # M6-1 大宗供应链交易 T1（BULK_TRADE_SPEC）
    'trade',
    # P4 遗留数据迁移与对账
    'legacy_migration',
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
] + [
    origin.strip()
    for origin in os.environ.get('CSRF_TRUSTED_ORIGINS', '').split(',')
    if origin.strip()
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

# 测试环境（manage.py test / pytest）关闭域名路由中间件的租户解析：
# 测试请求走 default（测试库即租户 #1），避免查询控制库触发 DatabaseOperationForbidden。
TESTING = 'test' in sys.argv or 'PYTEST_VERSION' in os.environ
TENANT_ROUTING_ENABLED = not TESTING

# 竞价拍卖模块开关：关闭后所有拍卖写操作（场次/拍品/出价/结标）拒绝执行，
# 历史数据仍可查询。默认开启，部署侧通过 AUCTION_ENABLED=false 关闭。
AUCTION_ENABLED = os.environ.get(
    'AUCTION_ENABLED', 'true').strip().lower() in ('1', 'true', 'yes', 'on')

# M6-2 地磅设备回调共享令牌：设备/中间件通过 X-Weigh-Token 请求头提交磅单。
# 留空表示只允许已登录且具备 trade:weigh:manage 的账号调用。
TRADE_WEIGH_CALLBACK_TOKEN = os.environ.get(
    'TRADE_WEIGH_CALLBACK_TOKEN', '').strip()

# M6-6 地磅模拟联调入口：默认跟随 DEBUG；显式设置环境变量可覆盖。
# 关闭后 `weighbridge/simulate/` 直接 403，健康检查仍可只读查看适配器注册情况。
TRADE_WEIGH_SIMULATOR_ENABLED = (
    os.environ.get('TRADE_WEIGH_SIMULATOR_ENABLED', '').strip().lower()
    in ('1', 'true', 'yes', 'on')
    if 'TRADE_WEIGH_SIMULATOR_ENABLED' in os.environ else DEBUG
)

# 外部服务确定性 mock 开关（微信支付预下单 / 小程序 code2session / 短信验证码）。
# 历史实现把这三处 mock 直接挂在 DEBUG 上，dev 测试机因此只能保持 DEBUG=True，
# 结果任意 500 都把 traceback、代码路径和 settings 变量表暴露到公网（BUG-007）。
# 现在拆出独立开关：默认仍跟随 DEBUG/TESTING（行为不变），部署侧可以
# DJANGO_DEBUG=false + MOCK_EXTERNAL_SERVICES=true，既关掉调试页又保留演示 mock。
_MOCK_ENV = os.environ.get('MOCK_EXTERNAL_SERVICES', '').strip().lower()
MOCK_EXTERNAL_SERVICES = (
    _MOCK_ENV in ('1', 'true', 'yes', 'on') if _MOCK_ENV else (DEBUG or TESTING)
)

# Database（双平面，D29：生产 PostgreSQL，SQLite 仅保留单测临时库）
#  default = 租户平面（当前租户库，后续由域名路由中间件按请求切换）
#  control = 控制平面库（租户/域名/订阅/模块注册表，仅 tenants app 使用）
#  DB_ENGINE=postgresql|sqlite3；单测默认 sqlite3，CI 的 PG 全量回归设 TEST_DB_ENGINE=postgresql。
DB_ENGINE = os.environ.get('DB_ENGINE', 'postgresql').strip().lower()
if TESTING:
    DB_ENGINE = os.environ.get('TEST_DB_ENGINE', 'sqlite3').strip().lower()

PG_CONNECT_TIMEOUT = int(os.environ.get('POSTGRES_CONNECT_TIMEOUT', '10'))
# CREATE DATABASE 不能在事务内执行，需连到维护库并 autocommit。
PG_MAINTENANCE_DB = os.environ.get('POSTGRES_MAINTENANCE_DB', 'postgres')


def _postgres_config(name):
    return {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': name,
        'USER': os.environ.get('POSTGRES_USER', 'mall'),
        'PASSWORD': os.environ.get('POSTGRES_PASSWORD', ''),
        'HOST': os.environ.get('POSTGRES_HOST', '127.0.0.1'),
        'PORT': os.environ.get('POSTGRES_PORT', '5432'),
        'CONN_MAX_AGE': int(os.environ.get('POSTGRES_CONN_MAX_AGE', '60')),
        'OPTIONS': {'connect_timeout': PG_CONNECT_TIMEOUT},
    }


def _sqlite_config(filename):
    return {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / filename,
    }


if DB_ENGINE == 'postgresql':
    DATABASES = {
        'default': _postgres_config(os.environ.get('POSTGRES_DB', 'mall_dev')),
        'control': _postgres_config(os.environ.get('POSTGRES_CONTROL_DB', 'mall_control')),
    }
elif DB_ENGINE == 'sqlite3':
    DATABASES = {
        'default': _sqlite_config(os.environ.get('SQLITE_DB_NAME', 'db.sqlite3')),
        'control': _sqlite_config(os.environ.get('SQLITE_CONTROL_DB_NAME', 'db_control.sqlite3')),
    }
else:
    raise ValueError(f'不支持的 DB_ENGINE：{DB_ENGINE}（可选 postgresql / sqlite3）')

CONTROL_DB_ALIAS = 'control'
TENANT_DB_ALIAS = 'default'
TENANT_HOST_CACHE_TTL = 60  # 域名→租户路由缓存秒数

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

# 旧 crmeb 密码为无盐 32 位 MD5，保留校验能力并在登录成功后自动升级为 PBKDF2
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher',
    'django.contrib.auth.hashers.Argon2PasswordHasher',
    'django.contrib.auth.hashers.BCryptSHA256PasswordHasher',
    'django.contrib.auth.hashers.ScryptPasswordHasher',
    'authentication.hashers.UnsaltedMD5PasswordHasher',
    'authentication.hashers.LegacyBcryptPasswordHasher',
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Shanghai'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATIC_ROOT = Path(os.environ.get('STATIC_ROOT', BASE_DIR / 'staticfiles'))

# Media files (本地存储降级：OSS 插件未启用时上传落盘到 BASE_DIR/media)
MEDIA_URL = '/media/'
MEDIA_ROOT = Path(os.environ.get('MEDIA_ROOT', BASE_DIR / 'media'))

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

# data_visualization 的 Redis 缓存（CacheService 读这四个），容器里宿主名是 redis 不是 localhost
REDIS_HOST = os.environ.get('REDIS_HOST', 'localhost')
REDIS_PORT = int(os.environ.get('REDIS_PORT', 6379))
REDIS_DB = int(os.environ.get('REDIS_DB', 0))
REDIS_PASSWORD = os.environ.get('REDIS_PASSWORD') or None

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

# Celery（D30）：broker/backend 走 Redis；单测默认 eager，免 Redis 即可验证任务逻辑。
CELERY_BROKER_URL = os.environ.get('CELERY_BROKER_URL', 'redis://127.0.0.1:6379/0')
CELERY_RESULT_BACKEND = os.environ.get('CELERY_RESULT_BACKEND', 'redis://127.0.0.1:6379/1')
CELERY_TASK_ALWAYS_EAGER = TESTING or os.environ.get('CELERY_TASK_ALWAYS_EAGER', '').strip().lower() in ('1', 'true', 'yes', 'on')
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_TIMEZONE = TIME_ZONE
CELERY_ENABLE_UTC = True
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_TRACK_STARTED = True
CELERY_WORKER_HIJACK_ROOT_LOGGER = False
# 租户上下文由 TenantTask 显式激活/复位，禁止 worker 复用连接串到别的租户库
CELERY_WORKER_MAX_TASKS_PER_CHILD = int(os.environ.get('CELERY_WORKER_MAX_TASKS_PER_CHILD', '200'))
