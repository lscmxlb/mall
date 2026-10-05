# 开发进度（progress.md）

> 多人协作文档：所有开发内容与进度记录于此，每完成一个工作项请补充日期、内容、commit 哈希。
> 产品与架构决策以 `back/docs/SAAS_ARCHITECTURE_BASELINE.md`（当前 v5，决策 D1–D21 + D14 权限定稿）为准，本文档不重复决策内容，只引用编号。
> 目录规范：`back/`=后端、`front/`=H5 商城前端、`admin/`=管理后台；文档一律放 `back/docs/`，测试文档与测试案例放 `back/docs/test/`。

---

## 1. 项目结构与本地运行

```
mall/
├── back/    Django 后端（manage.py、django_project/、35 个 app、测试脚本）
│   ├── docs/      全部文档（含 frontend/ 子目录存前端历史文档）
│   │   └── test/  测试文档与测试案例
│   └── tests/     集成测试代码
├── front/   H5 商城前端（独立 Vite 工程，dev 端口 3301，路由前缀 /h5）
└── admin/   管理后台（独立 Vite 工程，dev 端口 3300）
```

本地运行（macOS 已验证）：

```bash
cd back && .venv/bin/python manage.py migrate && .venv/bin/python manage.py migrate --database=control && .venv/bin/python manage.py runserver 8020
cd admin && npm install && npm run dev   # http://127.0.0.1:3300
cd front && npm install && npm run dev   # http://127.0.0.1:3301/h5
```

- 双库：`db.sqlite3`=租户平面（租户 #1）、`db_control.sqlite3`=控制平面；两条 migrate 都要执行（Django 会在各库记录全量迁移历史，实际建表由 `ControlPlaneRouter` 按平面分流）
- 后端依赖：`back/requirements.txt`（已补全，pip install 后 `manage.py check` 通过）
- 本地超级管理员：admin（本地约定密码，不入库）
- 平台超管：platform_admin（本地约定密码；`manage.py create_platform_admin` 重建；控制台入口 http://127.0.0.1:3300/platform/login）
- 本地测试租户：demo（`db_tenant_demo.sqlite3`/demo.localhost）、acme（`db_tenant_acme.sqlite3`/acme.localhost）、globex（`db_tenant_globex.sqlite3`/globex.localhost，开通向导生成）
- 回归脚本：`back/docs/test/phase0_e2e.sh`（12 组 49 断言，可重复执行；密码经环境变量传入：`PLATFORM_PWD`/`T1_PWD`/`DEMO_PWD`/`ACME_PWD`/`GLOBEX_PWD`，先起后端 8020 后 `bash back/docs/test/phase0_e2e.sh`）；`back/docs/test/phase1_e2e.sh`（10 组 87 断言，租户 #1 商城主链路 + 库存四段语义，测试数据 `P1E2E-` 前缀双清理、双跑幂等；仅需 `T1_PWD`）
- Redis 可选：不启动仅缓存降级，不影响运行
- 前端 /api 请求代理到 127.0.0.1:8020（admin 另代理 /console 控制平面 API）
- 一键启动：`bash scripts/dev.sh`（自动补齐 back/.venv 与前端 node_modules → 双库迁移 → 拉起后端 8020/管理后台 3300/H5 3301，Ctrl+C 统一停止；`BACK_PORT` 可覆写后端端口）
- 环境变量：settings.py 读取 `DJANGO_SECRET_KEY`/`DJANGO_DEBUG`/`DJANGO_ALLOWED_HOSTS`（系统环境变量优先于 `back/.env`，模板见 `back/.env.example`）

## 2. 已完成工作

### 2026-10-04
- **仓库结构整理**（777 个文件 git mv，保留历史）：
  - Django 后端与测试脚本移入 `back/`；
  - 文档归集：`back/docs/` 54 个、`back/docs/test/` 24 个（原根目录 66 个 .md、frontend/*.md、docs/、tests/ 内测试文档）；
  - 原 `frontend/` 拆分：管理后台独立为 `admin/` Vite 工程（端口 3300），H5 客户端独立为 `front/`（端口 3301），两者零互相引用；
  - `.gitignore` 补充 `.venv/`。
  - commit：`fe56a93`、`b45faab`
- **构建验证**：Django check 0 issues；admin/front `vite build` 均通过。
  - 遗留：`tsc` 类型错误 admin 约 800 行、front 45 行（未使用变量、ApiResponse 类型不全等历史问题），与整理无关，未修。

### 2026-10-05
- **依赖补全**：`back/requirements.txt` 增加 Django==6.1.1、djangorestframework、django-cors-headers、redis、psutil（运行时）、pytest、selenium（测试）。commit：`66cc371`
- **本地全链路验证**：migrate 成功；三服务启动；浏览器实测 H5 首页渲染、管理后台登录（admin）与仪表盘加载正常。
- **产品架构决策 D1–D11 拍板**（详见基线文档）：SaaS 双平面、每租户独立库、物料主数据+渠道 listing、外部服务插件层、主域名年费、模块默认全开、会计初始化、渠道多表等。
- **架构基线文档**：v1 `2f4a292`；v2（+D10 会计初始化、+D11 渠道多表）`1652c75`；v3（+D12–D16）`32e2e8e`；v4（+D17–D21：旧订单重建/往来单位/审批策略/编号规则/工程约定）`7063747`；v5（D14 权限体系定稿）见本次 commit。
- **权限体系定稿（D14）**：参照 careld-vision-system 重做细粒度方案——六表模型（部门/角色/菜单/角色菜单/用户角色/角色部门）、permission_key 三段式 `module:resource:action`、按钮级 actions、数据范围四档（self/department/department_below/all）、版本化权限缓存即时生效、查询层统一混入、平台/租户同构非写死 admin。写入基线 §9A.1。
- **A/C/D 组取向拍板**：平台超管后台=admin 内独立路由组；菜单后端驱动；自媒体=抖音/视频号/小红书全做；线下=门店订单无 POS；工程约定见 §5。
- **协作机制**：创建 progress.md；git 凭证迁入 macOS 钥匙串，remote 改纯 https（移除明文 token）。
- **Phase 0 任务清单立项**：10 项（控制平面/域名路由/迁移编排器/模块开关/会计初始化骨架/权限落地/菜单后端驱动/平台超管后台/租户#1 切换/工程化），详见 §4。
- **Phase 0 开工 · 控制平面骨架（任务 1/10）**：新增 `tenants` app——Tenant（状态机 provisioning/active/suspended/archived、db_name）、DomainBinding（主域名=计费单位，域名写入归一化）、Subscription（一条/年）、ModuleRegistry+TenantModule（D7 默认全开，种子 7 模块：商城/自媒体/门店/采购/生产/仓储/财务）；新增 `control` 库别名与 `ControlPlaneRouter`（控制 app↔control 库、业务 app↔租户库、迁移操作按平面分流互斥）；控制模型已注册 Django admin；本地建 dev 租户（code=local、域名 localhost）。验证：check 0 issues、双库迁移成功、router 探针与双库隔离检查通过、服务 8020 正常。`c41c65e`
- **Phase 0 · 域名路由中间件（任务 2/10）**：新增 `tenants/services.py`（`resolve_tenant` 按域名解析 ACTIVE 租户，LocMemCache 60s TTL + False 哨兵；`activate_tenant/reset_tenant_connection` 线程局部重绑 `connections['default'].settings_dict`，不改全局 settings；sqlite 相对路径按 BASE_DIR 解析）与 `tenants/middleware.py`（Host 归一化：小写/去尾点/去端口；未绑定域名回退基础连接并重置，防止线程复用残留他租户库）；中间件挂在 SecurityMiddleware 后、SessionMiddleware 前。本地多域名方案：`localhost/127.0.0.1`→租户 #1（`db.sqlite3`），`demo.localhost`→演示租户（`db_tenant_demo.sqlite3`），测试用 `curl -H 'Host: ...'`。验证：RequestFactory 级（demo.localhost→demo 库探针 True、未绑定→基础库、带端口 Host 解析正常）+ HTTP 级全通过（demo.localhost`demo_probe` 登录 302、同用户 localhost 200 失败、localhost`admin` 302、未知域名 200 无崩溃）。`5fbf111`
- **Phase 0 · 租户生命周期与迁移编排器（任务 3/10）**：`tenants` 新增三个管理命令——`provision_tenant <code>`（幂等开通：建档→建库迁移→建管理员账号→绑域名→置 active，密码缺省随机生成并打印；域名被其他租户占用即报错）、`migrate_all_tenants [--tenant CODE]...`（灰度先单租户后全量；默认排除归档、含停服；单个失败不中断、跑完汇总、重跑即重试、有失败退出码 1）、`tenant_status <code> <status>`（active/suspended/archived 变更 + 路由缓存清除，归档提示数据保留）；`services.py` 增加 `tenant_db` 上下文、`migrate_tenant`、`set_tenant_status`、`provision_tenant`、`invalidate_tenant_cache`，`resolve_tenant` 改为解析任意状态租户（状态判定移交中间件）；中间件对非 active 租户直接返回 503（开通中/停服）/410（归档），修复原实现会把停服租户域名错误回落租户 #1 数据的问题。验证：开通 acme（`db_tenant_acme.sqlite3` + `acme.localhost` + `acme_admin`）→ HTTP 登录 302；demo 停服→503、acme 归档→410、localhost 不受影响、migrate_all 排除归档含停服；恢复后回归 302。已知限制：路由缓存为 LocMemCache（进程内），状态变更后运行中的服务最长 60s 生效（跨进程靠 TTL，后续接 Redis 可即时失效）。`3de0a4a`
- **Phase 0 · 模块注册表运行时开关（任务 4/10）**：新增 `tenants/modules.py` 模块→URL 路径前缀映射（mall=商品/订单/购物车/优惠券/链接/筛选/评价/品牌/售后/展示/互动；store=门店；warehouse=仓储/批次/快递；media=文章/内容；采购/生产/财务待路由落地补映射；未映射路径属平台基础能力不参与开关）；`services.py` 增加 `module_enabled`（无租户覆盖记录时取注册表默认，默认全开）与 `enabled_module_codes`（菜单过滤消费方，任务 7 用）；新增 `ModuleSwitchMiddleware`（挂 TenantRouting 之后：命中模块路径且未开通→403 JSON；开关无缓存、即时生效；未绑定租户不校验）；新增 `tenant_module` 管理命令（列表/开关，列表标注默认或租户覆盖）。验证：acme 关闭 mall+warehouse → `/api/products/`、`/api/warehouse/` 403；`/api/users/`（平台基础）与租户 #1 均不受影响；恢复后回归 200。`f5263cd`
- **Phase 0 · 会计初始化骨架（任务 5/10）**：新增租户平面 `finance` app——AccountingProfile（每租户一条：status not_opened/opened、open_date、taxpayer_type 小规模/一般、currency、costing_method 移动加权/先进先出，TextChoices）、TaxRate（税率表，迁移种子 6 条：小规模 1%/3%、一般 13%/9%/6%/0%）、期初余额三组：OpeningInventoryItem（仓库×商品×SKU×数量×成本）、OpeningReceivablePayable（方向/往来单位名称/金额）、OpeningFundItem（现金/银行 + 账户名称）；建账向导 API（`/api/finance/`，admin only）：会计档案 GET/PATCH（open_date/currency/costing_method 开账后锁定，taxpayer_type 可调）、`POST accounting-profile/open/` 确认开账（校验建账日期）、税率表 GET（按纳税人身份筛选）、期初三组 GET/POST/DELETE（开账后写入一律 400）；模型注册 Django admin；模块映射补 `/api/finance/`→finance（开关即时拦截）。验证：acme 全流程（税率 6/2 条、三类期初录入 201、开账 200、开账后改 currency 与录期初均 400、未登录 401、租户 #1 隔离为独立 not_opened；finance 模块关闭→403、恢复→401）。验证后已重置 acme 为未开账。后续衔接：期初应收应付/资金账户模型 Phase 2 随往来单位与账户体系改 FK，税率商品级覆盖 Phase 2 落地。`2ad1a8b`
- **Phase 0 · 权限体系落地（任务 6/10）**：`roles` app 按 D14 重建为六表——Department（部门树）、Role（role_code/user_type 平台·租户/data_scope 四档）、Menu（parent 树、menu_type 目录·菜单·按钮、三段式 permission_key 唯一、路由/图标/排序/可见）、RoleMenu（actions JSON：节点键前两段展开动作集合）、UserRole（user→`settings.AUTH_USER_MODEL`）、RoleDept；`services.py`：权限键全集/用户键并集（超管=全集）、数据范围多角色取最宽、部门子树、三段式校验，版本化缓存（`rbac:perm_version`，五模型信号 bump → 全用户缓存整体失效、权限不进 JWT、值缓存 TTL 300s）；`require_permission('module:resource:action')` 装饰器统一接口校验（401/403 JSON）；`data_scope.DataScopeQuerySet/Manager` 统一查询混入（`for_user()` 单一执行点，`scope_user_field/scope_dept_field` 按模型声明，无部门字段回退归属人部门；本部门档修复为仅本部门、及以下档含子树）；roles CRUD/菜单授权/用户角色分配 API 全部受权限键保护。AdminProfile 修正：user 由废弃自定义模型改指 `AUTH_USER_MODEL`、department 改 FK `roles.Department`（用户→部门数据权限归属扩展位）。迁移：手写 `roles.0003`（旧'管理员'行转换 tenant_admin、种子最小菜单树 17 节点 + 角色 tenant_admin/staff + 总部部门 + 超管角色绑定）+ `users.0009`；修正 `users.0002` 数据迁移的活模型 import（原实现全新库 migrate 时模型与物理 schema 代差会崩溃）。顺带修复 audit 全局信号缺陷：`serialize_instance` 原样 dump 模型 `__dict__`（含 datetime/Decimal）写 JSONField 失败且把外层 atomic 标脏——凡"删除+重建"型原子接口必 500，已做 JSON-safe 转换。验证：三租户库 `migrate_all_tenants` 通过；shell 断言（种子/权限键/版本号 bump 即时失效/orders 表演示四档数据范围与多角色取最宽）；HTTP E2E 全绿（未登录 401、无权限 403、创建 201、非法编码 400、授权后同会话立即 200、菜单键未授仍 403、删除保护 400/204、审计日志同步落库）。遗留：users.User 废弃模型与 AUTH_USER_MODEL 分裂列入待拍板；平台平面复用本模型（control 库迁移放行 + 平台种子）留任务 8；完整业务菜单树留任务 7。`7d1d901`
- **Phase 0 · 菜单后端驱动（任务 7/10）**：`roles.0004` 完整菜单种子——修复菜单 1 非法两段键（`dashboard:view`→`core:dashboard:view`）；菜单 20 提为顶层（/roles）；21/22/30 置 visible=False（页面未实现，数据保留）；全量业务树 26 个顶层（98 节点，对齐 admin 路由），权限键首段命名空间与 `tenants.MODULE_PATH_PREFIXES` 对齐（模块开关关闭→对应菜单自动从下发树消失），迁移内三段式自检；tenant_admin 授权重建（CRUD 菜单展开实际动作、纯查看菜单不展开，清除种子期垃圾键）。`services.user_menu_tree(user, tenant)`（模块开关∩角色权限：目录随可见子节点存在、hidden 不下发、超管全量）+ `GET /api/roles/menus/mine/`（仅认证，返回菜单树+权限键集合+数据范围）。admin 翻改：Sidebar 由 API 驱动（图标名→antd 映射、localStorage 缓存防闪烁、当前路径祖先目录自动展开，硬编码菜单移除）；新增 `Permission` 按钮级组件与 `hasPermissionKey`（未初始化安全拒绝）；Header 登出补后端 logout + 清权限缓存；Roles.tsx 对齐任务 6 新接口（role_code/role_desc/数据范围/状态/用户数）并接入三按钮权限。修正 antd 图标名（ApartmentOutlined/AccountBookOutlined，三租户库同步）。验证：shell 21 断言（98 菜单全键合法、超管树 64 节点/26 顶层、staff 仅仪表盘、授权即增删、demo 关 mall 后 mall 菜单全消失非 mall 保留）；HTTP E2E 16 断言全绿；浏览器实测（admin 完整菜单树+角色页全按钮；probe 仅 2 菜单项、角色页只读无新建/编辑/删除按钮）；admin `vite build` 通过。遗留：菜单管理/部门管理/会计初始化管理页未实现暂 hidden，页面落地后置 visible。`43c86af`
- **Phase 0 · 平台超管后台（任务 8/10）**：双平面彻底隔离 + 控制台全栈落地。**后端**：新增控制平面 `console` app（`/console/api/` 16 端点），`/console/` 请求由 TenantRoutingMiddleware 切默认连接至控制库；API 权限中间件对该前缀仅认 Token（会话与 X-Session-Key 一律拒绝，登录路径公开）；rbac 复用（roles 六表在 control 库同构迁移，`SHARED_APP_LABELS` 双库放行、运行时跟随默认连接）；平台权限键 `platform:*`（11 键）+ `roles.0003/0004` 加控制库守卫（业务种子不写控制库）；`console.0001` 平台种子：5 顶层菜单（概览/租户/域名/模块/订阅）+ platform_admin 角色（user_type=platform）；`create_platform_admin` 命令。端点：登录（校验超管或 platform 角色，Token 签发）/登出/当前用户/我的菜单、租户列表（q/status 筛选）与开通（复用 provision_tenant：建库→87 迁移→角色种子→管理员→域名绑定→active，返回随机管理员密码于 notes）、状态机（停服/归档/恢复）、模块覆盖列表与开关键、模块注册表、域名绑定（归一化+查重+路由缓存失效）/解绑、订阅列表/创建。**关键修复**：① 控制库重建——历史损坏（roles 迁移已记录但物理表缺失，根因即 mark_for_rollback_on_error 事务污染）：dump 控制注册表→重建迁移→loaddata 恢复 3 租户/4 域名/7 模块；② audit 全局信号在"请求内租户迁移"时写日志失败并污染迁移事务（ContentType 表未建好 + 控制库无审计表 + 未知 `logging` NameError 炸穿迁移）：补 import logging、跳过框架内部模型（sender 模块 `django.` 前缀）与非整型主键（authtoken.Token 字符串键），新增 `suspend_audit()` 线程局部暂停（migrate_tenant 全程 + /console/ 请求全程挂起）；③ `tenant_db`/`control_plane_db` 连接恢复语义改为"恢复进入前配置"——平台请求中默认连接已是控制库，租户迁移后必须切回，否则同请求后续控制查询落错库。**前端（admin `/platform/*`）**：`consoleApi`（独立 token `console_token`、401 统一跳 /platform/login）；PlatformLogin、PlatformLayout（侧边栏由 /console/api/menus/mine/ 后端驱动、图标映射）、PrivateConsoleRoute 守卫；5 页面：概览（统计卡+最近开通）、租户管理（筛选/开通向导+成功弹窗展示账号密码/状态管理/模块配置开关+来源标注）、域名管理（绑定/解绑）、模块注册表、订阅管理；vite 增加 `/console` 代理。验证：shell 断言（连接切换、11 权限键、菜单树、租户 #1 零污染）；HTTP E2E 37 断言全绿（登录 200/401/400/403 语义、跨平面 401×3、globex 开通 201→域名路由 200→租户管理员登录 200、停服 503/归档 410/恢复 200、acme 模块开关 403↔200、域名 201/重复 400/解绑 200、订阅 201、登出 401）；globex 新库 133 表/88 迁移/角色种子/管理员完整；浏览器实测（登录→概览→租户模块配置开关往返→模块/订阅页→登出→守卫重定向全部正常）；admin `vite build` 通过。遗留：控制库无 audit 表——平台操作暂不落审计（随请求挂起），待 audit 双平面化；tsc 历史错误照旧不阻塞构建。`bab1cc6`、`129c051`
- **Phase 0 · 现有库转为租户 #1 + 全链路回归（任务 9/10）**：租户 #1 的注册绑定随骨架落地（任务 1：code=local、`db.sqlite3`、域名 localhost+127.0.0.1），本次补齐全链路回归验证并固化为可重跑脚本 `back/docs/test/phase0_e2e.sh`——12 组 49 断言：控制台登录与异常分支（错误密码 401/空参 400/租户账号 401）、控制台资源列表、跨平面隔离（租户会话→控制台 401、平台 token→租户 API 401、匿名 401、登录公开放行）、租户开通幂等（globex 重跑返回"已存在"且不重置密码）、域名路由与租户管理员登录、生命周期（停服 503/归档 410/恢复 200）、租户 #1 模块开关运行时拦截（关闭 mall→`/api/products/` 403→恢复→200，结束态开通）、域名绑定/重复 400/新域名路由/解绑、订阅创建与列表、租户 #1 核心链路（登录/当前用户/菜单树/角色/商品/订单/审计日志）、多租户登录与跨租户会话隔离（demo/acme 登录 200，租户 #1 会话跨租户 401）、控制台登出后 token 失效 401。密码仅经环境变量传入（PLATFORM_PWD/T1_PWD/DEMO_PWD/ACME_PWD/GLOBEX_PWD），不落库；连续两次运行 49/49 全绿（幂等），结束态核验：四租户 active、mall 模块全开通、域名解绑、`db.sqlite3`/`db_control.sqlite3` integrity_check ok。脚本踩坑修复：初版在 `"$( ... )"` 命令替换内嵌 `\"` 转义引号，macOS bash 3.2 会截断请求体造成假 400（服务端 JSON parse error）——改为请求体先入变量 + `req()` 函数直接发请求并断言，规避嵌套引号。`3c2294f`
- **Phase 0 · 工程化（任务 10/10）**：CI + 环境变量 + 一键启动三件套落地。**CI**：`.github/workflows/ci.yml`（push/PR 触发）——back job（Python 3.14 + pip 缓存：`manage.py check` + `python -m pytest`）与 admin/front job（Node 24 + npm 缓存：`npm ci` + `npx vite build`；tsc 历史错误按 §5 约定不阻塞构建，专项清理后改回 `npm run build`）。**pytest 冒烟**：新增 `back/pytest.ini`（testpaths=tests/smoke，python_files=test_*.py——规避 `tests/data_visualization` 与 `*_test.py` 遗留脚本被误收集）、`back/conftest.py`（注入 back 到 sys.path + `django.setup()`，`python -m pytest` 与裸 `pytest` 均可运行）、`back/tests/smoke/test_smoke.py` 4 项无库断言（Django check 通过、控制平面路由约定——tenants/console→control、业务 app 回落 default、双平面 allow_migrate 矩阵、模块路径映射 mall/finance/未映射、控制台 URL resolve）。**环境变量与 .env**：settings.py 的 SECRET_KEY/DEBUG/ALLOWED_HOSTS 改为读环境变量（保留原开发默认值，本地行为不变），新增 python-dotenv 依赖（可选导入，`back/.env` 存在时自动加载，系统环境变量优先）；模板 `back/.env.example`（三项清单 + 生产提示，真实值不入库）。**一键启动**：`scripts/dev.sh`（缺 .venv/node_modules 自动安装 → 双库 migrate → 并行拉起三服务，子进程 exec 便于信号停止，Ctrl+C 统一退出）。验证：`manage.py check` 0 issues；pytest 4/4；环境变量与 .env 加载实测生效（`DJANGO_DEBUG=false`、ALLOWED_HOSTS 覆盖）；admin/front `vite build` 通过；实跑 `scripts/dev.sh` 起三服务后全链路回归 49/49 全绿（栈由脚本托管）。

- **Phase 1 开工 · 统一编号服务（D20，任务 1/6）**：新增租户平面 `core` app——`NumberRule`（biz_type 唯一/名称/前缀/日期段格式/流水号位数/当前流水号/启用）+ `core.services.next_number(biz_type)` 统一取号（事务内 `select_for_update` 行锁防重，示例 `SO202610050001`、`SKU000001`），业务模块禁止自拼编号；迁移种子两条规则（sale_order、sku）；模型注册 admin；`TIME_ZONE` 由 UTC 调整为 `Asia/Shanghai`（单号日期段与本地业务日对齐；存储仍 UTC，不影响既有数据）。验证：种子/格式/递增/缺失规则与停用规则报错逐项断言通过；串行 50 连号全唯一并复位计数器（sqlite 不支持并发写，行锁语义在 PostgreSQL 生产生效，D21）；`migrate_all_tenants` 四租户库建表与种子齐全、控制库无表（路由分流正确）；check 0 issues、pytest 4/4。回填任务 10 提交哈希（`d4d1512`）；本任务提交：`c92502c`。

- **Phase 1 · 物料主数据 + SKU 粒度（任务 2/6）**：`Product` 转型物料主数据（新增 `material_type` 原材料/半成品/成品，默认成品；移除 SPU 级 price/original_price/stock/sku/inventory_deduct_at）；`GoodsSpecBase` 演进为 `Sku`（档案最小单位：`code` 唯一、缺省自动取号 D20 `SKU000001`、price/original_price/cost/weight/barcode、specs M2M、is_active；移除 inventory 字段）；新增 `products.services.ensure_default_sku`（无规格商品默认 SKU 机制：多规格商品调用报错、重复调用幂等返回既有）与 `Product.min_price` 起价属性；新增 `warehouse.services.available_stock/available_stock_map`（SKU 可用库存 = Σ(quantity−locked_quantity) 活跃仓库汇总，锁定字段 P1-3 接流水时启用）。**API 适配**：商品列表价格筛选/排序改 SKU 口径（Min 聚合 + distinct）、详情输出 price_min/price_max/stock/material_type/skus（同一序列化实例缓存 SKU 与库存映射防重复查询）、创建支持显式 `skus` 数组或 `price` 便捷字段（无规格必须给价，否则 400）；SKU 管理接口（列表带 code/cost/stock、save 支持改价与自动编码，删除 inventory 更新端点）；购物车挂 `CartItem.sku` FK（无规格加购回退默认 SKU，小计按 SKU 价）、订单预览/下单按 SKU 解析与计价（订单号走 D20 `sale_order`，下单扣减默认仓库存并写 GoodsInventoryLog 挂 sku）；收藏/浏览记录价格改 min_price。**迁移**：`products.0007/0008`（0008 内含 RunPython 按旧 Product.price 为存量商品回补默认 SKU 并取号）+ warehouse/cart/finance/orders 四处 FK 改指 Sku + `batch.0004`（清 §3 登记的 Config.group 字段漂移），四租户库 `migrate_all_tenants` 全量应用、控制库无表；旧 GoodsSpecBase 形状测试资产翻新（tests_sku/tests_category_spec/tests_p1/p2/p4/cart/tests/ 遗留 integration），删除 `Sku.inventory` 相关用例与已移除字段用例。**顺带修复**：`content.ContentBase.save` 中文标题 slugify 为空导致第二条中文商品 slug 唯一键冲突（空值回退随机 slug，与 Category/Tag 同款模式对齐）。**验证**：shell 断言 9 项（旧字段移除/material_type/默认 SKU 自动编码/多规格拦截/幂等/序列化新形状/缺价校验/双 SKU 价格区间/min_price/清理）；HTTP E2E 30 断言全绿（登录→建档→详情与 SKU 新形状→加购→备库存→预览→下单（D20 编号 `SO202610050001`、库存 100→98、流水 −2）→改价与新增 SKU 价格区间→清理）；`manage.py test products cart` 模型级 22 项通过（API 用例受租户路由中间件访问控制库限制 DatabaseOperationForbidden——Phase 0 遗留测试设置问题，转 P1-6 统一处理）；check 0 issues、`makemigrations --check` 干净、pytest 4/4。本任务提交：`2972a99`。

- **Phase 1 · 库存流水账 StockMovement（任务 3/6）**：`warehouse` 新增 `StockMovement` 流水账模型，确立"流水=单一事实源、`WarehouseGoods` 数量/锁定=汇总缓存"语义：`biz_type` 九类（期初建账/采购入库/销售锁定/取消释放/销售出库/退货入库/手动调整/调拨入/调拨出）、`quantity`/`locked_quantity` 有符号增量、变动前后数量与锁定四快照、`biz_ref` 来源单据号、`unit_cost`（出库成本留痕，Phase 3 成本归集消费）、`operator`/`remark`；索引 (sku, -created_at)、(biz_type, -created_at)。`warehouse.services.record_movement` 为唯一写入口（事务内 `select_for_update` 行锁 + 五类守卫：零增量/未知 biz_type/库存不足/锁定不足/锁定超在库），`lock_stock`/`unlock_stock` 包装就位（sale_lock/sale_unlock，P1-4 订单锁定-支付出库-取消释放语义消费方）；`available_stock/available_stock_map` 沿用（Σ数量−锁定）。**API**：`POST /api/warehouse/goods/adjust/`（sku_id+warehouse_id+change_quantity 增量调整，缺行 get_or_create 便于备库存）、`GET /api/warehouse/movements/`（sku/product/warehouse/biz_type/biz_ref 筛选 + 分页）、`PUT goods/<pk>/update/` 对 quantity/locked_quantity 直改返回 400（仅允许 min_quantity/location，序列化器加 `StockMovementSerializer`，admin 注册 Warehouse/WarehouseGoods/StockMovement）。**GoodsInventoryLog 全量退役**：模型删除（orders.0011）、订单下单写入切换为 `record_movement(sale_out)`（行为保持扣默认仓，P1-4 改为下单锁定→支付出库）、旧 `/api/orders/inventory-logs/` 路由重指 StockMovement（响应含 biz_type/前后快照，兼容旧 change_type 筛选参数）、旧库存日志测试替换为流水服务测试。**迁移**：`warehouse.0003` + `orders.0011`，四租户库 `migrate_all_tenants` 全量应用（stockmovement 建表、goodsinventorylog 退役核验）。**验证**：shell 8 断言（调整 +100 → 锁定 30 → 释放 10 → 出库 −50 链式快照连续、四类守卫、批次可用库存映射、清理）；HTTP E2E 31 断言全绿（登录→建档默认 SKU→调整 +100（流水 1 条 adjust/after=100）→quantity 直改 400 / min_quantity 200→下单 2 件（流水 2 条 sale_out −2、before 100/after 98、biz_ref=订单号）→旧 inventory-logs 路由同数据→超扣守卫 400→清理）；check 0 issues、`makemigrations --check` 干净、pytest 4/4。本任务提交：`4292f33`。

- **Phase 1 · 订单核心重建（任务 4/6，D17）**：订单域按基线与渠道化模型整体重建。**模型**：新增 `Channel` 注册表（code 唯一：mall/media/store/api/offline，sort_order 排序，is_active 启用开关），`Order.channel` FK（PROTECT）替代 order_source 字符串；`Order.user` 改 SET_NULL（渠道订单可无注册用户）；新增 `MallOrder` 渠道扩展表（收货人/电话/省市区/详址/邮编/账单地址 + `full_address` 拼接），后续新渠道各自扩表不污染主表；`OrderItem` 由 product 口径升级为 SKU 口径（`sku` FK PROTECT、`sku_code`/`specs_snapshot`/`product_image` 下单快照），删除 `OrderDetail` 与 `OrderAddress`（D17：旧数据为测试数据，迁移内 RunPython 清空不做数据迁移）。**服务层**：新增 `orders/services.py` 统一业务入口——`STATUS_TRANSITIONS` 状态机（pending→confirmed→shipped→delivered→refunded / pending→cancelled，`transition_order` 非法流转抛 ValueError 并双写 OrderLog + OrderStatusHistory）、`create_order`（渠道校验 + 商城必填收货信息 + D20 取号 + 优惠券计价 + MallOrder/OrderItem 快照 + 逐项 `sale_lock` 锁定）、`pay_order`（pending 校验 + Payment 落账 + 逐项 `sale_out` 数量与锁定同步扣减 + 流转 confirmed）、`cancel_order`（仅 pending，逐项 `sale_unlock` 释放）、`ship_order`/`complete_order`/`refund_order`、`return_order_stock`（售后退货 `refund_in` 回库）。**库存四段语义全链落地**：下单锁定（locked+）→ 支付出库（quantity− 且 locked−）→ 取消释放（locked−）→ 售后退货回库（quantity+），全部经 `warehouse.services.record_movement` 单一写入口、流水挂订单号 biz_ref。**周边适配**：serializers 全面重写（OrderCreate 兼容旧字符串 address 字段与 receiver 对象、detail 输出 receiver + 兼容 shipping_address、列表带 channel 信息）；views 全面重写（新增 `GET /api/orders/channels/`；confirm/complete/cancel/transition 统一走服务层，非法流转返回 400 + valid_next；退款审批接入 refund_order）；views_p1 旧子路由 `/api/orders/orders/<id>/details/`（OrderItem SKU 快照）与 `/address/`（MallOrder）保持响应形状兼容供 admin/front 过渡；views_pay（微信回调/确认支付）、views_p5（手动标记支付/再次购买/统计）与 views_aftersale（审核→refund_order、确认退货→refund_in+refund_order，修复旧版仅退款订单状态滞留 confirmed 的问题）同步切服务层；admin 重写注册（Channel/MallOrder/OrderItem Inline/流水等）。**迁移**：`orders.0012`（Channel/MallOrder 建模 + 五渠道种子 RunPython + 旧订单清空 + 字段增删）与 `orders.0013`（channel/sku/sku_code 收紧非空），四租户库 `migrate_all_tenants` 全量应用。**测试资产**：tests_p1/p2、tests_aftersale、tests_p5 全部改 Channel 口径并删除已退役模型用例；删除遗留脚本 `seed_test_data.py`、`seed_p3_p4_p5.py`。**验证**：shell 断言 34 项全过（渠道种子与排序/D20 编号 SO 前缀/下单锁定流水/取消释放/支付出库/重复支付与已付取消守卫/发货-完成-退款状态机/MallOrder 全地址/快照字段/非法渠道与缺收货信息 400/清理）；HTTP E2E 59 断言全绿（登录→channels→建档+备库存→下单锁定(locked+2)→PUT 取消释放→再下单支付出库(100→98)→shipped→delivered→return_refund 售后申请-审核-确认退货（refund_in 回补）→订单 refunded→边界 400→清理无残留）；check 0 issues、`makemigrations --check` 干净、pytest 4/4。**注意**：状态流转路由沿用 PUT 约定（admin 已按 PUT 调用），H5 前端 cancel/confirm 现用 POST 与后端不符，P1-5 前端适配时统一（`f604e73`）。

- **Phase 1 · 商城主链路切换（任务 5/6）**：H5 与 admin 全面切新模型口径（sku_id、收货人对象、channel 展示）。**H5（front 7 文件）**：`api/product.ts`/`api/order.ts` 类型与契约切 SKU 与 receiver 对象（下单体 `{items:[{product_id,sku_id,quantity}],receiver:{name,phone,province,city,district,detail},channel_code:'mall',order_type:'product'}`，取消/确认统一 PUT）；`ProductCard` 起价/价格区间展示；`ProductDetail` 多规格 SKU 选择器（加购带 sku_id、库存按 SKU 可用量）；`Checkout` 收货人表单随单提交；`Orders`/`OrderDetail` 增加渠道展示并按 PUT 取消。**admin（14 文件）**：`services/api.ts` productApi 路由修正（create/update/delete 对齐后端，删除不存在的 setProductImagePrimary/deleteProductImage）、`apiClient.ts` 错误提取升级 `data.message||data.error||data.detail`；`ProductForm` 重写（status draft/published/archived、material_type 原料/半成品/成品、has_specs 开关、真实分类/标签选择、价格仅创建且无规格时必填、编辑模式内嵌 SKU 矩阵）；`ProductList` 切 price_min/price_max/stock/material_type_display（移除 SKU 列与搜索）；`ProductDetail` 重写（价格区间/库存/多规格/起购限购 + SKU Tab）；`ProductImageList` 改只读（原文件 ArrowLeftOutlined 未导入为潜在运行时错误，一并修复；后端无素材写路由，上传/设主图待素材模块接入）；`SpecManagement` 重写为商品选择器 + SkuManagement 薄包装；`InventoryLogView` 切 StockMovement 列（商品/SKU 编码/仓库/业务类型/数量变动/锁定变动/变动前后/来源单据/备注）与九类 biz_type 筛选；`WarehouseManagement` 重写为 Tabs（仓库 CRUD + 库存商品：仓库筛选/可用列/逐行调整库存 Modal 走 `/api/warehouse/goods/adjust/`，头部入口跳库存流水）。**后端配套修复（4 处阻断性缺陷）**：`products/views.py` 商品列表原硬过滤 published——staff 改为可见全部状态且支持 `?status=` 筛选（匿名仍仅 published），删除商品捕获 ProtectedError 返回 400 并引导归档（原 500）；`products/serializers.py` 编辑模式放行不带 price（原无规格必填价导致编辑 400）；`content/models.py` ContentBase slug 唯一化循环（重复标题创建原 500 UNIQUE 冲突）。**验证**：admin/front 双 `vite build` 通过（本次编辑文件 tsc 清零）；HTTP E2E 7 组 54 断言全绿（staff/匿名商品状态可见性、建品-建档-SKU 改价 99.90、仓库调整 +20 流水快照、加购/preview 177.0/下单带 receiver、缺 receiver 400、确认-发货-完成流转与取消释放、渠道列表、删除被引用商品 400 后归档清理）；浏览器冒烟：admin 商品列表（物料类型/价格区间/库存列）、商品详情与编辑（SKU 矩阵价格 99.90、自动编码 SKU000022）、仓库管理（Tabs + 调整库存 Modal）、库存流水（九类筛选）、H5 商品详情（¥99.90、库存 18 件、加购/立即购买）。（`ba30f7e`）

- **Phase 1 · 回归与工程收口（任务 6/6）**：测试基建修复 + Phase 1 全量回归。**测试环境修复**：`settings.py` 新增 `TESTING`（manage.py test / pytest 探测）与 `TENANT_ROUTING_ENABLED`，`TenantRoutingMiddleware` 测试环境跳过域名解析（请求直走 default=测试库），根治 API 用例 `DatabaseOperationForbidden: control`（products/cart 曾 38 失败恢复全绿）；删除 `workflow/tests.py` 兼容桩（与 `workflow/tests/` 包同名导致 unittest 发现期 `ImportError`，`manage.py test <app>` 恢复可用）。**顺带修复**：`orders/tests_aftersale` 建用户非法 `name` 关键字改 `first_name`；`orders/views_p5.admin_adjust_integral` 由 `users.models.User`（废弃自定义模型）改 `get_user_model()`——旧模型与 auth.User 分裂导致管理员积分调整接口恒 404 的真实缺陷。**冒烟扩展**：pytest 冒烟 4 → 11 项（D20 编号契约、SKU 粒度契约、流水九类枚举、订单状态机、Channel/MallOrder/OrderItem 结构断言、Phase 1 十条路由解析、测试环境路由开关）。**phase1 E2E 脚本**：新增 `back/docs/test/phase1_e2e.sh`（10 组 87 断言：登录/CSRF → 商品与 SKU（D20 编码、免价格编辑、staff/匿名状态可见性）→ 仓库调整与流水快照 → 购物车(sku_id)/预览/下单锁定 → 确认-发货-完成主链 → 取消释放 → 支付出库与守卫 → 售后 refund_in 回库 → SKU 改价/渠道列表/边界（缺 receiver、非法渠道、删除被引用 400）→ 清理；测试数据以 `P1E2E-` 前缀开始/结束双清理，双跑幂等全绿，密码仅经 `T1_PWD` 环境变量）。**回归结果**：`migrate_all_tenants` 四租户 + 控制库迁移无待应用；`makemigrations --check` 干净、`manage.py check` 0 issues；22 个 app 标签 144 项测试全绿；admin/front 双 `vite build` 通过；CI back job 增加单元/接口回归步骤（显式标签集合，见 ci.yml）。`8560f4b`

- **Phase 2 开工 · 往来单位主数据（D18，任务 1/6）**：新增租户平面 `partners` app——`BusinessPartner`（type 供应商/客户/既供又客默认供应商、code 唯一且缺省自动取号（D20 `partner` 规则前缀 BP+6 位序号）、name/税号/联系人/电话/地址/账期天数默认 30/开户行/银行账号/is_active/备注）；`core.0003` 种子 NumberRule `partner`（BP，无日期段）。**期初应收应付改 FK**：`OpeningReceivablePayable.partner_name` 字符字段替换为 `partner` 外键（`partners.BusinessPartner`、PROTECT），序列化器输出 partner + 只读 partner_name，admin/视图 select_related 适配；`finance.0004` 四步迁移（加可空 FK→按名称回填/缺失建档（历史 NumberRule 生成 BP 编码、方向定类型）→删旧字段→收紧非空）。**API**（`/api/partners/`，权限键三段式 `partners:partner:view/create/update/delete`）：列表（type/is_active/q 名称编码联系人模糊 + 分页）/创建（无编码自动取号）/详情/更新/删除（被期初或业务单据引用时捕获 ProtectedError 返回 400 引导停用）。`tenants/modules.py` 采购模块路径映射补 `/api/partners/`（供应商往来属采购域，D9）。**验证**：四租户库 + 控制库迁移全量应用（现值 0，回填逻辑稳健）；shell 断言（编码 BP000001/BP000002 递增、类型回显、清理）；HTTP E2E `/tmp/p2_1_e2e.sh` 9 组 29 断言全绿（登录/CSRF → 自动取号 BP+6 位 → 三级筛选 → 详情/更新停用 → 删除未引用 204 → 期初应付挂 partner 201 回显 partner_name → 删除被引用 400 含「不能删除」→ 删期初后单位可删 204 → 双端清理，可重复执行）；`manage.py check` 0 issues、`makemigrations --check` 干净。`2884922`

- **Phase 2 · 采购单核心（任务 2/6）**：新增租户平面 `purchase` app——`PurchaseOrder`（D20 取号 `purchase_order` 规则前缀 PO+日期+4 位序号、partner FK PROTECT 限 supplier/both、warehouse FK PROTECT、order_date/expected_date、total_amount、状态机 draft/confirmed/partial_received/received/cancelled、confirmed_at/received_at/cancelled_at 戳）、`PurchaseOrderItem`（SKU×数量×单价、received_quantity 累计收货、order+sku 唯一、amount/unreceived_quantity 属性）、`PurchaseOrderLog`（创建/编辑/确认/收货/取消留痕）；`services.py` 状态机服务层——create（校验供应商类型/停用/空明细/重复 SKU/数量单价、金额计算、默认仓）、update（仅草稿，明细整体替换）、confirm（D19 免审直通，P2-4 挂审批策略入口）、receive（仅 confirmed/partial_received，逐条累计 + 超收守卫，经 `warehouse.services.record_movement` 写 `purchase_in` 流水（unit_cost=采购单价、biz_ref=单号），全收满转 received 否则 partial_received，本层不直改 WarehouseGoods）、cancel（draft/confirmed 且零收货，确认后收货件不可取消）、delete（仅草稿，日志随单级联）；API（`/api/purchase/orders/`，三段式权限键 `purchase:order:view/create/update/delete/confirm/receive/cancel`）：列表（status/partner_id/q 单号供应商筛选+分页）、创建/详情/编辑/删除、confirm（PUT）、receive（POST，body items[{item_id,quantity}]）、cancel（PUT）、logs；`core.0004` 种子采购单号规则；`tenants/modules.py` 采购模块路径补 `/api/purchase/`（关闭模块即 403 拦截）；Django admin 注册（含明细 Inline）。**验证**：四租户库 + 控制库迁移全量应用（purchase 表建齐、控制库无业务表、PO 规则 4 库就位）；shell 服务层 17 项断言（取号格式/金额 79.00/草稿编辑重算/部分收货流水 purchase_in unit_cost 快照/超收拦截/全收满/终态与重复动作守卫/空明细/非供应商/重复 SKU/日志链 created→updated→confirmed→partially_received→received）；HTTP E2E `/tmp/p2_2_e2e.sh` 12 组 66 断言全绿（登录 → 供应商 BP 编码 → 商品默认 SKU → 建单 PO 格式/金额 55.00/明细快照 → 列表三筛选 → 详情/日志 → 草稿编辑 22.00 → 确认+重复确认 400 → 部分收货 2（库存 2、流水 purchase_in×1 数量 2 成本 5.50）→ 超收 400 → 收满（库存 4、received、终态取消/删除 400）→ 第二单确认后取消（重复取消 400、取消单删除 400）→ 第三单草稿删除 204→404 → 边界（空明细 400、客户当供应商 400）→ 双端清理）；双跑幂等全绿；`manage.py check` 0 issues、`makemigrations --check` 干净。`2e9df54`

- **Phase 2 · 应付与付款（任务 3/6，D9 + D22）**：`finance` 新增 `Payable`（应付账款：一采单一应付，partner FK PROTECT、purchase_order OneToOne PROTECT、amount 累计、paid_amount、unpaid/partial/paid 状态、due_date、outstanding 属性、refresh_status）与 `PayablePayment`（付款登记：金额/方式 cash·bank·other/付款日期/经办人/备注）；新增 `finance/services.py`——`accrue_payable`（采购收货事务内计提：首收 D20 取号 `payable` 规则 AP+日期+4 位序号、按供应商账期 `order_date + credit_days` 算到期日，续收累加不重复建单）与 `register_payment`（行锁校验付款不超未付、登记后刷新状态）；`purchase.services.receive_order` 收货成功后按本次收货价值（数量×单价）调用计提，应付随收货两段式增长；API（`/api/finance/payables/`、`/api/finance/payments/`，三段式权限键 `finance:payable:view`/`finance:payable:pay`）：应付列表（status/partner_id/q 筛选+分页）、详情（含付款记录）、付款登记 POST（超付 400）、单笔付款列表、付款流水列表（payable_id/partner_id/method 筛选）；**D22 税率商品级覆盖落地**：`Product.tax_rate` FK（finance.TaxRate，SET_NULL，留空按纳税人身份默认税率，同一 SPU 全部 SKU 同一税率——SKU 级留作后续扩展），商品创建/编辑/详情/列表接受并回显 tax_rate + tax_rate_name；`core.0005` 种子应付单号规则；Django admin 注册 Payable/PayablePayment。**验证**：四租户库 + 控制库迁移全量应用（finance.0005 / products.0009 / core.0005）；shell 服务层 9 项断言（首收计提 AP 单号与账期到期日/续收累加/部分付款状态与未付/超付拦截/付清与付清后拦截/D22 挂税率/零计提守卫）；HTTP E2E `/tmp/p2_3_e2e.sh` 7 组 42 断言全绿（登录 → 供应商账期 30 → 税率表取值挂商品并回显 → 采购收货 5×8.00 自动计提 AP 40.00 unpaid 到期日 order_date+30 → 列表三筛选/详情付款数 0 → 超付 400 → 部分付款 15.00（partial/未付 25.00）→ 付款与流水列表 → 付清（paid/未付 0）→ 付清后再付 400 → 付款 0→400 → 双端清理）；P2-2 E2E 回归重跑 66 断言全绿（应付集成不破坏采购链路，清理先删应付解 PROTECT）；双跑幂等；`manage.py check` 0 issues、`makemigrations --check` 干净。本任务提交哈希待下个任务回填。

## 3. 当前状态（2026-10-05）

- 代码库：结构整理完毕，本地可运行，远程 main 同步；控制平面骨架（`tenants` + `control` 库 + DB 路由）、域名路由中间件（Host→租户解析、按请求切换租户库连接）、租户生命周期（开通/迁移编排/停服归档）、模块注册表运行时开关（路径映射 403 拦截、即时生效）、会计初始化骨架（建账向导/期初余额/税率表）、权限体系（RBAC 六表、三段式权限键、四档数据范围、版本化缓存即时生效）、菜单后端驱动（完整业务树 26 顶层下发、模块开关∩角色权限、按钮级权限组件）、平台超管后台（`/console/api/` 控制平面 API + admin `/platform/*` 控制台：租户开通/状态机/模块覆盖/域名/订阅，双平面 Token 与会话彻底隔离）、租户 #1 全链路回归（12 组 49 断言 E2E 脚本 `back/docs/test/phase0_e2e.sh`，双跑幂等全绿）、工程化（GitHub Actions CI、pytest 冒烟、.env 模板、`scripts/dev.sh` 一键启动）已落地。
- 架构：基线 v7 生效（D1–D23 + D14 权限定稿）；Phase 2 已开工（3/6：往来单位主数据、采购单核心、应付与付款完成，见 §2）；商城小程序（uni-app，D23）已拍板排在 Phase 2 之后；无未拍板阻塞项；Phase 0 已完成（10/10）；Phase 1 已完成（6/6）——统一编号服务（core.NumberRule）、物料主数据 + SKU 粒度（Product.material_type、价格/成本挂 Sku、默认 SKU 机制、商城/订单 SKU 口径计价与扣减）、库存流水账（StockMovement 单一写入口、WarehouseGoods 数量/锁定转缓存禁直改、GoodsInventoryLog 退役）、订单核心重建（Channel 注册表、Order.channel + MallOrder 收货快照、OrderItem 挂 SKU、状态机服务层、库存四段语义 锁定→出库→释放→回库）、商城主链路切换（H5 加购/结算/订单切 sku_id 与 receiver 契约、admin 商品/订单/仓库/流水页新模型适配，配套修复商品状态可见性/编辑免价/删除保护/slug 唯一化四处后端缺陷）、回归与工程收口（测试环境租户路由豁免根治 DatabaseOperationForbidden、pytest 冒烟 11 项、phase1 E2E 脚本 87 断言双跑幂等、22 标签 144 项测试与双前端 build 全绿、CI 增加标签回归）已落地。
- 已知遗留：
  - workflow 遗留审批测试 76 项中 32 项为陈旧断言（旧 401/403 语义与 HTML 响应），未纳入 CI 回归范围，待专项清理；
  - `manage.py test` 裸跑（不带标签）会遍历仓库根目录历史独立脚本，存在导入副作用（建议一律用显式标签集，CI 已按此约定）；
  - admin/front 的 tsc 历史类型错误（不阻塞 vite build，建议专项清理）；
  - `back/setup-django.sh` 为旧结构遗留脚本（引用 django-env/mysite），待重写或删除；
  - 商城侧 merchants/抽佣代码冻结（D8：自营跑通后重定义为租户内可选入驻模式）；
  - admin 商品图片管理后端写路由缺失（ProductImage.image 序列化为 read_only，图片页暂为只读，待素材模块接入）；
  - admin P5 商品筛选页调用的 `/api/products/filtered/` 路由不存在（pre-existing 死页，P5 落地时处理）。
- 挂起决策：多品牌独立主域名计费（归入后期模块租赁）；users.User 废弃自定义模型（认证实际走 auth.User）的收敛方式——删除 vs 启用为 AUTH_USER_MODEL，不阻塞当前开发。（税率商品级覆盖粒度已拍板 D22：挂 Product 级，P2-3 落地。）

## 4. 阶段计划与进度

| Phase | 内容 | 状态 |
|-------|------|------|
| 0 | 控制平面 + 域名路由 + 迁移编排器 + 模块开关 + 会计初始化骨架 + 权限/菜单/平台后台；现有库转为租户 #1（细化见下方清单） | ✅ 完成（10/10） |
| 1 | SKU 粒度落地（物料主数据 material_type）+ 库存流水账 StockMovement + 订单 channel 化 | ✅ 完成（6/6，清单见下方） |
| 2 | 采购模块：供应商往来单位、采购单、应付；税率商品级覆盖粒度在此定 | 进行中（3/6，清单见下方） |
| 小程序 | 商城小程序（uni-app，D23）：`uniapp/` 独立工程、微信小程序主链路、双通道登录、每租户独立小程序 | 未开始（Phase 2 完成后开工） |
| 3 | 生产模块：BOM、生产单、成本归集（计价方法读租户会计配置） | 未开始 |
| 4 | 渠道扩展：租户内入驻模式（D8）、自媒体渠道、多渠道库存分配 | 未开始 |
| 并行 | 外部服务插件层：阿里云短信/OSS、微信支付（服务商子商户）、银盛支付、大鸿签电子签 | 未开始 |

Phase 0 任务清单（10 项，按依赖推进；开工后逐项在 §2 记录）：

1. 控制平面骨架：Tenant/DomainBinding/Subscription/ModuleRegistry 模型 + 控制库 + 双平面 settings/DB 路由 —— ✅ 已完成（§2）
2. 域名路由中间件：Host→租户解析、租户库连接切换、本地开发多域名方案 —— ✅ 已完成（§2）
3. 租户生命周期与迁移编排器：开通建档（建库→migrate→初始化数据）、migrate_all_tenants（灰度/重试）、停用与归档 —— ✅ 已完成（§2）
4. 模块注册表运行时开关：默认全开、API 层开关校验、与菜单过滤联动 —— ✅ 已完成（§2；菜单过滤联动在任务 7 消费 `enabled_module_codes`）
5. 会计初始化骨架（D10）：AccountingProfile + 建账向导 API 与期初余额录入 —— ✅ 已完成（§2）
6. 权限体系落地（D14 定稿）：六表迁移、三段式 permission_key、四档数据范围、版本化缓存、统一查询混入、现有数据迁移与种子 —— ✅ 已完成（§2；平台平面复用 control 库迁移放行与平台种子在任务 8）
7. 菜单后端驱动（D13）：菜单树下发 API（模块开关∩角色权限）+ admin 写死菜单翻改 + 按钮级权限指令 —— ✅ 已完成（§2）
8. 平台超管后台（D12）：/platform/* 路由组 + /console/api/ 前缀 + platform_admin（user_type=platform） —— ✅ 已完成（§2；控制库重建 + 双平面隔离 + 控制台前端全落地）
9. 现有库转为租户 #1：注册绑定、全链路回归验证 —— ✅ 已完成（§2；绑定随任务 1 落地，回归脚本 `back/docs/test/phase0_e2e.sh` 49 断言双跑全绿）
10. 工程化：CI（check+pytest+双前端 build）、.env 模板、本地一键启动脚本 —— ✅ 已完成（§2；GitHub Actions 三 job + pytest 冒烟 4 项 + `back/.env.example` + `scripts/dev.sh` 实跑回归 49/49）

Phase 1 任务清单（6 项，按依赖推进；开工后逐项在 §2 记录）：

1. 统一编号服务（D20）：core app + NumberRule + 事务内取号防重，种子 sale_order/sku 规则 —— ✅ 已完成（§2）
2. 物料主数据 + SKU 粒度：Product.material_type、SPU 级价格/库存下移 SKU、GoodsSpecBase 演进为 Sku（无规格商品默认 SKU 机制）、products API 与期初库存引用适配 —— ✅ 已完成（§2）
3. 库存流水账 StockMovement：流水模型 + record/lock/unlock 服务单一写入口、WarehouseGoods 数量转缓存禁直改、调整与流水 API、替换删除 GoodsInventoryLog —— ✅ 已完成（§2）
4. 订单核心重建（D17）：Channel 注册表 + Order(channel FK) + MallOrder 渠道扩展表 + OrderItem 挂 SKU + 状态机与服务层；支付/售后/快递/日志等周边适配；旧代码整体替换、旧数据删除 —— ✅ 已完成（§2；orders.0012/0013，四租户库已应用，shell 34 断言 + E2E 59 断言全绿）
5. 商城主链路切换：H5 购物车/结算/订单/商品页 + admin 商品/订单/仓库页适配新模型（sku_id 口径、收货人字段、channel 展示） —— ✅ 已完成（§2；双前端 build + E2E 54 断言 + 浏览器冒烟，配套修复后端四处阻断缺陷）
6. 回归与工程收口：migrate_all_tenants 全仓、pytest 冒烟扩展、phase1 E2E 脚本、双前端 build —— ✅ 已完成（§2；144 项标签测试 + 11 项冒烟 + phase1 E2E 87 断言双跑全绿 + 双前端 build；测试环境路由豁免根治 DatabaseOperationForbidden）

Phase 2 任务清单（6 项，按依赖推进；开工后逐项在 §2 记录）：

1. 往来单位主数据（D18）：partners app + BusinessPartner（supplier/customer/both、D20 取号）+ 期初应收应付改 FK —— ✅ 已完成（§2；四租户库 + 控制库迁移应用，shell 断言 + HTTP E2E 29 断言全绿）
2. 采购单核心：purchase app + PurchaseOrder 状态机 + 收货入库（purchase_in 流水） —— ✅ 已完成（§2；服务层 17 断言 + HTTP E2E 66 断言双跑全绿，四租户库迁移应用）
3. 应付与付款（finance）：Payable + 付款登记 + Product 级税率覆盖（D22） —— ✅ 已完成（§2；服务层 9 断言 + HTTP E2E 42 断言双跑全绿，P2-2 回归 66 断言）
4. 审批策略（D19）：ApprovalPolicy 配置表 + 采购单接入 workflow（出厂默认免审）
5. 采购前端（admin）：供应商/采购单/应付页面 + 菜单种子
6. 回归与收口：冒烟扩展、phase2 E2E 脚本、migrate_all_tenants、双前端 build、progress 同步

范围说明：MallListing（基线 §7.2）不随本阶段落地，随 Phase 4 渠道扩展迁移；库存语义统一下单锁定 → 支付出库（sale_out）→ 取消释放 → 售后退货回库（refund_in）；Phase 1 内 API 路径保持 `/api/...` 稳定不迁移（`/api/v1/` 前缀上线前统一切换，D21）。

## 5. 协作约定

- **进度记录**：完成工作项后在 §2 追加（日期+内容+commit），并更新 §3/§4 状态；progress.md 与代码同一 commit 提交。
- **文档位置**：新文档进 `back/docs/`，测试文档进 `back/docs/test/`；架构决策变更需升基线文档版本号并在 §2 记录。
- **平面归属**：新增模型先判断属于控制平面还是租户平面（基线 §9 映射表），租户平面模型禁止写跨租户查询。
- **前端**：admin 与 front 为独立工程，禁止跨工程 import；公共能力各自实现或后续抽包。
- **分支**：多人加入后 feature 分支 + PR（已定）；CI 用 GitHub Actions：push/PR 跑 back 的 `manage.py check` + pytest 冒烟 + `manage.py test` 显式标签集回归（22 个 app 标签，裸跑会误收集历史脚本，一律用标签）、admin/front 的 `vite build`（tsc 历史错误暂只警告不阻塞，专项清理另立任务）。
- **部署**：生产部署拓扑（多库托管、泛域名 DNS、SSL 自动化、迁移编排器运维）上线前讨论；凭证一律环境变量/.env（gitignore），租户级密钥入库加密。

## 6. 变更记录

- 2026-10-05：创建 progress.md，回填 2026-10-04/05 全部已完成内容与 Phase 计划。
- 2026-10-05：更新 A/C/D 组拍板（D12–D16）、基线 v3、CI/分支/部署约定、凭证钥匙串化。
- 2026-10-05：回填基线 v4（`7063747`）；同步基线 v5（D14 权限定稿）；Phase 0 任务清单立项（10 项）。
- 2026-10-05：Phase 0 开工——控制平面骨架（任务 1/10）完成；§1 本地运行增加 control 库迁移步骤。
- 2026-10-05：域名路由中间件（任务 2/10）完成；本地多域名测试夹具（demo 租户 + `demo.localhost` 绑定 + `db_tenant_demo.sqlite3`）。
- 2026-10-05：租户生命周期与迁移编排器（任务 3/10）完成；新增 acme 测试租户（`acme.localhost` + `db_tenant_acme.sqlite3`）；登记 `batch` 迁移缺失遗留。
- 2026-10-05：模块注册表运行时开关（任务 4/10）完成；模块→路径映射就位（采购/生产/财务待路由落地补映射）。
- 2026-10-05：会计初始化骨架（任务 5/10）完成；新增 finance app（租户平面）+ 建账向导 API；migrate_all_tenants 首次随真实模型变更在全租户库演练。
- 2026-10-05：权限体系落地（任务 6/10）完成；roles 重建为 D14 六表（含旧数据转换与种子）；AdminProfile 修正为 AUTH_USER_MODEL + 部门 FK；修复 users.0002 全新库迁移顺序缺陷与 audit 信号 JSON 序列化缺陷。
- 2026-10-05：菜单后端驱动（任务 7/10）完成；全量业务菜单树 26 顶层下发（对齐 admin 路由、与模块开关映射联动）；admin Sidebar 翻改为 API 驱动 + 按钮级 Permission 组件；Roles 页对齐新角色接口。
- 2026-10-05：平台超管后台（任务 8/10）完成；新增 console app（/console/api/ 16 端点）与 admin /platform/* 控制台（5 页面）；控制库重建恢复注册表；修复审计信号污染迁移事务两处深坑并新增 suspend_audit 暂停机制；连接上下文恢复语义改为"恢复进入前配置"。
- 2026-10-05：现有库转为租户 #1（任务 9/10）完成；新增 `back/docs/test/phase0_e2e.sh` 全链路回归（12 组 49 断言，双跑幂等全绿，密码仅走环境变量）；回填任务 8 提交哈希（`bab1cc6`、`129c051`）。
- 2026-10-05：Phase 0 收官——工程化（任务 10/10）完成：GitHub Actions CI（check+pytest+双前端 vite build）、pytest 冒烟套件、环境变量与 `.env` 模板、`scripts/dev.sh` 一键启动；回填任务 9 提交哈希（`3c2294f`）。Phase 0 十项全部完成。
- 2026-10-05：Phase 1 立项（6 项清单，§4）并开工——统一编号服务（任务 1/6）完成：core app + NumberRule + 取号服务；TIME_ZONE 调为 Asia/Shanghai；回填任务 10 提交哈希（`d4d1512`）。
- 2026-10-05：物料主数据 + SKU 粒度（任务 2/6）完成；GoodsSpecBase→Sku（价格/成本下移、D20 自动编码）、无规格默认 SKU 机制、商城/订单/购物车 SKU 口径切换、四租户库迁移与存货商品回补（batch.0004 清历史漂移）；修复中文标题 slug 冲突；回填任务 1 提交哈希（`c92502c`）。
- 2026-10-05：库存流水账（任务 3/6）完成；StockMovement 九类业务流水（前后数量/锁定快照）与 record_movement/lock/unlock 单一写入口（WarehouseGoods 数量/锁定转缓存，API 层禁直改）、调整与流水查询 API、GoodsInventoryLog 全量退役（模型删除/旧路由重指/测试替换）；四租户库迁移；回填任务 2 提交哈希（`2972a99`）。
- 2026-10-05：订单核心重建（任务 4/6）完成；Channel 注册表（五渠道种子）+ Order.channel + MallOrder 收货扩展 + OrderItem 挂 SKU 快照，services 状态机与服务层（create/pay/cancel/ship/complete/refund/return_stock），库存四段语义（sale_lock→sale_out→sale_unlock→refund_in）经 record_movement 全链落地；退款/售后/微信支付/统计周边切换服务层；orders.0012/0013 四租户库应用、旧订单清空；shell 34 断言 + HTTP E2E 59 断言全绿；回填任务 3 提交哈希（`4292f33`）。
- 2026-10-05：商城主链路切换（任务 5/6）完成；H5 商品/购物车/结算/订单与 admin 商品/订单/仓库/流水页全面切 SKU 口径（sku_id 加购、receiver 收货对象、channel 展示、StockMovement 九类筛选、库存调整 Modal）；配套修复商品列表状态可见性、编辑免价格、删除保护、slug 唯一化四处后端缺陷；双前端 build + HTTP E2E 54 断言 + 浏览器冒烟全绿；回填任务 4 提交哈希（`f604e73`）。
- 2026-10-05：回归与工程收口（任务 6/6）完成；测试环境路由豁免（TESTING/TENANT_ROUTING_ENABLED + 中间件跳过租户解析）根治 `DatabaseOperationForbidden: control`、删除 `workflow/tests.py` 同名桩修复 unittest 发现崩溃、顺带修复管理员积分调整接口恒 404（废弃模型分裂）与 aftersale 建用户缺陷；pytest 冒烟 4→11、新增 `back/docs/test/phase1_e2e.sh`（10 组 87 断言双跑幂等）、`migrate_all_tenants` 四租户 + 控制库无待应用、22 标签 144 项测试与双前端 build 全绿、CI back job 增加标签回归步骤；回填任务 5 提交哈希（`ba30f7e`）。Phase 1 六项全部完成。
- 2026-10-05：Phase 2 开工拍板并立项（6 项清单，§4）：税率商品级覆盖挂 Product 级（D22）、采购单出厂默认免审可配（D19 细化），基线升 v6；补充商城小程序需求拍板（D23）：uni-app 独立工程 `uniapp/`、每租户独立小程序（各自 AppID）、登录双通道（微信一键+账密兜底）、微信小程序优先，排在 Phase 2 之后开工，基线升 v7。
- 2026-10-05：往来单位主数据（任务 1/6，D18）完成；新增 `partners` app（BusinessPartner 三类 + D20 取号 BP 规则），期初应收应付 partner_name 字符串改 FK（finance.0004 四步迁移含按名回填），`/api/partners/` CRUD 权限键保护、删除引用保护 400 引导停用；四租户库 + 控制库迁移应用、shell 断言 + HTTP E2E 29 断言全绿；采购模块路径映射补 `/api/partners/`；回填任务 6 提交哈希（`8560f4b`）。
- 2026-10-05：采购单核心（任务 2/6）完成；新增 `purchase` app（PurchaseOrder 五态状态机 + PurchaseOrderItem/PurchaseOrderLog），服务层 create/update/confirm/receive/cancel/delete，收货经 record_movement 写 purchase_in 流水（unit_cost 快照）且不直改库存；`/api/purchase/orders/` 八个端点与三段式权限键、core.0004 采购单号种子（PO+日期+4 位序号）、采购模块路径补 `/api/purchase/`；四租户库 + 控制库迁移应用、服务层 17 断言 + HTTP E2E 66 断言双跑全绿；回填任务 1 提交哈希（`2884922`）。
- 2026-10-05：应付与付款（任务 3/6，D9 + D22）完成；finance 新增 Payable/PayablePayment（一采单一应付、unpaid/partial/paid 状态、按供应商账期算到期日）与 services（accrue_payable 首收取号续收累加、register_payment 行锁超付拦截），采购收货成功后按本次收货价值联动计提；`/api/finance/payables/`（列表/详情/付款/付款流水）与权限键 `finance:payable:view`/`finance:payable:pay`；D22 税率商品级覆盖落地（Product.tax_rate FK，留空按纳税人身份默认）；core.0005 应付单号种子（AP+日期+4 位序号）；四租户库 + 控制库迁移应用、服务层 9 断言 + HTTP E2E 42 断言双跑全绿（P2-2 回归 66 断言）；回填任务 2 提交哈希（`2e9df54`）。
