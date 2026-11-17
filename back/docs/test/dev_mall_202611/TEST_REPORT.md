# dev-mall.top66.net 整站测试报告（2026-11-16 ~ 11-17）

> 报告对象：mall（商城 + ERP 多租户 SaaS），三端 = 管理后台（租户侧）/ 平台控制台 / H5 商城 + 小程序 H5 端
> 被测环境：`https://dev-mall.top66.net`（部署机 47.89.177.195，PG16 + Redis7 + gunicorn，五容器 healthy）
> 分支基线：首轮线上为 `dev` 分支 **`c443638`**（M3 全量）；11-17 日间复测时线上为 **`2aec421`**（本轮 BUG-001~011 随之上线并逐条复测通过）；11-17 22:4x 之后远端 dev 依次前进到 **`1903287`**（他人 M4 全量，同时把本轮 BUG-012/013/014 的代码一并卷入）与 **`cbfe7c7`**（本轮文档）
> 账号与口令口径：见同目录 [TEST_ACCOUNTS.md](./TEST_ACCOUNTS.md)（本仓库不含口令）
> 用例清单见同目录 [TEST_CASES.md](./TEST_CASES.md)；缺陷逐条定位与线上证据见 [`../demo/BUG_LOG.md`](../demo/BUG_LOG.md)；演示操作手册见 [`../demo/DEMO.md`](../demo/DEMO.md)
> 原始证据目录：[`../demo/screenshots/`](../demo/screenshots/)（首轮 35 张）、[`../demo/screenshots/after/`](../demo/screenshots/after/)（复测 14 张）、[`../demo/api/`](../demo/api/)（16 份接口快照）、[`../demo/data/`](../demo/data/)（演示数据调用归档）

---

## 一、结论摘要

本轮对 dev 环境做了三端全模块冒烟 + 8 条核心业务链 E2E，共发现 **15 个缺陷（P1×8 / P2×5 / P3×2）**。其中 **10 个已在线上复测通过**（BUG-001~006、008~011），**4 个代码已进仓库但线上没有生效**（BUG-007 未闭合，BUG-012/013/014 停在部署环节），**1 个待修**（BUG-015，部署链路本身）。

接口面已经干净：冒烟 176 个端点从首轮的 `147×200 / 18×404 / 2×500` 变成 **`167×200 / 8×400 / 1×401 / 0×404 / 0×500`**；页面面从「多页整页 No data」变成主要业务页可演示。回归基线 **36 个 app / 921 项全绿**。

需要如实说明的四点（最后一项是当天 23:00 复核才暴露出来的）：

1. **公网测试机仍在吐 Django 调试页**（BUG-007 未闭合）。带 Token 请求不存在的路径实测返回 24,601 字节技术页、正文含 `DEBUG = True`。判据必须是带认证的请求——未登录会被权限中间件先拦掉，据此判断会得出相反结论。
2. **看板「商户排名」的商户名称列线上空白**（BUG-012）、**操作日志 `/admin/audit-logs` 线上整页 No data**（BUG-013）。BUG-013 是本轮修 BUG-010 时自己引入的回归，已在台账中如实记录。
3. **`1903287` 这一轮部署没有出包**（BUG-015，新发现，运维类 P1）。当天 22:45 前后整站不可用（TLS 握手停在 Client Hello，`/admin/` 60 s 超时），22:51 恢复 200 后连续 4 轮取包，asset 哈希始终是上一个 commit 的 `index-DY7rXtpk.js`，包内既无 M4 特征也无本轮前端修复。根因指向 `build_frontend()` 在 `set -e` 下被一次失败的 `vite build` 整体中断，而 `docker compose up -d` 与迁移都排在三次前端构建之后——**于是「HTTP 200 的活站点」和「内容是旧版、后端镜像没换、M4 迁移未跑」同时成立**，靠探活完全察觉不到。
4. **dev 是共享生产机**，平台控制台全程只读走查；未执行租户停用/归档、未翻转模块开关、未改控制面任何配置。另外当天为验证跨租户账号，用伪造 `Host` 头打了三次公网域名，结果落到同机另一个站点并拿到它的 500 错误页——已停手并把这条写进红线（见 `TEST_ACCOUNTS.md` 第二节）。

总体判断：**后端与接口层面可以对外演示**（8 条链跑通、0×404、0×500）；**前端层面暂时只能演示 `2aec421` 已出包的那部分**，「商户排名 + 操作日志」两页要等一次成功的部署，而部署要先解决 BUG-015。

---

## 二、测试范围

### 2.1 覆盖范围

| 维度 | 覆盖内容 | 规模 |
| --- | --- | --- |
| 管理后台（租户侧） | 前端路由逐页走查 | 被测提交 `2aec421` 的 router 表 **148** 个 `path:` 条目（去重 146 个真实路径）；首轮以 `pushState` 快扫 115 路由，随后逐页整页导航复核 |
| 平台控制台 | 概览 / 租户 / 域名 / 模块注册表 / 订阅 / 插件 | 6 页，`platform_admin` 整页导航，**只读** |
| H5 商城 | 首页 / 分类 / 商品详情 / 购物车 / 下单 / 订单 / 售后 | 移动端视口 390×844 |
| 小程序 H5 端 | 首页 / 分类 / 商品列表 | 3 页（uniapp 构建产物） |
| 后端接口 | 冒烟直连 GET | `api_smoke.paths` **176** 个端点 |
| 核心业务链 | 8 条端到端（见 2.3） | 演示数据构造 **71** 次写调用 |
| 单元/集成回归 | CI 显式标签集 | 36 个 app / **921** 项 |

前端 API 调用点共 **537** 处（`admin/src/services/api.ts` 里 `apiClient.` 的出现次数，按被测提交 `2aec421` 统计；当前工作区已到 609 处，增量来自他人未提交的 WIP，不在本轮范围内）。这里是本轮页面缺陷的集中区。

### 2.2 明确不覆盖（范围外）

- **压测与性能**：已知首屏 `/admin/` 单包 JS 3.5 MB，2 核机冷启动 >30 s；`build:strict` 已设 `chunkSizeWarningLimit: 4000`，属既有性能债务，本轮不立项。
- **控制面写操作**：租户生命周期（停用/归档）、模块开关、域名绑定变更、订阅改签——共享生产机红线，一律不做。
- **真实第三方支付/短信/物流**：dev 走 mock（见 `MOCK_EXTERNAL_SERVICES`），只验证开关语义与调用链通畅，不验证资金真实性。
- **小程序原生端（微信开发者工具/真机）**：只测其 H5 构建产物 `/uni/`。
- **`workflow`（审批流）模块**：CI 标签集不含它，本轮按既有债务处理（见 5.2）。

### 2.3 八条核心业务链

1. 商城下单 → 支付 → 发货 → 收货 → 结算
2. 采购下单 → 收货入库 → 应付
3. BOM → 生产单 → 领料 → 完工入库
4. 库存单据（其他入/出库、盘点、调拨）
5. 财务凭证 → 过账 → 试算平衡 → 明细账穿透
6. 价目表 → 报价 → 销售订单 → 出库 → 开票 → 应收
7. POS 收银（开班 → 收款 → 小票 → 关班）
8. 平台控制台只读走查

---

## 三、测试方法与环境

### 3.1 使用的手段

| 手段 | 工具/脚本 | 用途 | 产物 |
| --- | --- | --- | --- |
| 整页截图走查 | [`../demo/shoot_pages.py`](../demo/shoot_pages.py) | 本机 Chrome headless + CDP，走应用**自己的登录表单**拿真实 `sessionid`，再逐页导航出图 | 35 + 14 张 PNG |
| 页面取数取证 | [`../demo/probe_requests.py`](../demo/probe_requests.py) | 打印每页实际发出的 `/api` 请求、状态码、响应字节数 + DOM 行数，用来区分「接口没数据」与「前端取数姿势不对」 | 每页取数表 |
| 接口冒烟 | [`../demo/api_smoke.sh`](../demo/api_smoke.sh) | `Authorization: Token` 直连 176 端点，记录状态码与响应头片段 | 首轮 / 复测两份 TSV |
| 演示数据构造 | [`../demo/demo_data.py`](../demo/demo_data.py) | 按 8 条链真实调接口造单据，全量留档 | 71 条调用 JSON + 逐行轨迹 |
| 单元/集成回归 | `manage.py test <36 labels>` | 本地干净工作区复跑 | 921 项 |
| 前端类型基线 | `npx tsc --noEmit` | 比对改动前后错误数，确保零新增 | 611 → 610 |
| 线上产物核对 | `curl` 取 `/admin/` 的 asset 路径 + 整份包 grep | 区分「代码进了仓库」与「线上真在跑这份代码」：比对 asset 哈希是否随部署变化，并在包里搜本轮改动的特征串（商户列 `render`、M4 的 `api/crm`、解包版 `api`） | 4.5 的核对表 |

关于浏览器工具：Qoder 内置 Browser 在窗口不可见时截图接口报 `NATIVE_BROWSER_VIEWPORT_UNAVAILABLE`，因此出图改为本机 Chrome（headless + CDP）；结构化走查（DOM 断言 + 取数打印）不受影响。

### 3.2 认证口径（踩过的坑，后续回归照此）

登录接口 `POST /api/auth/login/` 同时下发 HttpOnly `sessionid`（3600 s）与 `csrftoken`，响应体另给 `session_key` 与 DRF `token`。后台 SPA 只靠 `withCredentials` 的 session cookie 认证（不带头）；curl/脚本回归用 `Authorization: Token` 即可。中间件 `api_permissions.py:_authenticate_request` 支持 `Authorization: Token` / `sessionid` / `X-Session-Key` 三路。

例外：`/api/auth/status/` **只认 session cookie**，带 Token 头返回 401——这是脚本冒烟里那 1 个 401 的唯一来源，不是缺陷。

### 3.3 五处方法学修正（都会造成误报或漏报，务必按此复核）

1. **SPA 内 `pushState` 探测会造假阳性。** 控制台子应用与部分后台页面的数据只在整页挂载时取数，用 `history.pushState` + `popstate` 切路由会得到「表头在、body 空」。首轮 115 路由快扫就是这种方式，所以那份「空/加载中」清单已**逐页整页导航复核**，未复核结论不采信。
2. **截图就绪判据不能把 `.ant-empty` 当已渲染。** 早期 `shoot_pages.py` 因此像 `/finance/ledger` 这种「余额表 + 明细表」双表页会在明细表尚为空态时提前出图，看起来整页 No data——曾据此误判总账查询是缺陷。现改为只认「非 placeholder 的真实数据行」并在出图前再等 2.5 s。
3. 由此得出通用判据：**页面空 + 接口 200 时先看接口 `count`**。`count=0` 是数据缺失，`count>0` 才是前端缺陷（BUG-013 就是这样定位的：`/api/audit/logs/` 有 20 条而页面 0 行）。
4. **判 `DEBUG` 有没有关、判某个路由存不存在，都必须带认证。** 未登录请求任意 `/api/xxx/`（包括不存在的路径）会被 `GlobalAPIPermissionMiddleware` 在 Django 解析 URL **之前**拦成 61 字节 `{"error":"Authentication required"}`：既走不到调试页，也不会返回 404。本轮 22:5x 差点据此把 BUG-007 记成已闭合，`/api/asset/` 等四条 M4 路由也都是 401、判不出任何东西。带 Token 才是有效判据（实测 24,601 字节技术页、含 `DEBUG = True`）。
5. **HTTP 200 只证明站点活着，不证明跑的是新版。** 部署失败时 nginx 会照样喂旧 dist、探测全绿（见 6.5）。要确认上线，得比 asset 哈希有没有随部署变化，或在产物里搜本轮改动的特征串。

### 3.4 两处工具/操作自身造成的假象

首轮冒烟记录里那 **18 个 404 全部是冒烟脚本自己拼出来的**：`api_smoke.sh` 用 `url="$BASE/api$p"` 拼路径，而 `api_smoke.paths` 有 18 行是从修复前的 `api.ts` 抄来的 `/api/xxx/` 双前缀写法，拼完变成 `/api/api/xxx/`。脚本已按前缀归一（`/api/*` 直接用，其余补 `/api`）后重跑，结论以复测那份为准。教训：**判定「产品有 404」前，先确认请求 URL 是自己拼对的。**

另一条不是误报而是**误操作**：为验证跨租户账号，用 `curl -H "Host: demo.localhost"` 打了三次公网域名。请求没进 mall 应用，而是落到同一台共享生产机上的另一个站点，返回它的 PHP 错误页（`系统发生错误` / `[0] No route to host`，500、69 KB）。这既取不到 mall 的数据，又在戳别人的应用，与共享机红线冲突，试过一轮即停手并把该路径写进红线（见 `TEST_ACCOUNTS.md` 第二节与 `BUG_LOG.md` 待观察）。跨租户路由要在本机或用 DomainBinding 里真实存在的 host 验证。

---

## 四、执行结果

### 4.1 接口冒烟：首轮 vs 复测

| 轮次 | 端点数 | 200 | 400 | 401 | 404 | 500 |
| --- | --- | --- | --- | --- | --- | --- |
| 首轮（`c443638`） | 176 | 147 | 8 | 1 | **18** | **2** |
| 复测（`2aec421`，脚本修正后） | 176 | **167** | 8 | 1 | **0** | **0** |

复测剩余的 9 个非 200 逐条确认均为预期：

- 8 个 400 = 缺必填参数的受控报错（`common/fx/convert`、`finance/tax-declarations/summary`、`pricing/quote`、`boms/requirements`、`pos/shifts/current`、`warehouse/trace/document`、`warehouse/trace/serial` 等），响应体是 `{"error": "参数缺失: amount / from"}` 这类业务文案，不是异常页。
- 1 个 401 = `/api/auth/status/` 不认 Token 头（见 3.2）。

证据：[`api_smoke_result_after_20261117.tsv`](../demo/api_smoke_result_after_20261117.tsv)、[`api_smoke_run_after_20261117.log`](../demo/api_smoke_run_after_20261117.log)。

### 4.2 三端页面走查

| 端 | 结果 |
| --- | --- |
| 管理后台（租户侧） | 主要业务页复测后可演示：`/admin/` 看板、`/admin/stats`、`/admin/users`（7 行）、`/admin/orders`、`/admin/settlement`、`/admin/purchase/orders`、`/admin/production/orders`、`/admin/warehouse/inouts`（15 行）、`/admin/finance/journals`、`/admin/finance/ledger`（8 行）、`/admin/sales/orders`、`/admin/sales/quotations`、`/admin/sales/pos`、`/admin/payables`、`/admin/finance/receivables`。仍有两页不可用：看板商户名称列（BUG-012）、`/admin/audit-logs`（BUG-013）。 |
| 平台控制台 | **未发现缺陷**。6 页整页导航全部出数：概览（租户 4 / 域名 5 / 模块 7 / 生效订阅金额 ¥17,982.00 / 订阅 18-18）、租户 4 行、域名 5 行、模块注册表 7 行、订阅 10 行（共 18，分页）、插件 6 行。 |
| H5 商城 | 首页/分类/商品详情/购物车/下单/订单可用；`/h5/products/263`（柠檬清洁喷雾）为核心演示商品。 |
| 小程序 H5 端 | `/uni/` 首页、分类、商品列表 3 页正常。 |
| 路由兜底 | 未注册路径（`/admin/no-such-page-xyz`）渲染 antd Result + 常用入口 + 返回首页，不再暴露 React Router 原始报错页（BUG-008 已修）。 |

### 4.3 演示数据构造（8 条链）

`demo_data.py --chain 1,2,3,4,5,6,7,8` 于 2026-11-17 00:03 执行：**71 次调用，58×200 + 13×201，0 失败**。产物已归档，可直接重放（见 [`../demo/DEMO.md`](../demo/DEMO.md) 第四节）。

复测当天带 Token 直连接口核对的写入结果（`?limit=1` 取 `count`）：

| 单据 | 接口 | 首轮 | 复测 |
| --- | --- | --- | --- |
| 总账凭证 | `/api/accounting/journals/` | 0 | **3**（含链 5 过账的 `GL202611170003`） |
| 应收 | `/api/finance/receivables/` | 0 | **6** |
| 库存单据 | `/api/warehouse/inouts/` | 0 | **15** |
| 销售订单 | `/api/sales/orders/` | 0 | **3** |
| 采购订单 | `/api/purchase/orders/` | 0 | **7** |
| 生产订单 | `/api/production/orders/` | 0 | **6** |
| 报价单 | `/api/sales/quotations/` | 0 | **3** |
| POS 班次 | `/api/sales/pos/shifts/` | 0 | **3** |
| 快递公司 | `/api/express/admin/list/` | 0 | **仍 0** |
| 采购申请 | `/api/procurement/requisitions/` | 0 | 仍 0 |
| 站内信 | `/api/interaction/messages/` | 0 | 仍 0 |

**主数据缺口（需在演示前手工补齐）**：快递公司主数据 8 条链未覆盖——此前记录「已造出快递公司」不成立，已更正；链 2 需要快递时先手工建 1 条。此外采购申请、站内信、个人中心积分/地址本轮未构造。

### 4.4 前端类型基线

`npx tsc --noEmit` 在本仓库有约 **610 条既有错误**（历史包袱，非构建阻塞；构建走 `npx vite build`，`build:strict` 另有自己的门槛）。本轮所有前端改动前后错误数 **611 → 610，零新增**（-1 是 BUG-013 回退带掉的）。注：这个基线是在 `2aec421` 口径下量的，M4 的 13 项功能并入后工作区已有变化，未重新量过。

### 4.5 部署实况核对（11-17 22:4x ~ 23:00）

因为本轮最后三次提交（`2aec421` → `1903287` → `cbfe7c7`）都触发自动部署，单独核了一次「远端有代码」与「线上跑的是什么」是否一致：

| 时点 | 事件 / 判据 | 结果 |
| --- | --- | --- |
| 22:45 前后 | `/admin/` 探活 | **HTTP 000**（TCP 可连、TLS 停在 Client Hello、60 s 超时），同机外网正常 |
| 22:51 | `/admin/` 探活 | 恢复 **200 / 2.7 s** |
| 22:52 | 取线上 admin 包 | `index-DY7rXtpk.js`，3.5 MB |
| 22:53 / 22:56 / 22:58 / 22:59 / 23:01 / 23:03 / 23:05 | 连续 7 轮取 asset 哈希 | **始终同一个哈希**，无新产物（监视窗口 ≈12 min，覆盖两次 push 之后；期间无任何 compose/迁移动作的迹象） |
| 同上 | 包内 M4 特征 `api/crm` | **0 处** → `1903287` 前端未上线 |
| 同上 | 包内 BUG-012 判据（商户列带 `render`） | **0 处**，仍是 `dataIndex:"merchant_name"` 旧写法 |
| 同上 | 包内解包版 `api` 佐证 | `Ka={get:async(e,t)=>(await Y.get(e,t)).data,...}` 被 `dve`（auditLogApi）使用 → 印证 6.2 的两套约定分析 |
| 23:00 | 带 Token 请求 `/api/nonexistent-probe-xyz/` | 404、24,601 字节 Django 技术页、含 `DEBUG = True` → BUG-007 未闭合 |
| 23:00 | 带 Token 请求 `/api/accounting/ledger/lines/?limit=1000` | **200、44,640 字节** → BUG-011 修复仍在线上（说明 `2aec421` 那次的产物没被回退） |

结论：**远端 `dev` 已经是 `cbfe7c7`，线上跑的仍是 `2aec421` 那一轮的产物**，`1903287` 的部署没有走完（详见 6.5 / BUG-015）。取 Actions 日志需要 `gh` CLI 或页面上的报错原文，本机没有 `gh`，因此「哪一页让 `vite build` 非零退出」目前只定位到「M4 新增页面之一」这个粒度，不能指名具体文件。

---

## 五、缺陷统计与修复状态

### 5.1 分布

| 级别 | 数量 | 编号 |
| --- | --- | --- |
| P1（功能不可用/越权/信息泄露/部署中断） | 8 | 001、005、009、010、011、013、014、015 |
| P2（数据不展示/配置缺陷） | 5 | 002、003、006、007、012 |
| P3（观感/非阻塞） | 2 | 004、008 |

| 模块面 | 数量 | 说明 |
| --- | --- | --- |
| 数据统计/仪表盘 | 5 | 001–004、012 —— 集中暴露「后端返回键与前端取数键不一致」 |
| 前端取数约定（api.ts / 视图解包） | 3 | 005、010、013 —— 537 个调用点、两套返回约定 |
| 权限与账号体系 | 1 | 009 |
| 后端字段名笔误（`Product.name` vs `title`） | 1 | 011 |
| 路由 URL 前缀重复 | 2 | 005（`/api/api/`）、006（`storage/storage/`） |
| 异常页/路由兜底 | 1 | 008 |
| 配置与部署链路 | 3 | 007（DEBUG + mock 耦合）、014（部署脚本滞后一轮）、015（构建失败使部署静默停在旧产物） |

| 状态 | 数量 | 编号 |
| --- | --- | --- |
| 已修已复测（线上验证通过） | 10 | 001、002、003、004、005、006、008、009、010、011 |
| 代码已进仓库、线上未生效（部署没出包） | 4 | 007（DEBUG 仍 True）、012、013、014 |
| 待修 | 1 | 015 |

> 10 + 4 + 1 = 15。台账里 012/013/014 原先记的是「已修待部署」，23:00 复核后确认代码其实已随 `1903287` 进了仓库，卡点在部署而不是提交，故单独立 BUG-015 并把这三条的口径改过来。

### 5.2 回归基线与既有债务

本地干净工作区（`2aec421`）复跑 CI 显式标签集：**36 个 app / `Ran 921 tests ... OK`**。

台账早期写的「34 标签 871 项」是上一轮口径，已按 921 项复核更正。

`workflow`（审批流）标签**不在 CI 集内**（`ci.yml` 注明「遗留陈旧用例未纳入」）。单独跑是 `Ran 76 tests — failures=30, errors=2`；关键判据是：在**不含本轮任何修复的 `c443638` 上跑，得到完全相同的 30+2**，因此属既有债务、非本轮引入，不计入本轮缺陷统计。

本轮新增回归 **21 项**：`data_visualization/tests_dashboard.py`（6）、`users/tests_accounts.py`（6）、`accounting/tests/test_journal.py`（2，BUG-011）、`authentication/tests_mock_switch.py`（7，BUG-007 开关矩阵）。

另有一处回归日志噪音：`RuntimeWarning: DateTimeField OrderExpress.shipped_at received a naive datetime`——种子数据写入未带时区，属既有数据质量问题，未列为功能缺陷。

---

## 六、重点缺陷说明（值得记住的五类）

### 6.1 前后端键名不一致，是本轮最大的一类

BUG-001/002/003/012 都是同一形状：接口 200、数据在 payload 里，但取数键对不上，页面表现成空白或 0。根因是缺少一份接口契约（无 OpenAPI/类型生成），改后端字段时前端不会编译失败。

典型：BUG-001 用 `product__category__name` 查询，而 `Product` 只有 M2M `categories`（`products/models.py:17`），直接 `FieldError` → 500。BUG-012 后端返回 `name`、前端列定义 `merchant_name` → 数字有值、名称整列空白。

### 6.2 全站有两套返回约定，混用必翻车

`apiClient.*` 的 `request()` resolve 的是 `{data, status}` 包装体，视图要写 `res.data?.results`；而 `services/api.ts` 里的 `api.*` 辅助已经 `return res.data`，消费方要直接写 `res.results`。后者只被 `auditLogApi` / `workflowService` / `articleApi` / `batchApi` 四个模块使用。

全站约 291 处用 `res.data.*` 才是主流约定，BUG-010 那 16 个视图属离群。BUG-013 是本轮修 BUG-010 时把走「已解包」链路的 `AuditLogs.tsx` 也按 `{data,status}` 改了 → 二次解包 → 恒 `undefined → []`，接口有 20 条而页面 No data。已回退，并把四个模块全量盘了一遍：只有 `AuditLogs.tsx` 落在 BUG-010 改动集内，无同类误改。

**教训：批量修「取数姿势」这类问题，必须先按服务模块划分约定，而不是按症状统一改。**

### 6.3 静默缺陷比 500 更难发现

BUG-011 里 `accounting/serializers.py` 三处 `source='product.name'`（模型显示字段实为 `title`），DRF 会吞掉 `AttributeError` 回落 `default=''`，表现为「产品名永远空白」而不报错；同文件的 `ledger.py:138` 直接 `line.product.name` 才抛 500。本地 sqlite 夹具的产品段全为 NULL，所以回归一直是绿的——只有造出带产品段的真实分录才暴露。

同类「不报错的错」还有：`src/components/batch/SystemConfigList.tsx`、`BatchOperationList.tsx` 存在二次解包，但**没有任何路由或组件引用**（`import '../services/batchApi'` 本身解析不到，tsc 报 TS2307），实际页面是 `src/views/batch/BatchOperations.tsx` + `services/batchService.ts`（写法正确）。属死代码，本轮不动、不计线上缺陷，建议单独清理。

### 6.4 部署脚本会「自我滞后」（BUG-014，运维类 P1）

`deploy-dev.yml` 执行的是 `bash $REPO/scripts/deploy_dev.sh`，脚本先 `git reset --hard origin/dev` 再往下跑。bash 边读边执行，而 git 换文件走 unlink+create，正在执行的 fd 仍指向旧 inode——**当次跑的永远是上一次部署留下的旧脚本**。后果：任何部署侧修复都晚一个 commit 生效。

实证：`2aec421` 已把 `MOCK_EXTERNAL_SERVICES` 开关与 compose 默认 `DJANGO_DEBUG=false` 推上线，但那一轮跑的是 `c443638` 版脚本、里面根本没有 `sync_env_flag()`，所以服务器 `.env` 的 `DJANGO_DEBUG=true` 未被改掉，线上仍吐调试页。

修法：reset 之后把新脚本拷到 git 不触碰的路径（`$BASE/.deploy_dev.run.sh`）并 `exec` 一次，用 `MALL_DEPLOY_RESYNC` 防递归、`MALL_DEPLOY_LOG` 保持同一份部署日志；同时给 `exec > >(tee -a "$LOG")` 加了「仅首轮建管道」的判据，否则重跑后两层 tee 会让每行日志写两遍。

**但 23:00 复核发现它只解释了部分现象**：`1903287` 这一轮（脚本版本是 `2aec421` 的，已含 `sync_env_flag()`，且位于构建之前）理应将 `DJANGO_DEBUG` 落成 false，实测仍是 True。真正拦住它的是下面 6.5——部署在更前面的环节就没跑完。

### 6.5 部署「活着但没上线」：一次失败的前端构建能让整轮静默停住（BUG-015，运维类 P1）

现象分两段。第一段是可感知的：11-17 22:45 前后 `https://dev-mall.top66.net` 全站不响应——`nc -z` 打 80/443 都 succeeded、DNS 正确、同机外网正常，但 `curl -v` 停在 `TLS handshake, Client hello (1)` 之后拿不到 ServerHello，`/admin/` 60 s 超时（HTTP 000）。这是 2 核 / 2.9 G / 无 swap 的共享机被 `docker run node:20 sh -c "npm install && npx vite build"` 打满的典型形状。

第二段才是问题：22:51 站点回到 200，但取下来的 `index-DY7rXtpk.js`（3.5 MB）是**上一个 commit 的产物**，而且连续 7 轮、约 12 分钟（22:53 / 22:56 / 22:58 / 22:59 / 23:01 / 23:03 / 23:05）哈希不变。两条独立判据都指向同一结论——包内 `api/crm` 0 处（M4 前端没上线）、商户列仍是旧写法 `title:"商户",dataIndex:"merchant_name"` 没有 `render`（BUG-012/013 没上线）。

机制在 `scripts/deploy_dev.sh`：外层是 `set -euo pipefail`，`build_frontend()` 里 `docker run ... && npm install && npx vite build` 一旦非零退出，整个脚本当场结束；而 `docker compose up -d`（第 141 行）和迁移（第 149 行）都排在三次前端构建（第 132~134 行）**之后**。于是 nginx 继续喂 `$BASE/admin` 里遗留的旧 dist，后端容器仍是旧镜像，M4 的迁移也没执行——**「HTTP 200 的活站点」与「前后端都停在旧版」同时成立**。脚本注释里那句「构建成功才替换线上产物，旧产物留档可回滚」，本意是保护线上，副作用是让失败变得无声：探活只看 200，看不出任何异常。

还有一条尚未触发但存在的更坏路径：`cp -a "$REPO/$name/$src_out/."` 拷的是仓库工作区里的 `dist/`，而 `git reset --hard` 不会清掉未被跟踪的旧 `dist/`。如果 `vite build` 失败但 `docker run` 仍然返回 0（或产物目录残留），就会把上一次的产物当成本次成果复制上线——比「停在旧版」更糟，因为哈希还会变，看起来像部署成功了。

对本轮测试的直接后果：我一度把「BUG-012 商户列仍空白」读成「代码没改对」，回头重查了一遍前端，实际是部署没出包。这也是本轮第二次因工具/环境而不是产品本身得出错误结论（第一次是 3.3 第 1 条的 `pushState` 假阳性）。

建议（未实施，需 Actions 日志确认哪一页构建失败）：① 三次 `build_frontend` 失败时不静默沿用旧 dist，先把产物 mtime/哈希与本次 commit 对一遍并报警；② 把 `docker compose up -d` + 迁移提前到前端构建之前，避免后端更新被前端问题连带掩盖；③ 部署完成后由脚本自身做一次「线上 asset 哈希 == 本次产物哈希」的断言，而不是只探 HTTP 200；④ 取 GitHub Actions 的 run 日志需要 `gh` CLI 或页面上的报错原文，本机目前没有 `gh`。

---

## 七、遗留风险与建议

| 优先级 | 事项 | 说明 |
| --- | --- | --- |
| 高 | 先修 BUG-015，再谈部署 012/013/014 | `1903287` 这一轮部署就没出包，说明「再推一次 dev」不足以闭合任何东西——构建中断会让整轮停在旧产物，后端镜像与迁移也一起没跑。要先拿到 Actions 日志确认是哪一页让 `vite build` 非零退出（本机缺 `gh` CLI），修好脚本的失败可见性，再重跑部署。 |
| 高 | 公网测试机的信息泄露 | 带 Token 实测 404 返回 24,601 字节 Django 技术页、正文含 `DEBUG = True`；此前 500 现场是 114 KB 调试页（含 traceback、`/www/wwwroot/dev-mall/repo/**` 路径与 settings 变量表）。BUG-007/014/015 三者串起来才闭合，演示时不要现场敲错误 URL。 |
| 高 | 远端与线上不一致 | 远端 `dev` = `cbfe7c7`，线上跑的是 `2aec421` 那轮的产物；`1903287` 的 M4 功能、迁移、新后端镜像都不在线上。任何以「已推 dev」为前提的演示或验收，都要先按 3.3 第 5 条核对产物哈希。另：`origin/main` 仍停在 `1903287`，未与 dev 同步。 |
| 中 | 补一份接口契约 | 6.1/6.2 两类问题都源于此。建议对 dashboard / audit / users 这类多消费方接口先出 OpenAPI 或手写 TS 类型，让键名改名在编译期失败。 |
| 中 | 统一取数约定 | 保留 `apiClient`（返回 `{data,status}`）与 `api`（返回 payload）两套会持续踩坑。建议把 `api.*` 四个模块逐步并到同一约定，或给辅助函数改名（`apiUnwrapped`）。 |
| 中 | 造主数据 | 快递公司主数据、采购申请、站内信、个人中心积分/地址未覆盖，演示链 2 需先手工建快递。 |
| 中 | `workflow` 30+2 既有债务 | 不在 CI 集内。若要对外演示审批流，需要先修这批陈旧用例并纳入 CI。 |
| 低 | 死代码清理 | `src/components/batch/*`（无引用 + 依赖路径解析不到）、`storageApi`（无视图引用，会被 tree-shake）。 |
| 低 | 首屏性能 | 3.5 MB 单包 JS、2 核机冷启动 >30 s，演示需预留加载时间或提前打开页面。 |
| 低 | 时区数据质量 | `OrderExpress.shipped_at` naive datetime 的 RuntimeWarning，建议单独修种子数据写入。 |

---

## 八、交付物清单

| 交付物 | 位置 |
| --- | --- |
| 项目 README（总览） | [`../../../../README.md`](../../../../README.md) |
| 分册 README | [`../../../README.md`](../../../README.md)、[`../../../../admin/README.md`](../../../../admin/README.md)、[`../../../../front/README.md`](../../../../front/README.md)、[`../../../../uniapp/README.md`](../../../../uniapp/README.md) |
| 测试用例（本轮） | 同目录 [`TEST_CASES.md`](./TEST_CASES.md) |
| 测试账号速查（**不含口令**，口令在本机仓库外文件） | 同目录 [`TEST_ACCOUNTS.md`](./TEST_ACCOUNTS.md) |
| 缺陷台账 | [`../demo/BUG_LOG.md`](../demo/BUG_LOG.md) |
| 演示手册 | [`../demo/DEMO.md`](../demo/DEMO.md) |
| 冒烟脚本与结果 | [`../demo/api_smoke.sh`](../demo/api_smoke.sh)、`api_smoke.paths`、`api_smoke_result.tsv`、`api_smoke_result_after_20261117.tsv` |
| 页面走查/取数脚本 | [`../demo/shoot_pages.py`](../demo/shoot_pages.py)、[`../demo/probe_requests.py`](../demo/probe_requests.py) |
| 演示数据 | [`../demo/demo_data.py`](../demo/demo_data.py)、[`../demo/data/`](../demo/data/)（71 条调用归档 + 逐行轨迹） |
| 截图证据 | [`../demo/screenshots/`](../demo/screenshots/)（首轮 35 张）、[`../demo/screenshots/after/`](../demo/screenshots/after/)（复测 14 张） |
| 接口快照 | [`../demo/api/`](../demo/api/)（15 份 JSON + 1 份 500 现场头部留档，共 16 个文件） |

> 口令一律不入仓库：账号名、身份、入口与实测结论见同目录 [`TEST_ACCOUNTS.md`](./TEST_ACCOUNTS.md)；明文口令只在本机仓库外的 `~/Documents/mall-dev线上测试账号口令-20261117.md`（含逐条实测记录）与 `~/Documents/mall-本地测试账号与端口用途.md`（本机 sqlite 环境为主）。两份均标注「勿提交仓库、勿外发」。本文所有 `***` 需替换为真实口令后才能跑通。
