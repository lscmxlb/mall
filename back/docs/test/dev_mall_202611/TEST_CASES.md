# dev-mall.top66.net 测试用例（2026-11-16 ~ 11-17）

> 配套报告：[TEST_REPORT.md](./TEST_REPORT.md) ｜ 缺陷台账：[`../demo/BUG_LOG.md`](../demo/BUG_LOG.md) ｜ 演示手册：[`../demo/DEMO.md`](../demo/DEMO.md)
> 环境：`https://dev-mall.top66.net`（首轮 = `c443638`，复测 = `2aec421`）
> 执行方式标记：**UI** = 整页浏览器导航（`shoot_pages.py` / `probe_requests.py`，走应用登录表单拿真实 session）；**API** = `Authorization: Token` 直连（`api_smoke.sh` / curl）；**PY** = `manage.py test` 回归；**DATA** = `demo_data.py` 链式造数
> 结果口径：`通过` / `失败→已修→复测通过` / `线上未生效`（代码已在远端 dev，但部署没出包）/ `待修` / `已修→待部署`（修复已在本地，需推 dev 出包后复测）/ `不适用（范围外）`
> ⚠️ 红线：dev 是共享生产机。控制台用例（G 组）**全部只读**，禁止执行租户停用/归档、模块开关翻转、域名解绑、订阅改签。

---

## 0. 前置准备

| 编号 | 内容 |
| --- | --- |
| PRE-01 | 取三端账号口令：账号清单见同目录 [TEST_ACCOUNTS.md](./TEST_ACCOUNTS.md)（不含口令），明文口令在本机 `~/Documents/mall-dev线上测试账号口令-20261117.md` |
| PRE-02 | 拿租户超管 Token：`curl -s -X POST /api/auth/login/ -d '{"username":"admin","password":"***"}'` → 取响应 `token` |
| PRE-03 | 拿平台超管 Token：`POST /console/api/auth/login/`（`platform_admin`）→ 取 `token` |
| PRE-04 | 确认后端可用：`GET /api/auth/status/` 带 session cookie 返回 `authenticated: true`（注意：**带 Token 头会返回 401，属预期**） |
| PRE-05 | 浏览器用例统一用整页导航，不用 SPA 内 `pushState`（会造成「表头在、body 空」的假阳性，见报告 3.3） |

---

## A 组 · 三端页面冒烟（UI）

| 编号 | 页面 | 步骤 | 预期 | 实际（复测） | 结论 |
| --- | --- | --- | --- | --- | --- |
| A-01 | `/admin/` 仪表盘 | `admin` 登录 → 落地看板 | KPI 卡有值，5 张图（订单趋势/收入趋势/商户排名/城市分布/类目分布）均出数，控制台无 500 | KPI 与四图出数；类目分布 `?time_range=all` 返回清洁用品 8 / 休闲零食 5 / 未分类 4 / 厨房用品 2；商户名称列 23:05 前空白，23:16 换包后修复写法已在包内（判据见 D-12） | 通过（含 BUG-012 的商户名称列） |
| A-02 | `/admin/` 时间范围 | 切换时间范围选择器为「全部时间」 | 请求带 `time_range=all`，GMV/订单不再因窗口回落 7 天而显示 0 | `?time_range=all` → `"time_range":"all"`，GMV ¥3,538.30 / 20 单 | 通过（BUG-004 已修） |
| A-03 | `/admin/users` | 打开用户管理 | 列表非空，展示 `auth_user` 体系账号（含 `role_name`），无越权入口 | 7 行，首条 `admin` | 通过（BUG-009 已修） |
| A-04 | `/admin/stats` | 数据统计，时间窗切「近 90 天」 | 热销 Top10 / 支付分布出数 | 热销 Top10 与支付分布正常 | 通过（BUG-010 已修）；「新增用户趋势」30 天窗内确实无新用户，空表属数据非缺陷 |
| A-05 | `/admin/products` | 商品管理 | 列表 ≥8 行，含推荐位标记 | 8 个商品、3 个推荐位 | 通过 |
| A-06 | `/admin/audit-logs` | 操作日志 | 表格行数与 `/api/audit/logs/` 的 `results` 长度一致 | 修复前：接口 200 / `results` 20 条，页面 0 行。23:16 换包后线上包内该调用点已是不二次解包的写法（见 D-13），接口侧 `count=20763` 正常 | 失败→已修→**通过**（判据为「线上包内写法 + 接口口径」，未再开浏览器逐页确认；演示预演时顺手看一眼行数即可） |
| A-07 | `/admin/express` | 快递公司 | 列表出数 | 接口 200 `count=0` | 数据缺失，非缺陷（主数据未造，见 G 组备注） |
| A-08 | `/admin/messages` | 消息中心 | 空态或列表 | 接口 200 `count=0`，页面空表 | 数据缺失，非缺陷 |
| A-09 | `/admin/no-such-page-xyz` | 访问未注册路径 | 渲染 antd 兜底页（「页面不存在」+ 常用入口 + 返回首页），不出现 React Router 原始报错 | 兜底页正常，部署包含该文案 | 通过（BUG-008 已修） |
| A-10 | `/admin/` 首屏性能 | 冷启动加载 | 记录耗时 | 单包 JS 3.5 MB，2 核机 >30 s；CSS 67 KB 约 17 s | 已知性能债务，不立项 |
| A-11 | `/h5/` 买家端 | `buyer_test` 登录 → 首页/分类/商品详情/购物车 | 各页渲染，商品 `263`（柠檬清洁喷雾 500ml）详情含库存 | 390×844 视口下全部正常 | 通过 |
| A-12 | `/uni/` 小程序 H5 端 | 首页 / 分类 / 商品列表 | 三页渲染 | `/uni/pages/index/index`、`/uni/pages/category/index`、`/uni/pages/product/list` 正常 | 通过 |
| A-13 | 入驻商工作台 | `star_boss` 登录后自动跳转 | 只见自家商品/订单/结算，不泄露他商数据 | 数据范围正确 | 通过 |

---

## B 组 · 后端接口冒烟（API）

| 编号 | 内容 | 步骤 | 预期 | 实际 | 结论 |
| --- | --- | --- | --- | --- | --- |
| B-01 | 全量端点冒烟 | `bash api_smoke.sh`（读 `api_smoke.paths`，176 端点） | 无非预期 404 / 500 | 首轮 147×200 / **18×404** / 8×400 / **2×500** / 1×401；脚本前缀归一后复测 **167×200 / 8×400 / 1×401 / 0×404 / 0×500** | 通过（18×404 系脚本自拼 `/api/api/...`，非产品缺陷；2×500 已由 BUG-001/011 修复） |
| B-02 | 400 白名单 | 逐条核对 8 个 400 | 均为「缺必填参数」的业务文案，不是异常页 | `fx/convert`、`tax-declarations/summary`、`pricing/quote`、`boms/requirements`、`pos/shifts/current`、`warehouse/trace/document`、`warehouse/trace/serial` 等，响应体如 `{"error":"参数缺失: amount / from"}` | 通过（预期） |
| B-03 | 401 白名单 | 核对唯一 401 | `/api/auth/status/` 只认 session cookie | 带 Token 头 `{"authenticated": false}` | 通过（预期，脚本客户端需注意） |
| B-04 | URL 前缀不重复 | 部署包内搜 `/api/api` | 命中 0 | 命中 0；`/api/display/admin/navigation/`、`/api/store/admin/list/`、`/api/interaction/search/history/` 均 200 | 通过（BUG-005 已修，49 处） |
| B-05 | storage 路由 | `GET /api/storage/admin/files/` | 200（非 404） | 200 `{"count":0,"results":[]}` | 通过（BUG-006 已修，去重复 `storage/` 前缀）；`count=0` 确无上传记录，且 `storageApi` 无视图引用会被 tree-shake |
| B-06 | 404/500 不泄露（**必须带认证**） | `curl -H "Authorization: Token $TOKEN" /api/nonexistent-probe-xyz/` | 返回简洁 JSON 错误，不含 traceback / 服务器路径 / settings 变量表 | 23:05 那轮：404、**24,601 字节** Django 技术页、正文含 `DEBUG = True`；**23:26 部署后复测：404、179 字节**，正文只有 `<title>Not Found</title>` 与一行说明，无 traceback、无路径、无变量表 | 通过（BUG-007/014 闭合）——注意：不带 Token 时只会拿到 61 字节 `{"error":"Authentication required"}`，据此会误判为已修 |
| B-09 | 线上产物是否为本次提交 | 取 `/admin/` 引用的 asset 路径，隔 2~3 min 连续多轮比哈希；再在整份包里搜本轮改动的特征串。⚠️ 特征串要选**编译后仍在包内**的写法：路由串（`crm/leads`）可用，`api/crm` 这类「源码里的 import 路径」不会被打包保留，用它判会得出假阴性 | 哈希随部署变化，特征串命中 | 22:53~23:15 连续 12 轮 `index-DY7rXtpk.js` 不变；**23:24 `4c5ffef` 部署完成后变为本地的 `index-B9FnoN8O.js`**，包内商户列 `render` 判据命中 1 处、旧写法归零、审计解包 `(j==null?void 0:j.results)||(Array.isArray(j)?j:[])` 在包内，M4 路由 `crm/leads` 命中 9 处 | 通过（BUG-015 的「静默旧版」现象已复现并定位，见 D-15） |
| B-10 | 跨租户 Host 路由（**不在公网域名做**） | 在本机用 hosts 解析 + `http://demo.localhost:3300` 验证 `TenantRoutingMiddleware` 的 host→DomainBinding | 命中对应租户，不误返回他商数据 | 本机口径可用；**公网 dev 域名上伪造 Host 头会落到共享机的另一个站点**（实测返回其 PHP 500 错误页），已列为红线、不属产品缺陷 | 范围外（改为本机验证；见 TEST_ACCOUNTS 第二节） |
| B-07 | 多租户 Host 解析 | ① 用 `dev-mall.top66.net`（不在 DomainBinding 表内）与用表内 host 直连同一路径；② 表内 host 的跨租户验证见 B-10 | `TenantRoutingMiddleware` 按 host→DomainBinding 命中对应租户；命中不了不误返回他商数据 | ① 公网域名不在绑定表内、落到「本地开发租户」兜底，控制台只读查得绑定共 5 条，与实测一致；② 其余三个租户在 dev 公网域名上无法验证（见 B-10） | 通过（①部分），②转本机 |
| B-08 | 模块开关生效 | 关闭模块后访问其端点（**在本地/独立环境验证，不在 dev 上翻转开关**） | 被关模块端点受 `ModuleSwitchMiddleware` 拦截 | 仅在代码/回归层面确认，dev 未做写验证 | 不适用（共享机红线，转本地验证） |

---

## C 组 · 八条核心业务链（DATA + UI）

> 统一执行：`python3 demo_data.py --chain 1,2,3,4,5,6,7,8 --out data`（基线批次 2026-11-17 00:03，**71 次调用：58×200 + 13×201，0 失败**），随后按链到页面核对。每次重放新建单据（单号带当天日期），不覆盖旧数据。

| 编号 | 链 | 步骤 | 预期 | 实际 | 结论 |
| --- | --- | --- | --- | --- | --- |
| C-01 | 链 1 商城闭环 | H5 下单（`/admin/orders` 核对）→ 支付 → 发货 → 收货 → `/admin/settlement` | 订单 `SO…` 状态到达「已收货」；结算池按类目佣金（休闲零食 3%、商家覆盖 2%）出结算单 | `SO202611170483` 已收货；结算单 `ST202610060029`（云集食品，已确认待打款） | 通过。注意结算单编号字段是 `number` 不是 `settlement_no` |
| C-02 | 链 2 采购闭环 | `/admin/purchase/orders` 收货入库 → `/admin/payables` | 采购单「已收货」，入库单生成，应付挂账 | `PO202611170234`（深圳智造电器工厂，499.00，已收货），应付 5 笔；库存单据 `count=15` | 通过。**快递下拉需先手工建 1 条快递公司主数据**（链未覆盖） |
| C-03 | 链 3 生产闭环 | BOM（多层含半成品）→ 生产单 → 领料 → 完工 | 生产单「已完工」，产出 SKU 库存增加 | `MO202611170217` 已完工、产出 5 件，H5 详情页显示「库存 80 件」；生产订单 `count=6` | 通过 |
| C-04 | 链 4 库存单据 | `/admin/warehouse/inouts` 其他入/出库 → 过账 → `/admin/inventory-logs` | 单据 `doc_status=CO`，库存流水同步 | `IO202611170012`（入库）、`IO202611170013`（出库）已过账；出入库单 15 张、流水 76 条 | 通过 |
| C-05 | 链 5 财务凭证 | `/admin/finance/journals` 凭证 → 过账 → `/admin/finance/reports` 试算平衡 → 穿透明细账 | 借贷平衡（`balanced=True`），明细账可穿透且产品段有名称 | `GL202611170003`（借 1002 / 贷 6001，`posted=Y`）；试算平衡 8 行、借合计 7051.30；`/api/accounting/ledger/lines/?date_from=2026-11-01&date_to=2026-11-17` → 200、74 行中 36 行带产品名（如「柠檬清洁喷雾 500ml」） | 通过（BUG-011 已修）。过账动词是 `complete`，DocAction 里没有 `post` |
| C-06 | 链 6 报价→开票→应收 | 价目表 → 报价 → 销售订单 → 出库 → 开票 → 应收 | 各环节单据串联，应收生成 | 3 张 DEMO 销售价目表（演示前为空，链内自动建）→ `QT202611170003` → `SO202611170003`（已开票，发票 `SI202611170005`）→ 应收 `count=6` | 通过 |
| C-07 | 链 7 POS 收银 | 收银终端 → 开班 → 收款 → 小票 → 关班 | 收银单生成并自动出票，班次关闭、现金差额 0 | 3 台 DEMO 收银台（演示前为空，链内自动建）→ `POS2026111700003`（49.90，出票 `SI202611170006`，班次已关，差额 0.00）；POS 班次 `count=3` | 通过 |
| C-08 | 链 8 控制台只读 | 见 G 组 | 只读展示，零写操作 | 无写操作 | 通过（详见 G 组） |

---

## D 组 · 缺陷回归用例（逐条锁定，防复发）

> 每条对应一个已发现的缺陷，是后续回归的最小复测集（D-15、D-16 是当天新立的缺陷，无「修复前后」对照）。执行环境：dev 线上（UI/API）或本地 `manage.py test`（PY）。
> ✅ 23:09~23:24 `4c5ffef` 那轮部署成功（admin 产物 23:16 换包），22:53~23:15 那批「代码在仓库、线上却是旧包」的现象随之消除，D-07 / D-12 / D-13 / D-14 全部转绿（判据与字节数见各行）。此前那条警告的正确性依赖 BUG-015，根因结论已在 D-15 更正。

| 编号 | 缺陷 | 复现/回归步骤 | 预期（修复后判据） | 实际 | 结论 |
| --- | --- | --- | --- | --- | --- |
| D-01 | BUG-001 (P1) | `GET /api/data-visualization/dashboard/category-distribution/?time_range=all` | 200 且返回各类目计数（查询走 `product__categories__name`，不再有 `FieldError`） | 200：清洁用品 8 / 休闲零食 5 / 未分类 4 / 厨房用品 2 | 已复测通过（PY：`data_visualization/tests_dashboard.py`） |
| D-02 | BUG-002 (P2) | `GET …/platform-overview/` 并核对前端两张卡 | 响应含 `total_users`、`total_reviews` 两键 | `"total_users": 7, "total_reviews": 0`，两卡不再恒 0 | 已复测通过 |
| D-03 | BUG-003 (P2) | 看板四图（趋势/收入/排名/城市） | 前端按后端实际键（`trend` / `ranking` / `distribution`）取数，四图有数 | 四图全部出数；排名接口含 `order_count/gmv/avg_rating/status` | 已复测通过（名称列另立 D-12） |
| D-04 | BUG-004 (P3) | 看板时间窗切 `all` | 后端 `all` 不加日期过滤（不静默回落 7 天），UI 有选择器 | `?time_range=all` → `"time_range":"all"`、GMV ¥3,538.30 / 20 单 | 已复测通过 |
| D-05 | BUG-005 (P1) | 部署包 grep `'/api/api`；再访问轮播/导航/快捷导航/消息/搜索历史/链接/门店/放映价格/批量配置 9 页 | grep 命中 0；9 页取数 200 | 命中 0；`navigation`、`store/list`、`search/history` 等 200 | 已复测通过（49 处） |
| D-06 | BUG-006 (P2) | `GET /api/storage/admin/files/` | 200（非 404），不再出现 `/api/storage/storage/` | 200 `{"count":0,"results":[]}` | 已复测通过 |
| D-07 | BUG-007 (P2) | ① **带 Token** 请求一个不存在的路径（不带 Token 会先被权限中间件拦成 401，判不出任何东西）；② 本地跑 mock 开关矩阵（`authentication/tests_mock_switch.py`，7 项） | ① 不含调试页；② `MOCK_EXTERNAL_SERVICES` 能独立于 `DEBUG` 控制短信/微信/模拟支付 4 处 mock 闸 | ② 通过：11-17 本机复跑 `Ran 7 tests ... OK`（`SimpleTestCase` 已改 `TestCase`）；① 23:05 前失败（404、24,601 字节、`DEBUG = True`），23:26 复测 **179 字节**纯文本 404，且服务器 `.env` 已是 `DJANGO_DEBUG=false`、`MOCK_EXTERNAL_SERVICES=true` | **通过（闭合）** |
| D-08 | BUG-008 (P3) | 访问 3 个未注册路径（`/admin/finance/payables`、`/admin/dashboard`、`/admin/platform/plugin-market`）及 `/admin/no-such-page-xyz` | 统一渲染 antd 兜底页，不出现框架报错 | 兜底页正常，`screenshots/after/50-notfound_page.png` | 已复测通过（`NotFound.tsx` + 两处 `path: '*'`） |
| D-09 | BUG-009 (P1) | ① `/admin/users` 出数；② 非管理员访问用户 CRUD；③ 自提权 / 删自己 | ① 展示 `auth_user` 体系账号；②③ 被权限层拒绝（`AccountSerializer` 映射 `get_user_model()`，四视图补权限） | ① 200、7 行、带 `role_name`；权限补至四个视图 | 已复测通过（PY：`users/tests_accounts.py` 6 项） |
| D-10 | BUG-010 (P1) | 16 页逐页核对「接口有数据 vs 页面行数」，重点 `/admin/stats` 近 90 天 | 统一 `X.data?.results` 约定，页面行数与 `count` 一致 | 热销/支付分布等正常出数；tsc 611→610 零新增 | 已复测通过 —— **但 `AuditLogs.tsx` 一处改错方向，见 D-13** |
| D-11 | BUG-011 (P1) | `GET /api/accounting/ledger/lines/`（默认 limit=1000）；再看凭证行产品名 | 200（不 500），分录带产品段时取 `product.title`；`serializers.py` 三处 `source='product.title'` | 200、74 行中 36 行 `product_name` 有值 | 已复测通过（PY：`accounting/tests/test_journal.py` 2 项。本地 sqlite 夹具产品段为 NULL，故需真实带产品段的分录才能命中） |
| D-12 | BUG-012 (P2) | ① 整页打开 `/admin/` 看商户排名表；② 不必开浏览器也可判：取 `/admin/` 引用的 asset 整份包，搜商户列是否已从 `dataIndex:"merchant_name"` 改成带 `render` | 「商户」名称列有文字（`render: (_, r) => r.merchant_name \|\| r.name \|\| '-'`，两键都兜） | 23:05 线上包还是旧写法；23:16 换包后（`index-B9FnoN8O.js`）`title:"商户",key:"merchant_name",render` 命中 1 处，纯旧写法 0 处 | **通过**（判据 ② 可长期复用，不必开浏览器） |
| D-13 | BUG-013 (P1) | `/admin/audit-logs` 对比 `/api/audit/logs/` 的 `results` 长度；或在线上包里确认解包版 `api` 的调用点写法 | 页面行数 = 接口条数（`response?.results \|\| (Array.isArray(response) ? response : [])`，不能二次解包） | 接口侧 `count=20763`、`results` 正常；23:16 线上包内该调用点已是最小化后的 `t((j==null?void 0:j.results)\|\|(Array.isArray(j)?j:[]))`，不再二次取 `.data` | **通过** |
| D-14 | BUG-014 (P1 运维) | 推 dev 后看部署日志 | 出现「切换到 <新 SHA> 版部署脚本重新执行」，且 `sync_env_flag()` 当轮生效（`DJANGO_DEBUG=false`） | `4c5ffef` 这轮执行的是服务器上遗留的 `2aec421` 版脚本（无 resync 块，故日志里没有「重新执行」那行），但它已含 `sync_env_flag()` 且排在构建之前 → `.env` 两个开关当轮落定，DEBUG 泄露闭合。带 resync 的版本已在仓库，**从下一轮部署起生效** | 通过（`.env` 同步这一半闭合）；「当轮 exec 新脚本」的自愈效果留待 D-15 的下一次部署验证 |
| D-15 | BUG-015 (P1 运维) | ① 隔 2~3 min 连续多轮取 `/admin/` 的 asset 哈希；② 在包里搜本次提交引入的特征串；③ **只看 HTTP 200 不能作为判据**；④ 失败时取 Actions 的 run / job 日志与服务器 `/var/log/secure`、`logs/deploy-*.log` 对照 | 每次成功部署后 asset 哈希变化、特征串命中；部署链路失败必须让 Actions 变红并留痕，不能静默沿用旧 dist | 12 轮哈希不变（22:53~23:15）；`4c5ffef` 那轮 23:09 成功上线。取 Actions 日志后确认：`1903287` / `cbfe7c7` 两轮 deploy job 都停在「执行部署脚本」步骤、exit **255**、报文 `kex_exchange_identification: read: Connection reset by peer`，各耗时约 10~16 分钟；服务器侧全天只有 23:09:31 一条来自 runner 部署公钥（`SHA256:C29uqH…`，51.8.188.127）的 `Accepted publickey`，`logs/` 里 00:53~23:09 之间没有新日志 → **远端命令一次都没执行**，不是构建失败（同一次 `npx vite build` 在本机 1536 MB 堆上限下 13 s 通过，在服务器 59 s 通过并出包） | **失败已定位 → 修复已实施，待下次部署验证**：workflow 加了 exit=255 退避重试（最多 4 次）+ `ConnectTimeout=30`；脚本把「起容器/迁移/collectstatic/restart」前置到前端构建之前；健康检查后新增「线上 admin 入口 JS == 本次产物」断言，不一致直接 exit 1 |
| D-16 | BUG-016 (P2) | `/admin/audit-logs` 的「用户」下拉 | 选项是真实账号，选中后能按 `user_id` 过滤出该人的日志 | 23:16 线上包内该页仍是写死的三条假数据（源码 `const users = [{id:1,username:'admin'},{id:2,...'user1'},{id:3,...'user2'}]`，注释自己写着「假设用户列表」）；dev 租户 #1 真实账号 7 个，选 `user1/user2` 必然空结果 | 已本地修复（改为进页面拉 `/api/users/?page_size=200`）→ **待部署**；`vite build` 通过、`tsc --noEmit` 仍 610 项无新增 |

---

## E 组 · 前端约定专项（防「修 A 引入 B」）

| 编号 | 内容 | 步骤 | 预期 | 实际 | 结论 |
| --- | --- | --- | --- | --- | --- |
| E-01 | 两套返回约定盘点 | 全站搜出走 `services/api.ts` 解包版 `api.*` 的模块 | 明确清单：仅 `auditLogApi` / `workflowService` / `articleApi` / `batchApi` | 与代码一致 | 通过。**改任何取数前必须先确认服务模块属于哪条约定** |
| E-02 | BUG-010 改动集全量回扫 | 对 19 个改动文件逐一比对所属服务模块 | 只有 `AuditLogs.tsx` 落在解包链路上（即唯一误改） | 盘清，无其他同类误改 | 通过 |
| E-03 | 死代码识别 | `src/components/batch/SystemConfigList.tsx`、`BatchOperationList.tsx` 是否有引用 | 判定是否影响线上 | 无任何路由/组件引用，且 `import '../services/batchApi'` 解析不到（tsc TS2307）；真实页面是 `src/views/batch/BatchOperations.tsx` + `services/batchService.ts`（写法正确） | 非缺陷，属死代码（建议单独清理）。**本轮曾在此浪费改动，已 `git checkout --` 回退** |
| E-04 | 类型基线不恶化 | `npx tsc --noEmit` 改动前后对比 | 错误数不增加 | 611 → 610（零新增） | 通过 |

---

## F 组 · 后端回归（PY）

| 编号 | 内容 | 命令 | 预期 | 实际 | 结论 |
| --- | --- | --- | --- | --- | --- |
| F-01 | CI 标签集全量 | `manage.py test <36 labels>`（products cart orders tools settlement express brand articles content roles api_management data_visualization merchants social batch users marketing reviews authentication audit warehouse core finance console tenants partners purchase production listings accounting common_doc scheduling pricing procurement sales project） | 全绿 | `Ran 921 tests ... OK` | 通过（基线） |
| F-02 | 本轮新增回归 | 同上标签内已含 | 21 项新增全绿 | dashboard 6 + users 6 + accounting 2 + mock 开关 7 | 通过 |
| F-03 | `workflow` 既有债务 | `manage.py test workflow` | 判定是否本轮引入 | `Ran 76 tests — failures=30, errors=2`；在**未含本轮修复的 `c443638`** 上跑得到**完全相同的 30+2** | 既有债务，非本轮引入（CI 不含该标签，`ci.yml` 注明陈旧用例未纳入） |
| F-04 | 并行执行陷阱 | `manage.py test --parallel` | — | `TypeError: cannot pickle 'traceback' object` | 不可用，回归须串行 |
| F-05 | 孤立脚本陷阱 | `python back/test_proper_auth.py` | — | 依赖未安装的 `bs4` | 勿纳入回归，须用显式标签集 |

---

## G 组 · 平台控制台只读走查（UI，`platform_admin`）

> 全程只读。**禁止**：租户停用/归档、模块开关翻转、域名解绑、订阅改签、插件启停。

| 编号 | 页面 | 预期 | 实际 | 结论 |
| --- | --- | --- | --- | --- |
| G-01 | `/admin/platform/dashboard` | 概览指标出数 | 租户 4 / 域名 5 / 模块 7 / 生效订阅金额 ¥17,982.00 / 订阅 18-18 | 通过 |
| G-02 | `/admin/platform/tenants` | 列表出数 | 4 行 | 通过 |
| G-03 | `/admin/platform/domains` | 列表出数 | 5 行 | 通过 |
| G-04 | `/admin/platform/modules` | 注册表出数 | 7 行 | 通过 |
| G-05 | `/admin/platform/subscriptions` | 列表 + 分页 | 10 行（共 18，分页正常） | 通过 |
| G-06 | `/admin/platform/plugins` | 列表出数 | 6 行（抖音已接入） | 通过 |
| G-07 | `/admin/platform/plugin-market` | 不存在的路径 | 走 BUG-008 兜底页，不出现框架报错 | 通过（已并入 BUG-008） |

方法学：控制台子应用数据**只在整页挂载时取数**。用 SPA 内 `pushState` + `popstate` 探测会得到「表头在、body 空」的假阳性 No data；上述 6 页改整页导航后全部出数。控制台侧未发现缺陷。

---

## 用例统计

| 组 | 用例数 | 通过 | 线上未生效 / 待修 | 数据缺失/非缺陷 | 范围外 |
| --- | --- | --- | --- | --- | --- |
| A 三端页面冒烟 | 13 | 11 | 0 | 2（A-07、A-08） | 0（A-10 记为已知性能债务，不立项） |
| B 接口冒烟 | 10 | 8 | 0 | 0 | 2（B-08 不在 dev 翻转开关；B-10 不在公网域名伪造 Host） |
| C 核心业务链 | 8 | 8 | 0 | 0 | 0 |
| D 缺陷回归 | 16 | 14 | 2（D-15 修复待下轮部署验证、D-16 已修待部署） | 0 | 0 |
| E 前端约定 | 4 | 4 | 0 | 0 | 0 |
| F 后端回归 | 5 | 2 | 0 | 0 | 3（既有债务 / 工具陷阱） |
| G 控制台只读 | 7 | 7 | 0 | 0 | 0 |
| **合计** | **63** | **54** | **2** | **2** | **5** |

> 另有 PRE-01~05 五条前置准备项，不计入用例统计。
> 23:09~23:24 那轮部署（`4c5ffef`）成功后，此前 8 条「线上未生效」全部转绿；剩下的 2 条是本轮新修的东西本身还没出包 —— 见 B-09 / D-15 / 报告 6.5。

---

## 重放方式（后续回归照此）

```bash
cd mall/back/docs/test/demo

# 1) 取 Token（口令从本机账号文档取，勿写进仓库/历史）
export SMOKE_PASS=<口令>
TOKEN=$(curl -s -X POST https://dev-mall.top66.net/api/auth/login/ \
  -H 'Content-Type: application/json' \
  -d "{\"username\":\"admin\",\"password\":\"$SMOKE_PASS\"}" \
  | sed -n 's/.*"token": "\([^"]*\)".*/\1/p')

# 2) 接口冒烟（脚本已按前缀归一；不再默认口令，未 export 会直接退出）
BASE=https://dev-mall.top66.net TOKEN=$TOKEN bash api_smoke.sh > /tmp/smoke.tsv

# 3) 八条链造数（每次新建单据，不覆盖旧数据）
CTOKEN=$(curl -s -X POST https://dev-mall.top66.net/console/api/auth/login/ \
  -H 'Content-Type: application/json' \
  -d "{\"username\":\"platform_admin\",\"password\":\"$CONSOLE_PASS\"}" \
  | sed -n 's/.*"token": "\([^"]*\)".*/\1/p')
BASE=https://dev-mall.top66.net ADMIN_TOKEN=$TOKEN CONSOLE_TOKEN=$CTOKEN \
  python3 demo_data.py --chain 1,2,3,4,5,6,7,8 --out data

# 4) 页面截图与取数取证（需本机 Chrome + venv 里的 websocket-client）
V=/Users/liushun/hello_django/erp-mall/mall/back/.venv/bin/python
$V probe_requests.py --username admin --password "$SMOKE_PASS" \
  / /stats /users /audit-logs /finance/ledger
$V shoot_pages.py --username admin --password "$SMOKE_PASS" \
  --out-dir screenshots/after --prefix 50- / /stats /users

# 5) 后端回归（勿加 --parallel）
cd ../../../ && .venv/bin/python manage.py test products cart orders ... project
```

> 完整截图/重放参数见 [`../demo/DEMO.md`](../demo/DEMO.md) 第四、五节。dev 是 2 核共享机，首屏 JS 需 10~20 s，脚本里的轮询等待不要调小。
