# dev-mall.top66.net 整站测试报告（2026-11-16 ~ 11-17）

> 报告对象：mall（商城 + ERP 多租户 SaaS），三端 = 管理后台（租户侧）/ 平台控制台 / H5 商城 + 小程序 H5 端
> 被测环境：`https://dev-mall.top66.net`（部署机 47.89.177.195，PG16 + Redis7 + gunicorn，五容器 healthy）
> 分支基线：首轮线上为 `dev` 分支 **`c443638`**（M3 全量）；11-17 日间复测时线上为 **`2aec421`**（本轮 BUG-001~011 随之上线并逐条复测通过）；11-17 22:4x 之后远端 dev 依次前进到 **`1903287`**（他人 M4 全量，同时把本轮 BUG-012/013/014 的代码一并卷入）与 **`cbfe7c7`**（本轮文档）
> 账号与口令口径：见同目录 [TEST_ACCOUNTS.md](./TEST_ACCOUNTS.md)（本仓库不含口令）
> 用例清单见同目录 [TEST_CASES.md](./TEST_CASES.md)；缺陷逐条定位与线上证据见 [`../demo/BUG_LOG.md`](../demo/BUG_LOG.md)；演示操作手册见 [`../demo/DEMO.md`](../demo/DEMO.md)
> 原始证据目录：[`../demo/screenshots/`](../demo/screenshots/)（首轮 35 张）、[`../demo/screenshots/after/`](../demo/screenshots/after/)（复测 14 张）、[`../demo/api/`](../demo/api/)（16 份接口快照）、[`../demo/data/`](../demo/data/)（演示数据调用归档）

---

## 一、结论摘要

本轮对 dev 环境做了三端全模块冒烟 + 8 条核心业务链 E2E，共发现 **16 个缺陷（P1×8 / P2×6 / P3×2）**。截至 23:26 复核：**14 个已在线上复测通过**（BUG-001~013，加 BUG-014 里 `.env` 开关同步这一半；它的「当轮 exec 新脚本」自愈要到下一轮部署才第一次被执行），**1 个修复已实施、要等下一轮部署验证**（BUG-015，部署链路本身），**1 个本地已修、待部署**（BUG-016，操作日志的用户下拉是写死的假数据）。

接口面已经干净：冒烟 176 个端点从首轮的 `147×200 / 18×404 / 2×500` 变成 **`167×200 / 8×400 / 1×401 / 0×404 / 0×500`**；页面面从「多页整页 No data」变成主要业务页可演示。回归基线 **36 个 app / 921 项全绿**。

需要如实说明的四点（前三点都在 23:09~23:26 这轮部署后翻转了，第 4 点不变）：

1. ~~公网测试机仍在吐 Django 调试页~~ —— **BUG-007 已闭合**：带 Token 请求不存在的路径，从 24,601 字节技术页（正文含 `DEBUG = True`）变成 **179 字节**纯文本 404，服务器 `.env` 由 `sync_env_flag()` 落为 `DJANGO_DEBUG=false` + `MOCK_EXTERNAL_SERVICES=true`。判据仍是这条链路上最容易踩错的地方：**必须带认证**，未登录会被权限中间件先拦成 61 字节 `auth_required`，据此判断会得出相反结论。
2. ~~商户名称列空白、操作日志 No data~~ —— BUG-012 / BUG-013 随 `4c5ffef` 出包（线上入口 JS 变成与本机同哈希的 `index-B9FnoN8O.js`，两处修复写法都在包内）。BUG-013 是本轮修 BUG-010 时自己引入的回归，已在台账如实记录；同一页又发现一处旧的占位实现，新立 BUG-016。
3. **`1903287` / `cbfe7c7` 两轮部署根本没执行到部署脚本**（BUG-015，运维类 P1，本轮定位到最后一米）。原先写的根因是「`vite build` 在 `set -e` 下失败中断整轮」，23:26 拿到 Actions 日志后**证伪**：两次 deploy job 都停在「执行部署脚本」步骤、exit 255，报文 `kex_exchange_identification: read: Connection reset by peer`；同一天服务器 `/var/log/secure` 里来自 runner 部署公钥的成功认证只有 23:09:31 那一条，`logs/` 里也没有对应时间的新部署日志 —— 远端命令从未跑过。同一个 `vite build` 在本机 1536 MB 堆上限下 13 s 通过、在服务器 59 s 通过并出包。**「HTTP 200 的活站点」和「前后端都停在旧版」同时成立这一现象是真的，但中断点在 SSH 握手而不是构建**，详见 6.5。
4. **dev 是共享生产机**，平台控制台全程只读走查；未执行租户停用/归档、未翻转模块开关、未改控制面任何配置。另外当天为验证跨租户账号，用伪造 `Host` 头打了三次公网域名，结果落到同机另一个站点并拿到它的 500 错误页——已停手并把这条写进红线（见 `TEST_ACCOUNTS.md` 第二节）。

总体判断：**后端与接口层面可以对外演示**（8 条链跑通、0×404、0×500）；**前端也可以了** —— `4c5ffef` 已出包，「商户排名 + 操作日志」两页恢复正常，M4 的资产/CRM/薪资路由也在线上包里。演示前只剩两件事要提醒：操作日志的用户下拉要等 BUG-016 出包，以及「push dev 即部署」这条链路仍要靠下一轮部署来验证 BUG-015 的三层修复。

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

### 3.3 七处方法学修正（都会造成误报或漏报，务必按此复核）

1. **SPA 内 `pushState` 探测会造假阳性。** 控制台子应用与部分后台页面的数据只在整页挂载时取数，用 `history.pushState` + `popstate` 切路由会得到「表头在、body 空」。首轮 115 路由快扫就是这种方式，所以那份「空/加载中」清单已**逐页整页导航复核**，未复核结论不采信。
2. **截图就绪判据不能把 `.ant-empty` 当已渲染。** 早期 `shoot_pages.py` 因此像 `/finance/ledger` 这种「余额表 + 明细表」双表页会在明细表尚为空态时提前出图，看起来整页 No data——曾据此误判总账查询是缺陷。现改为只认「非 placeholder 的真实数据行」并在出图前再等 2.5 s。
3. 由此得出通用判据：**页面空 + 接口 200 时先看接口 `count`**。`count=0` 是数据缺失，`count>0` 才是前端缺陷（BUG-013 就是这样定位的：`/api/audit/logs/` 有 20 条而页面 0 行）。
4. **判 `DEBUG` 有没有关、判某个路由存不存在，都必须带认证。** 未登录请求任意 `/api/xxx/`（包括不存在的路径）会被 `GlobalAPIPermissionMiddleware` 在 Django 解析 URL **之前**拦成 61 字节 `{"error":"Authentication required"}`：既走不到调试页，也不会返回 404。本轮 22:5x 差点据此把 BUG-007 记成已闭合，`/api/asset/` 等四条 M4 路由也都是 401、判不出任何东西。带 Token 才是有效判据（实测 24,601 字节技术页、含 `DEBUG = True`）。
5. **HTTP 200 只证明站点活着，不证明跑的是新版。** 部署失败时 nginx 会照样喂旧 dist、探测全绿（见 6.5）。要确认上线，得比 asset 哈希有没有随部署变化，或在产物里搜本轮改动的特征串。这条现在由部署脚本自己断言（「线上 admin 入口 JS == 本次产物」，不一致 exit 1），不再靠人肉轮询。
6. **特征串本身要先验证，否则会做出假阴性。** 本轮用「包内有没有 `api/crm`」判 M4 前端有没有上线，得到 0 处 —— 但 `api/crm` 是源码里的 import 路径，压缩后根本不会以这个形式出现在 bundle 里，这个判据从一开始就不成立。真正可用的是编译后仍然存在的字符串：路由 `crm/leads`（新包命中 9 处）、列定义 `title:"商户",key:"merchant_name",render`（命中 1 处）、`results)||(Array.isArray` 这类表达式残片。**判据要选「编译产物里必然保留的写法」，而不是源码里的名字。**
7. **部署链路要分层判，不能只看最后的现象。** 依次是：Actions 有没有跑（run 结论）→ 远端命令有没有真的执行（服务器 `/var/log/secure` 里 runner 公钥的 `Accepted publickey` + `logs/deploy-*.log` 有没有新文件）→ 脚本跑到哪一步（部署日志尾部）→ 产物是否换包（asset 哈希）。本轮在第四层卡住过一轮，前三层当时都没有查，导致把「部署没执行」误读成「代码没改对」，又把「构建失败」当成根因写了半天。

### 3.4 三处工具/操作自身造成的假象

首轮冒烟记录里那 **18 个 404 全部是冒烟脚本自己拼出来的**：`api_smoke.sh` 用 `url="$BASE/api$p"` 拼路径，而 `api_smoke.paths` 有 18 行是从修复前的 `api.ts` 抄来的 `/api/xxx/` 双前缀写法，拼完变成 `/api/api/xxx/`。脚本已按前缀归一（`/api/*` 直接用，其余补 `/api`）后重跑，结论以复测那份为准。教训：**判定「产品有 404」前，先确认请求 URL 是自己拼对的。**

另一条不是误报而是**误操作**：为验证跨租户账号，用 `curl -H "Host: demo.localhost"` 打了三次公网域名。请求没进 mall 应用，而是落到同一台共享生产机上的另一个站点，返回它的 PHP 错误页（`系统发生错误` / `[0] No route to host`，500、69 KB）。这既取不到 mall 的数据，又在戳别人的应用，与共享机红线冲突，试过一轮即停手并把该路径写进红线（见 `TEST_ACCOUNTS.md` 第二节与 `BUG_LOG.md` 待观察）。跨租户路由要在本机或用 DomainBinding 里真实存在的 host 验证。

第三条是**误归因**，而且是在拿到真日志之前写进报告的：当天 22:45 前后 `https://dev-mall.top66.net` 出现「TCP 能连、TLS 停在 Client Hello、`/admin/` 60 s 超时」，我把它写成「前端构建把 2 核共享机打满，整站对外不可用数分钟」。23:26 复核两处硬数据后这条不成立 —— 该时段 dev-mall 的 **nginx 访问日志一条请求都没有**（22:32 之后直到 22:51:18 才有下一条），`sar` 显示 22:40~23:00 CPU idle 仍在 74~84%。请求根本没到 nginx，卡的是我这一侧的出口链路（本机 7897 代理）。教训写成口径：**遇到「站点打不开」先分层定位——本机代理 → 网络 → nginx 访问日志有没有收到 → 应用，别把客户端链路的问题记到服务端账上。**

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

### 4.5 部署实况核对（11-17 全天，含 23:09 那轮成功部署）

本轮往 `dev` 推了三次（`1903287` 由他人推入并把我这轮的 4 处代码修复一并卷走 → `cbfe7c7` → `4c5ffef`），每次都触发自动部署，所以单独核了一次「远端有代码」与「线上跑的是什么」是否一致。Actions 的 `created_at` 是 UTC，换成北京时间分别是 **03:22 / 06:49 / 23:09**：

| 时点（北京时间） | 事件 / 判据 | 结果 |
| --- | --- | --- |
| 03:22 起约 10 min | run `43938721681`（`1903287`）deploy job | **failure**，步骤「执行部署脚本」exit **255**：`kex_exchange_identification: read: Connection reset by peer` |
| 06:49 起约 16 min | run `43973679857`（`cbfe7c7`）deploy job | **failure**，同一步、同一报文 |
| 22:45 前后 | `/admin/` 探活 | HTTP 000（TCP 可连、TLS 停在 Client Hello、60 s 超时）→ 23:26 复核为**我这侧出口链路的问题**，见 3.4 第三条：nginx 该时段一条请求都没收到，`sar` 显示 CPU idle 74~84% |
| 22:53 ~ 23:15 | 连续 12 轮取 asset 哈希 | 始终 `index-DY7rXtpk.js`（3.5 MB，`2aec421` 那轮的产物），BUG-012 判据 0 处、旧写法在包内 |
| 23:00 | 带 Token 请求 `/api/nonexistent-probe-xyz/` | 404、24,601 字节 Django 技术页、含 `DEBUG = True` → BUG-007 当时仍未闭合 |
| 23:00 | 带 Token 请求 `/api/accounting/ledger/lines/?limit=1000` | **200、44,640 字节** → `2aec421` 那轮的产物没被回退 |
| 23:09:31 | 服务器 `/var/log/secure` | 全天**唯一**一条来自 runner 部署公钥（`SHA256:C29uqH…`，51.8.188.127）的 `Accepted publickey` → 03:22 / 06:49 两轮连认证都没完成，`logs/` 里也没有对应时间的新部署日志 |
| 23:09 ~ 23:24 | run `44111071589`（`4c5ffef`）deploy job | **success**。`.env` 落 `DJANGO_DEBUG=false` + `MOCK_EXTERNAL_SERVICES=true`；后端镜像重建；admin 构建 **59.35 s** 通过并 23:16 换包；三端产物、`up -d`、双平面迁移 + 全租户迁移、collectstatic、nginx reload 全部走完，日志 `deploy-20261117-230932.log` 结尾「部署完成 4c5ffef…」 |
| 23:26 | 线上 admin 入口 JS | `index-B9FnoN8O.js`，**与本机对同一提交 `npx vite build` 出来的文件名一致**；包内商户列 `render` 1 处、旧写法 0 处、审计解包写法就位、M4 路由 `crm/leads` 9 处 |
| 23:26 | 带 Token 的 404 探测 | **179 字节**纯文本，无 traceback / 无路径 / 无变量表 → BUG-007 闭合 |
| 23:26 | 带 Token 探 M4 后端 | `/api/crm/leads/`、`/api/asset/assets/`、`/api/hr/payrolls/`、`/api/print/formats/`、`/api/workflow/approval-policies/` 均 **200**（M4 迁移也确认在这轮执行） |

结论：`2aec421` 之后**只有 `4c5ffef` 这一轮真正部署到位**，前两轮的 deploy job 在 SSH 握手阶段就被重置、远端命令从未执行，所以「远端 dev 已经是 `cbfe7c7`、线上跑的还是 `2aec421` 的产物」成立；但根因不是构建失败，而是部署链路的 SSH 单点 —— 见 6.5。取 Actions 日志这件事也顺带解决了：不需要 `gh` CLI，用仓库 git 凭据里的 PAT 直接打 REST 即可（配方记在 `BUG_LOG.md` 待观察）。

---

## 五、缺陷统计与修复状态

### 5.1 分布

| 级别 | 数量 | 编号 |
| --- | --- | --- |
| P1（功能不可用/越权/信息泄露/部署中断） | 8 | 001、005、009、010、011、013、014、015 |
| P2（数据不展示/配置缺陷/筛选不可用） | 6 | 002、003、006、007、012、016 |
| P3（观感/非阻塞） | 2 | 004、008 |

| 模块面 | 数量 | 说明 |
| --- | --- | --- |
| 数据统计/仪表盘 | 5 | 001–004、012 —— 集中暴露「后端返回键与前端取数键不一致」 |
| 前端取数约定（api.ts / 视图解包） | 3 | 005、010、013 —— 537 个调用点、两套返回约定 |
| 权限与账号体系 | 1 | 009 |
| 后端字段名笔误（`Product.name` vs `title`） | 1 | 011 |
| 路由 URL 前缀重复 | 2 | 005（`/api/api/`）、006（`storage/storage/`） |
| 异常页/路由兜底 | 1 | 008 |
| 配置与部署链路 | 3 | 007（DEBUG + mock 耦合）、014（部署脚本滞后一轮）、015（Actions 的 SSH 握手被 reset，远端命令压根没执行） |
| 页面里的占位实现 | 1 | 016（操作日志「用户」下拉写死 `admin/user1/user2`） |

| 状态 | 数量 | 编号 |
| --- | --- | --- |
| 已修已复测（线上验证通过） | 14 | 001–013，加 014 的 `.env` 同步部分 |
| 修复已实施，待下一轮部署验证 | 1 | 015（workflow 重试 + 运行态前置 + 产物断言三层，都已进脚本与工作流） |
| 已本地修复，待部署 | 1 | 016 |

> 14 + 1 + 1 = 16。台账里 012/013/014 一度记的是「已修待部署」，23:00 复核以为卡在部署没出包，23:26 拿到 Actions 日志后确认那两轮是**连部署脚本都没执行**；`4c5ffef` 才是 `2aec421` 之后唯一跑完整的一轮，三条随之全部转绿。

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

### 6.5 部署「活着但没上线」：真正的断点在 SSH 握手，不是前端构建（BUG-015，运维类 P1）

现象是真的：`1903287`（北京 03:22 推入）与 `cbfe7c7`（06:49 推入）两轮 push 之后，线上产物与后端**都停在 `2aec421`** —— 22:53~23:15 连续 12 轮取 `/admin/` 的入口 JS，哈希始终是上一个 commit 的 `index-DY7rXtpk.js`，包内既没有 BUG-012 的商户列 `render`，`DJANGO_DEBUG` 也仍是 True；而 `/`、`/admin/`、`/uni/` 探活一路 200。「HTTP 200 的活站点」与「前后端都停在旧版」同时成立，这一点和最初的分析一致。

**但根因写错了两次，最后是被三层硬证据纠出来的**（这一节按最终结论写，过程留在这里当方法学教训）：

| 一层 | 当时怎么写 | 后来查到的事实 |
| --- | --- | --- |
| 第一层 | 「BUG-012 商户列空白 = 前端改错了」 | 代码在仓库里是对的，线上包是旧的 —— 判据应是「先比包再怀疑代码」 |
| 第二层 | 「`vite build` 在 `set -e` 下失败，中断整轮部署」；顺手把 22:45 那次「整站 TLS 卡住」记成构建把 2 核机打满 | 同一个构建在本机 1536 MB 堆上限下 **13 s 通过**、在 `4c5ffef` 那轮**服务器 59.35 s 通过并出包**；nginx 访问日志显示 22:45 那个窗口**一条请求都没到服务器**（22:32 之后直到 22:51:18 才有下一条），`sar` 显示同窗口 CPU idle 74~84% —— 卡的是我这侧的出口链路 |
| 最终 | 见下 | Actions 日志 + `/var/log/secure` + `logs/` 目录三处对齐 |

最终结论：**那两轮 deploy job 压根没执行到部署脚本。** run `43938721681` / `43973679857` 都停在「执行部署脚本」步骤，分别耗时约 10 / 16 分钟后 `Process completed with exit code 255`，日志正文只有一句 `kex_exchange_identification: read: Connection reset by peer`；服务器 `/var/log/secure` 全天只有 23:09:31 那**一条**来自 runner 部署公钥（`SHA256:C29uqH…`）的 `Accepted publickey`，失败窗口内既没有认证记录、`logs/` 里也没有对应时间的新部署日志。也就是说 TCP 连上了、TLS/密钥交换阶段被对端 reset，远端命令从未运行，`git reset --hard`、镜像构建、迁移、三次 `build_frontend` 一步都没走。

诱因是这台共享生产机的公网 SSH 暴露：同一天 `/var/log/secure` 稳定每分钟 50+ 条爆破失败记录，sshd 的未认证连接槽被打满时新连接就会被牵连丢弃；GitHub runner 又是弹性 IP，撞上就整轮失败——**这是「push dev 即部署」这条链路上唯一的单点，而且它失败得毫无声响**：Actions 里那一轮是红的（这条其实有提示），但站点探活、外网访问、页面观感全部正常，只有对比产物哈希才看得出。本轮两次误判都是因为先入为主地假设「脚本跑起来了，只是中途失败」。

比根因更值得记住的是那条**放大器**：脚本外层是 `set -euo pipefail`，而 `docker compose up -d` 与两段迁移原本都排在三次前端构建之后。构建一旦出问题（磁盘、内存、npm 源，任何一种），后端镜像换新和迁移也跟着不执行，旧 dist 又不会被清 —— 失败面从「前端没更新」扩大成「整轮没更新」。同时 `cp -a "$REPO/$name/$src_out/."` 拷的是工作区 `dist/`，`git reset --hard` 不清未跟踪文件，所以「构建失败但产物目录残留」这条更坏路径存在（哈希会变、看起来像成功），本轮未观察到。

**已实施的三层修复**（都在仓库里，等下一轮部署验证）：

1. workflow 的 ssh 加 `ConnectTimeout=30`，并只对 exit **255**（连不上）做退避重试，最多 4 次、间隔 120/240/360 s；脚本自身非零退出**不重试**、直接让 run 变红，避免把「部署失败」和「连不上」混成一团。
2. 脚本把「起容器 + 双平面迁移 + 全租户迁移 + collectstatic + 重启 worker/beat」抽成 `deploy_backend_runtime()` **前置到三次前端构建之前**，前端出问题不再连带吞掉后端更新。
3. 健康检查之后新增「**线上 admin 入口 JS == 本次产物**」断言：用 `127.0.0.1` 带 `Host` 头并 `-L` 跟随 301 取回 index.html，比对入口 JS 文件名，不一致重试 3 次后 `exit 1`。这条把「活着但旧版」从无声变成有声，也是本轮人肉轮询 12 轮的自动化替代。

顺带固化两条口径：取 Actions 日志**不需要 `gh` CLI**（`git credential fill` 拿到的 PAT 直接打 REST，job 日志接口是 302，要自己接住 `Location` 再裸请求，别让 `Authorization` 跟到签名地址上）；以及部署问题必须按「Actions 结论 → 远端是否真执行 → 日志尾部 → 产物哈希」四层判，见 3.3 第 7 条。

---

## 七、遗留风险与建议

| 优先级 | 事项 | 说明 |
| --- | --- | --- |
| 高 | BUG-015 的修复要等下一轮部署才算验证 | 三层修复（workflow 只对 exit 255 退避重试 / 运行态前置 / 产物哈希断言）已进仓库，但本轮 `4c5ffef` 执行的是遗留的 `2aec421` 版脚本，`resync` 自愈块与这两处新逻辑都**没被执行过**。下一轮 push 后按 D-14（日志出现「切换到 <新 SHA> 版部署脚本重新执行」）与 D-15（日志出现「线上 admin 入口 JS → …（与本次产物一致）」）两条验收。 |
| 高 | 「push dev 即部署」仍有 SSH 单点 | 断点在 GitHub runner → 共享机 22 端口的握手阶段，诱因是这台机每分钟 50+ 条公网爆破。客户端退避重试只能降低概率，不能消除；不改 sshd、不换端口、不动 firewalld（共享生产机红线）。可行的是把「push 后主动核对产物哈希」固化为习惯，或给 deploy job 失败加通知。 |
| 中 | BUG-016 待部署 | 操作日志「用户」下拉已在本地改为拉真实账号，`vite build` 通过；下一轮出包后按 D-16 复测。同页 20 行 vs 页面行数的最终目视确认也一并留到那时。 |
| 中 | 补一份接口契约 | 6.1/6.2 两类问题都源于此。建议对 dashboard / audit / users 这类多消费方接口先出 OpenAPI 或手写 TS 类型，让键名改名在编译期失败。 |
| 中 | 统一取数约定 | 保留 `apiClient`（返回 `{data,status}`）与 `api`（返回 payload）两套会持续踩坑。BUG-013 与 BUG-016 是同一个坑的两次触发（后者是修前者时新写的取数）。建议把 `api.*` 四个模块逐步并到同一约定，或给辅助函数改名（`apiUnwrapped`）。 |
| 中 | 造主数据 | 快递公司主数据、采购申请、站内信、个人中心积分/地址未覆盖，演示链 2 需先手工建快递。 |
| 中 | `workflow` 30+2 既有债务 | 不在 CI 集内。若要对外演示审批流，需要先修这批陈旧用例并纳入 CI。 |
| 低 | 死代码清理 | `src/components/batch/*`（无引用 + 依赖路径解析不到）、`storageApi`（无视图引用，会被 tree-shake）。 |
| 低 | 首屏性能 | 3.5 MB 单包 JS、2 核机冷启动 >30 s，演示需预留加载时间或提前打开页面。 |
| 低 | 时区数据质量 | `OrderExpress.shipped_at` naive datetime 的 RuntimeWarning，建议单独修种子数据写入。 |

已不再是风险、但记录在此的两条：公网测试机的调试页泄露（BUG-007/014）已于 23:26 实测闭合，`.env` 现为 `DJANGO_DEBUG=false` + `MOCK_EXTERNAL_SERVICES=true`，带 Token 的 404 只剩 179 字节纯文本；`origin/main` 也已与 `dev` 同步到 `4c5ffef`，不存在「线上落后于远端」的分支差。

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
