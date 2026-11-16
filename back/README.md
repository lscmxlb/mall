# back/ — Django 后端

Django 6.1.1 单体，47 个一方 app，双平面多租户。对外只有一套 HTTP 接口：租户业务走 `/api/**`，平台控制台走 `/console/api/**`。

## 一、双平面与租户识别

| 平面 | DB alias | 存什么 | 迁移 |
| --- | --- | --- | --- |
| 租户平面 | `default` | 每个租户的业务数据（商品/订单/库存/总账…），按 `tenant_id` 隔离 | `python manage.py migrate` |
| 控制平面 | `control` | 租户注册表、域名绑定、模块开关、订阅、平台管理员 | `python manage.py migrate --database=control` |

请求进来先由 `tenants.middleware.TenantRoutingMiddleware` 按 Host 反查 `DomainBinding` 确定租户，再由 `ModuleSwitchMiddleware` 判断该租户的模块是否开通；权限由 `django_project.middleware.api_permissions.GlobalAPIPermissionMiddleware` 统一兜底，支持 `Authorization: Token`、`sessionid` cookie、`X-Session-Key` 三路鉴权。

新租户要跑全套初始化：`python manage.py migrate_all_tenants`；开户用 `python manage.py provision_tenant`，模块开关用 `tenant_module`，租户启停用 `tenant_status`，平台超管用 `python manage.py create_platform_admin`。

## 二、app 分组

商城域：`products` `cart` `orders` `merchants` `settlement` `reviews` `coupon` `brand` `express` `marketing` `listings` `pricing`。
ERP 域（Compiere 复刻）：`core` `common_doc`（统一单据框架 D26）`accounting`（总账/凭证/科目/明细账）`finance` `purchase` `procurement` `sales` `production` `project` `warehouse` `partners` `pricing`。
平台域：`tenants` `console` `roles` `service_plugins`（外部服务插件层 D25）。
支撑域：`users` `authentication` `content` `articles` `display` `interaction` `store` `diy` `form` `appnav` `link` `screening` `batch` `tools` `api_management` `data_visualization` `audit` `notifications` `scheduling`（Celery 定时任务 D30）`workflow`。

## 三、本地运行

```bash
python3.14 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate && python manage.py migrate --database=control
python manage.py migrate_all_tenants
python manage.py runserver 8020
```

`DB_ENGINE` 默认 `postgresql`；本地没有 PG/Redis 时，在 `back/.env` 里写 `DB_ENGINE=sqlite3` + `CELERY_TASK_ALWAYS_EAGER=true` 即可回退到双 SQLite 文件库、任务同步执行。**本地故意不设 `SECRET_KEY`**：插件配置里的密文 Fernet 密钥由它派生，换 key 会让库里已加密的租户/平台凭证全部失效。

主要环境变量：`DB_ENGINE` `POSTGRES_*` `SQLITE_*` `TEST_DB_ENGINE` `REDIS_*` `CELERY_*` `DJANGO_DEBUG` `MOCK_EXTERNAL_SERVICES` `DJANGO_ALLOWED_HOSTS` `CSRF_TRUSTED_ORIGINS` `STATIC_ROOT` `MEDIA_ROOT`。

## 四、外部依赖的 mock 开关

微信支付预下单、小程序 `code2session`、短信验证码回显、以及旧调试支付通道，原本都硬挂在 `settings.DEBUG` 上，导致 dev 机为了保留 mock 只能开着调试页（任意 500 把 traceback 和 settings 变量表暴露到公网）。现在拆成独立开关：

```python
MOCK_EXTERNAL_SERVICES = env 有值按 env，否则 (DEBUG or TESTING)
```

线上/预发可以 `DJANGO_DEBUG=false` + `MOCK_EXTERNAL_SERVICES=true`，既止住信息泄露又保留演示链路；两者都为 false 时四条通道逐项拒绝。回归锁在 `authentication/tests_mock_switch.py`。

## 五、测试

```bash
python -m pytest                                   # 冒烟
python manage.py test accounting users data_visualization   # 按 app
bash docs/test/m1_accounting_e2e.sh                # 总账端到端
```

CI 用的显式标签集见仓库根 [README.md](../README.md) 第四节；`workflow` 的遗留陈旧用例未纳入（在 `c443638` 就有 30 failures + 2 errors，属既有债务，不是新引入）。注意 `--parallel` 在 Python 3.14 上会 `TypeError: cannot pickle 'traceback' object`，请串行。

`back/test_proper_auth.py` 是仓库根历史遗留脚本（依赖未安装的 `bs4`），裸跑自动发现会把它 import 进来报错，因此测试一律用显式标签集。

## 六、文档

全部项目文档在 [docs/](docs/)：架构决策基线 `SAAS_ARCHITECTURE_BASELINE.md`、Compiere 复刻口径 `COMPIERE_PARITY_SPEC.md`、进度 `progress.md`；测试资产在 [docs/test/](test/)，其中 [docs/test/dev_mall_202611/](test/dev_mall_202611/) 是本轮 dev 整站测试的报告与用例，[docs/test/demo/](test/demo/) 是演示链路手册、缺陷台账、接口快照、截图与重放脚本。
