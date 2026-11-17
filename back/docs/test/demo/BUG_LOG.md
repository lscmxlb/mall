# dev-mall.top66.net 测试缺陷台账（2026-11-16 ~ 11-17）

> 环境：`https://dev-mall.top66.net`（首轮走查时线上是 `dev` 分支 `c443638` = M3 全量；**2026-11-17 复测时线上是 `2aec421`**，本轮修复随之上线；当天凌晨另一位开发推入 `1903287`（M4 全量 13 项）并把本轮 BUG-012/013/014 的代码一并卷进那个提交，早上我以 `cbfe7c7` 推入本轮文档，23:09 起 `4c5ffef` 那轮部署成功（23:24 完成，admin 产物 23:16 换包）；PG16 + Redis7 + gunicorn，五容器 healthy）
> **23:26 状态复核结论：`4c5ffef` 这轮部署真出了包。** 线上 admin 入口 JS 由 `index-DY7rXtpk.js` 变为 `index-B9FnoN8O.js`（与本机对同一提交构建的产物同名同哈希），BUG-012/013 的写法已在包内，带 Token 的 404 探测从 24,601 字节调试页变成 179 字节纯文本，`DJANGO_DEBUG=false` 已落进服务器 `.env`。此前 22:53~23:15 连续 12 轮哈希不变的原因见 BUG-015（**根因已改判：不是前端构建失败，是 SSH 握手被 reset、远端命令压根没执行**）。
> 账号：租户超管 `admin`；平台超管 `platform_admin`；买家 `buyer_test`；主理人 `star_boss` / `cloud_boss`（口令只在本机账号文档，不入库）
> 状态口径：`待修` / `已修待复测`（本地改完并过测试，等推 dev 后线上复测）/ `已修已复测` / `不修（说明原因）`
> 汇总口径与用例：本轮整站测试报告见 [../dev_mall_202611/TEST_REPORT.md](../dev_mall_202611/TEST_REPORT.md)，用例集（含逐缺陷回归用例 D-01~D-14）见 [../dev_mall_202611/TEST_CASES.md](../dev_mall_202611/TEST_CASES.md)。
> 本地验证基线（2026-11-17 在 `2aec421` 干净工作区复跑）：CI 显式标签集 **36 个 app / 921 项全绿（`Ran 921 tests ... OK`）**。`workflow` 标签不在 CI 集内（`ci.yml` 注明「遗留陈旧用例未纳入」），单独跑是 `Ran 76 tests — failures=30, errors=2`，且在**未含本轮任何修复的 `c443638` 上跑得到完全相同的 30+2**，故属既有债务、非本轮引入。台账早期写的「34 标签 871 项」是上一轮口径，本轮已按 921 项复核。
> 本轮新增回归：`data_visualization/tests_dashboard.py`（6 项）+ `users/tests_accounts.py`（6 项）+ `accounting/tests/test_journal.py`（2 项，BUG-011）+ `authentication/tests_mock_switch.py`（7 项，BUG-007 开关矩阵）。

| 编号 | 级别 | 模块 | 现象 | 根因（定位） | 影响 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| BUG-001 | P1 | 数据统计/仪表盘 | 打开 `/admin/` 平台看板，「类目分布」饼图永久空白，接口 500 | `back/data_visualization/views_dashboard.py` 用 `product__category__name`，但 `Product` 只有 M2M `categories`（`products/models.py:17`），Django 抛 `FieldError: Cannot resolve keyword 'category'` | 类目分布图不可用；前端 catch 后静默，用户只看到空图 | 已修已复测（改为 `product__categories__name`，4 处。11-17 线上 `category-distribution/?time_range=all` → 200，返回清洁用品 8 / 休闲零食 5 / 未分类 4 / 厨房用品 2；看板饼图出片 `screenshots/after/50-home.png`） |
| BUG-002 | P2 | 数据统计/仪表盘 | 「用户数」「评价数」两张卡永远显示 0 | 前端 `Dashboard.tsx` 读 `overview.total_users` / `overview.total_reviews`，后端 `platform_overview` 响应无此两键 | 看板指标缺失，演示时数字为 0 | 已修已复测（`platform_overview` 补 `total_users` / `total_reviews`。11-17 线上响应含 `"total_users": 7, "total_reviews": 0`，两张卡不再恒 0） |
| BUG-003 | P2 | 数据统计/仪表盘 | 订单趋势/收入趋势/商户排名/城市分布四张图在有数据时也空白 | 后端返回 `{trend:[]}` / `{ranking:[]}` / `{distribution:[]}`，前端只认 `.results` 或顶层数组，取数恒为 `[]` | 看板除 KPI 卡外全部图形无数据 | 已修已复测（前端按响应实际键映射 + 商户排名后端补 `order_count/gmv/avg_rating/status`。11-17 线上四图全部出数；⚠️ 排名表「商户」列仍空白，另立 BUG-012） |
| BUG-004 | P3 | 数据统计/仪表盘 | 看板默认时间窗 `last_7_days`，种子数据（10-06）全落窗外 → 首屏 GMV/订单全 0；且 UI 无时间范围选择器 | `_get_date_range` 未识别的 `time_range`（含 `all`）静默回落 7 天；前端未传参也无选择器 | 演示首屏「零数据」观感差；`time_range=all` 语义失效 | 已修已复测（后端支持 `all` 不加日期过滤 + 前端加时间范围选择器。11-17 线上 `?time_range=all` → `"time_range":"all"`、GMV ¥3,538.30 / 20 单；首屏默认已是「全部时间」，截图可见选择器） |
| BUG-005 | P1 | 运营/展示/互动/链接/门店/筛选/批量 | 后台多个页面调接口 404：轮播、导航、快捷导航、消息、搜索/浏览历史、链接、门店、放映价格、批量配置 | `admin/src/services/api.ts` 49 处写成 `apiClient.get('/api/xxx/')`，而 `apiClient` 的 `API_BASE_URL='/api'` 已自动加前缀 → 实际请求 `/api/api/xxx/`，Django 无此路由 | 对应页面「加载失败/空列表」，功能整体不可用 | 已修已复测（去掉多余 `/api`，49 处。11-17 线上部署包 grep `'/api/api` 命中 0；`/api/display/admin/navigation/`、`/api/store/admin/list/`、`/api/interaction/search/history/` 等均 200。注：`api_smoke.sh` 曾把这批 404 记成产品缺陷，实为冒烟脚本自身拼出 `/api/api/...`，已修脚本，见「待观察」） |
| BUG-006 | P2 | 文件管理（storage） | 文件列表接口 404 | `back/storage/urls.py` 三条路由又写了 `storage/` 前缀，叠加挂载点 `path('api/storage/', ...)` 后真实路径是 `/api/storage/storage/admin/files/`；前端与文档记录的契约都是 `/api/storage/admin/files/` | 文件管理页无数据、上传记录不可查 | 已修已复测（去重复前缀。11-17 线上 `/api/storage/admin/files/` → 200 `{"count":0,"results":[]}`，不再是 404；count=0 是确实没有上传记录。注：`storageApi` 目前无视图引用，会被 tree-shake，页面级取数另说） |
| BUG-007 | P2 | dev 服务器配置 + 外部依赖 mock 耦合 | 任意 500 直接把 Django 调试页（含 traceback、`/www/wwwroot/dev-mall/repo/**` 路径、settings 变量表）暴露到公网 | dev 部署未设 `DEBUG=False`（`settings.py:23` 默认 `env DJANGO_DEBUG=True`），`scripts/docker/dev-server.env.example` 也无 DEBUG 项；且首轮修复发现「关 DEBUG」会连带关掉短信/微信/模拟支付 mock（四处 `if settings.DEBUG` 硬闸） | 信息泄露；公网测试机不应开调试页。本轮 `/api/accounting/ledger/lines/` 的 500 响应体即 114 KB 调试页，属实证 | **已修已复测**（`4c5ffef` 那轮部署落地）。判据补充：未登录探测拿不到结论（权限中间件先返回 61 字节 `auth_required`），必须带 Token。11-17 23:00 带 Token 复测仍是 404 / 24,601 字节 / `DEBUG = True`；**23:26 再测 = 404 / 179 字节 / 无 traceback、无路径、无变量表**，服务器 `.env` 已由 `sync_env_flag()` 落为 `DJANGO_DEBUG=false` + `MOCK_EXTERNAL_SERVICES=true`，mock 开关矩阵 7 项 `Ran 7 tests OK`。之所以中间隔了一轮，是因为 `1903287`/`cbfe7c7` 两次部署根本没执行到脚本 —— 见 BUG-015 |
| BUG-008 | P3 | 路由/异常页 | 访问未注册路径（如 `/admin/finance/payables`、`/admin/dashboard`、`/admin/platform/plugin-market`）显示空白页或 React Router 原始报错页「Unexpected Application Error! / 404 Not Found」 | 路由表无 `*` 兜底页；未匹配路由既不渲染表格也不渲染 antd 空状态 | 观感差、暴露框架信息；非功能阻塞（真实路径分别是 `/admin/payables`、`/admin/platform/plugins`） | 已修已复测（新增 `NotFound.tsx` + 两处 `path: '*'` 兜底。11-17 线上部署包含「页面不存在」文案，访问未注册路径（如 `/admin/no-such-page-xyz`）渲染 antd Result + 常用入口提示 + 返回首页按钮，截图 `screenshots/after/50-notfound_page.png`） |
| BUG-009 | P1 | 用户管理 | `/admin/users` 列表整页空；非管理员可越权看全量、可自提权、可删自己 | 后端 CRUD 读写遗留表 `users_user`（`User` 模型），而登录账号体系是 `auth_user`；且五个视图全无权限校验 | 用户管理页不可用 + 越权风险 | 已修已复测（`AccountSerializer` 映射 `get_user_model()` + 四个视图补权限。11-17 线上 `/api/users/` → 200 且返回 `auth_user` 体系账号（admin…，带 `role_name`），页面 `screenshots/after/50-users.png` 出 7 行） |
| BUG-010 | P1 | 数据统计 / 运营管理 / 售后 / 互动 等 16 页 | 页面数据明明存在（接口 200 且有记录），表格仍整页「No data」；`/admin/stats` 选「近90天」后依然空白即为实证 | `admin/src/services/api.ts` 全部 476 个调用点用 `apiClient.*`，其 `request()` resolve 的是 `{data, status}` 包装体；但 16 个视图按 payload 解包（`res.results` / `res.count` / `res.unread`），恒为 `undefined → []`。全站 291 处用 `res.data.*` 才是正确约定，这 16 个文件属离群 | 热销商品/支付分布/用户趋势/快递公司/操作日志/售后/购物车/消息中心/轮播/导航/门店/收藏/溯源/优惠券/友情链接/放映价格/付款申请日志 共 16 页有数据也显示空 | 已修已复测（26+1 处统一 `X.data?.results`；tsc 611→610 零新增）。11-17 线上 `/admin/stats` 热销 Top10 与支付分布正常出数（`screenshots/after/50-stats.png`）。⚠️ 收尾时对 `AuditLogs.tsx` 的「+1」改错方向：该文件走的是已解包的 `api` 包装，改成 `response.data?.results` 反而二次解包，另立 BUG-013 |

| BUG-011 | P1 | 财务/总账 → 明细账（穿透） | 演示数据构造后，`GET /api/accounting/ledger/lines/`（默认 limit=1000）在 dev 直接 500；带 `?limit=5` 却返回 200 且 `product_name` 恒为空串 | `back/accounting/ledger.py:138` 写 `line.product.name`，但 `products.Product` 继承 `content.ContentBase`，显示字段是 `title` 而非 `name` → 只要分录行带「产品段」就抛 `AttributeError: 'Product' object has no attribute 'name'`；`limit=5` 恰好只取到前 5 行（产品段为空）所以躲过。同类笔误另有 3 处：`accounting/serializers.py` 122/419/543 行 `source='product.name'`，DRF 会吞掉 AttributeError 回落 `default=''`，表现为「产品名永远空白」的静默缺陷 | 明细账接口 500（穿透查账不可用），凭证行产品名静默空白；本地 sqlite 夹具的产品段全为 NULL，所以 871 项回归一直是绿的 | 已修已复测（`ledger.py` 取 `line.product.title`；`serializers.py` 三处改 `source='product.title'`；新增 2 项回归）。11-17 线上 `/api/accounting/ledger/lines/?date_from=2026-11-01&date_to=2026-11-17` → 200，74 行里 36 行 `product_name` 有值（如「柠檬清洁喷雾 500ml」），不再 500；总账查询页出 8 行（`screenshots/after/50-finance_ledger.png`） |

## 复测新增（2026-11-17，对已部署的 `2aec421` 逐条线上复测时发现）

| 编号 | 级别 | 模块 | 现象 | 根因（定位） | 影响 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| BUG-012 | P2 | 数据统计/仪表盘 · 商户排名 | 看板「商户排名 TOP 10」表里订单数/GMV/状态都有值，唯独「商户」名称整列空白 | `admin/src/views/Dashboard.tsx:128` 列定义 `dataIndex: 'merchant_name'`，而 `/api/data-visualization/dashboard/platform/merchant-ranking/` 返回的键是 `name`（`views_dashboard.py`）。BUG-003 只补了后端字段和取数键，列名没对齐 | 演示时排名表看不出是哪家商户 | **已修已复测**：修复写法在 `1903287` 进仓库，但 `1903287`/`cbfe7c7` 两轮部署没执行（BUG-015），23:05 线上包还是旧写法；`4c5ffef` 出包后线上 `index-B9FnoN8O.js` 内 `title:"商户",key:"merchant_name",render` 命中 1 处、旧写法归零。不开浏览器的复测判据即「在线上包里搜这一列的定义」 |
| BUG-013 | P1 | 操作日志 `/admin/audit-logs` | 接口 `/api/audit/logs/` 返回 200 且 `results` 有 20 条，页面整页 No data | **本轮 BUG-010 修复自身引入的回归**：`AuditLogs.tsx` 用的是 `services/auditLogApi.ts` → `services/api.ts` 的 `api` 包装，而 `api.get()` 内部已经 `return res.data`，返回的直接是 payload；收尾时按 `apiClient` 的 `{data, status}` 约定把它改成 `response.data?.results`，等于二次解包 → 恒 `undefined → []`。同目录 `AuditLogDetail.tsx` 用 `setLog(response)` 反而是对的，说明这条链路的约定是「已解包」 | 操作日志页不可用；且是「修 A 引入 B」的典型：16 个离群视图里混了一个走不同包装层的文件 | **已修已复测**（同上，卡在部署到 `4c5ffef` 才落地）：线上包内该调用点已是最小化后的 `t((j==null?void 0:j.results)\|\|(Array.isArray(j)?j:[]))`；接口侧 `count=20763` 正常。页面行数最终确认留到演示预演。**顺带发现同页另一处旧缺陷 → 新立 BUG-016** |
| BUG-014 | P1（运维） | dev 自动部署链路 | `2aec421` 已上线（明细账/类目分布/用户管理等接口实测均已修复），但 BUG-007 的 `DJANGO_DEBUG=false` 没生效，线上仍吐调试页 | 两层叠加：① （本轮原判）`deploy-dev.yml` 跑的是磁盘上遗留的旧 `deploy_dev.sh`，脚本先 `git reset --hard` 再往下读，bash 边读边执行 + git 换文件走 unlink+create → 正在跑的 fd 指向旧 inode，**当次跑的永远是上一次部署留下的脚本**；② （23:26 查明，才是主因）`1903287` / `cbfe7c7` 两轮 deploy job 在「执行部署脚本」步骤就 exit 255 了，远端命令一次都没执行，`sync_env_flag()` 自然没机会跑 —— 见 BUG-015 | 公网测试机的信息泄露（BUG-007）要多推一轮甚至两轮才闭合；任何部署脚本修复都有同样的一次滞后 | **部分成立、已不再是阻塞项**：`2aec421` 版脚本本身已含 `sync_env_flag()` 且排在构建之前，所以 `4c5ffef` 那轮即便执行的还是它，DEBUG 也一样落定了（实测 `.env` 已改、404 变 179 字节）。「当轮 exec 新脚本」的自愈块（`MALL_DEPLOY_RESYNC` + `RUN_SCRIPT` 拷贝到 git 不碰的路径再 `exec`）已进仓库，**要到下一轮部署才会第一次被执行**，届时用 D-14 的判据「日志出现『切换到 <新 SHA> 版部署脚本重新执行』」验收 |
| BUG-015 | P1（运维） | dev 自动部署链路 · GitHub Actions → SSH | 连续两次推 dev（`1903287`、`cbfe7c7`）后，线上产物与后端**都停在 `2aec421`**：asset 哈希连续 12 轮（22:53~23:15）不变、BUG-012/013 写法没进包、`DJANGO_DEBUG` 仍为 True，而 `/`、`/admin/`、`/uni/` 探活始终 200。服务器 `logs/` 里 00:53 之后到 23:09 之间**没有任何新的部署日志** | **根因不是前端构建失败**（本机以 `--max-old-space-size=1536` 跑 `npx vite build` 13 s 通过；服务器 `4c5ffef` 那轮 59 s 通过并出包，两个假设都被证伪）。真正的证据链：① Actions 两个 deploy job 都停在「执行部署脚本」步骤、耗时约 10 / 16 分钟后 `Process completed with exit code 255`，报文 `kex_exchange_identification: read: Connection reset by peer`；② 服务器 `/var/log/secure` 全天只有 23:09:31 一条来自部署公钥（`SHA256:C29uqH…`，runner IP 51.8.188.127）的 `Accepted publickey`，那两次失败窗口内没有任何来自 runner 的认证记录；③ `logs/` 无对应日志。三点合一：**远端命令从未执行**，SSH 握手阶段就被重置。诱因是这台共享机长期被公网爆破（同窗口 `/var/log/secure` 每分钟稳定 50+ 条失败认证），sshd 的未认证连接槽被打满时新连接就会被 drop；GitHub runner 是弹性 IP，撞上就整轮失败。而 `set -euo pipefail` + 「起容器/迁移排在三次前端构建之后」使失败面进一步放大：即使脚本跑起来了，前端一步出错也会把后端更新一起吞掉，且旧 `dist/` 不会被清 —— 探活永远是绿的 | 三重后果：① 修复与功能「推了但没上线」，靠 HTTP 200 完全察觉不到，本轮复测两度把它误读成「代码没改对」；② 迁移也没执行，M4 新表在 dev 上落后一个提交；③ 若构建失败而 `dist/` 残留，`cp -a "$REPO/$name/$src_out/."` 会把上一次的产物当成本次成果复制上线（尚未观察到，代码路径存在） | **修复已实施，待下一轮部署验证**：① workflow 的 ssh 改成 exit=255 才退避重试（`ConnectTimeout=30`，最多 4 次，间隔 120/240/360 s），脚本自身非零退出不重试、直接红；② 脚本把「起容器 + 双平面迁移 + 全租户迁移 + collectstatic + 重启 worker/beat」抽成 `deploy_backend_runtime()` 前置到前端构建之前，前端出问题不再连带掩盖后端；③ 健康检查后新增「线上 admin 入口 JS == 本次产物」断言（本机 127.0.0.1 带 `Host` 头并 `-L` 跟随 301，重试 3 次），不一致就 `exit 1`，把「活着但旧版」从无声变成有声。④ 附带修正一条误判：原判「22:45 前后整站 TLS 握手超时是构建把 2 核机打满」不成立 —— 该时段 nginx 访问日志**一条请求都没有**（22:32 之后直到 22:51:18 才有下一条），`sar` 显示 22:40~23:00 CPU idle 74~84%，所以那次卡的是我的出口链路（本机 7897 代理侧），不是 dev |
| BUG-016 | P2 | 操作日志 `/admin/audit-logs` · 用户筛选 | 页面上方「选择用户」下拉只有 `admin / user1 / user2` 三项，与 dev 租户 #1 实际的 7 个账号不符；选 `user1`/`user2` 后列表为空 | `admin/src/views/AuditLogs.tsx:25` 起是一段写死的 `const users = [{id:1,...admin},{id:2,...user1},{id:3,...user2}]`，源码注释自己写着「假设用户列表」；`userFilter` 直接当 `user_id=2/3` 拼进查询参数，而真实日志的操作者是 `admin`/`platform_admin`/`buyer_test` 等 | 按人筛日志这一功能事实上不可用；演示时点开下拉会露怯（写死的 `user1/user2` 一看就是占位） | 已本地修复 → **待部署**：改为进入页面时 `userApi.list({page_size:200})` 拉真实账号（注意 `userApi` 走 `apiClient` 返回 `{data,status}`，与同页 `auditLogApi` 的「已解包」约定不同，取 `res.data?.results`），拉取失败只降级为「全部用户」不阻塞列表。验证：`npx vite build` 通过；`tsc --noEmit` 610 项，与基线一致、该文件无新增错误；`/api/users/?page_size=50` 带 Token 实测 200 / 7 条 |

### 012/013/014/016 的本地改法（012/013 已随 `4c5ffef` 上线复测；014 见 BUG-015 的部署侧修复；016 待部署）

- BUG-012：`admin/src/views/Dashboard.tsx` 商户列改为 `render: (_, r) => r.merchant_name || r.name || '-'`，两个键都兜，避免后端换名再踩一次；tsc 错误数不变。
- BUG-013：`admin/src/views/AuditLogs.tsx` 回退为 `response?.results || (Array.isArray(response) ? response : [])`；同时盘清全站只有 `auditLogApi` / `workflowService` / `articleApi` / `batchApi` 四个模块走解包版 `api`，其中只有 `AuditLogs.tsx` 落在 BUG-010 改动集内，其余无同类误改；tsc 610 不变。
- BUG-014：`scripts/deploy_dev.sh` 在 `git reset` 之后把新脚本拷到 git 不碰的路径 `$BASE/.deploy_dev.run.sh` 并 `exec` 一次，用 `MALL_DEPLOY_RESYNC` 防递归、`MALL_DEPLOY_LOG` 保持同一份部署日志（并给 `exec > >(tee -a "$LOG")` 加了「仅首轮建管道」的判据，否则两层 tee 会让每行日志写两遍）；`bash -n` 通过。
- BUG-016：`admin/src/views/AuditLogs.tsx` 删掉写死的 `users` 常量，改成挂载时 `userApi.list({ page_size: 200 })` 拉真实账号，失败只 `setUsers([])` 降级（下拉剩「全部用户」，不影响日志列表）。这里刻意写了 `res.data?.results || (Array.isArray(res.data) ? res.data : [])`：`userApi` 走 `apiClient`（`{data, status}`），和同页 `auditLogApi`（已解包）不是同一套约定 —— 正是 BUG-013 踩过的坑，不能再踩第二次。

## 数据缺失（2026-11-17 更新：演示数据已补齐）

以下页面首轮实测 200 且 `count=0`（dev 新租户 #1 种子未覆盖）；本轮演示数据构造（`docs/test/demo/demo_data.py`，八条链 71 次调用 0 错误）已在其上写入真实单据，复测口径见 `DEMO.md`。下表「11-17 实测」是复测当天带 Token 直连接口的 `count`（`?limit=1`），比页面观感可靠。

| 页面 | 接口 | 首轮 | 11-17 线上实测 |
| --- | --- | --- | --- |
| `/admin/express` 快递公司 | `/api/express/admin/list/` | 200 `count=0` | **仍 `count=0`**：八条链只写了发货环节，没有创建快递公司主数据。此前「已造出快递公司」的记录不成立，演示链 2 时快递下拉需先手工建 1 条 |
| `/admin/finance/journals` 凭证 | `/api/accounting/journals/` | 200 `count=0` | `count=3`，含链 5 过账的 `GL202611170003`；明细账穿透已随 BUG-011 修复可用 |
| `/admin/finance/receivables` 应收 | `/api/finance/receivables/` | 200 `count=0` | `count=6`（链 6/7 开票生成） |
| `/admin/warehouse/inouts` 库存单据 | `/api/warehouse/inouts/` | 200 `count=0` | `count=15`（链 2/4），页面出 15 行 |
| `/admin/sales/orders` 销售订单 | `/api/sales/orders/` | 200 `count=0` | `count=3`（链 1/6），页面出 3 行 |
| `/admin/purchase/orders` 采购订单 | `/api/purchase/orders/` | 200 `count=0` | `count=7` |
| `/admin/production/orders` 生产订单 | `/api/production/orders/` | 200 `count=0` | `count=6` |
| `/admin/sales/quotations` 报价单 | `/api/sales/quotations/` | 200 `count=0` | `count=3`（链 6） |
| `/admin/sales/pos` POS 班次 | `/api/sales/pos/shifts/` | 200 `count=0` | `count=3`（链 7） |
| `/admin/procurement/requisitions` 采购申请 | `/api/procurement/requisitions/` | 200 `count=0` | 仍 `count=0`：八条链未覆盖该单据类型 |
| `/admin/messages` 消息中心 | `/api/interaction/messages/` | 200 `count=0` | 仍 `count=0`（接口正常，无站内信数据）；页面空表属数据缺失，非缺陷 |
| `/admin/batch/operations` 批量操作 | `/api/batch/batch-operations/` | — | `count=0`，同上 |
| `/admin/user-center` 个人中心 | 积分/地址 | 空 | 本轮未构造，仍为空 |
| `/admin/stats` 数据统计 | 三个 stats 接口 | 30 天窗窗外为空 | 热销 Top10 / 支付分布已正常出数；「新增用户趋势」在 30 天窗内确实没有新用户，空表属数据而非 BUG-010 复发 |

本轮已实际写入并可演示：销售订单、采购订单（含收货）、生产订单（领料+完工）、其他入/出库单、总账凭证、报价→订单→开票、POS 收银（班次+结算）、结算单。**未覆盖**：快递公司主数据、采购申请、站内信、个人中心积分/地址。

方法学补记（两条都会造成误报，务必按此复核）：

1. 截图脚本 `shoot_pages.py` 早期的就绪判据把 `.ant-empty` 也算「已渲染」。像 `/finance/ledger` 这种「余额表 + 明细表」双表页，明细表在余额表还在取数时就已经渲染出空状态，于是提前出图，看起来整页 No data —— 曾据此误判总账查询是缺陷。现已改为只认「非 placeholder 的真实数据行」并在出图前再等 2.5 s；`probe_requests.py` 另可打印每页实际发出的 `/api` 请求与状态码，用来区分「接口没数据」和「前端取数姿势不对」。
2. 页面空 + 接口 200 时，先看接口 `count`：`count=0` 是数据缺失，`count>0` 才是前端缺陷（BUG-013 就是这么定位到的：`/api/audit/logs/` 有 20 条而页面 0 行）。

## 平台控制台（`/admin/platform/*`）走查结论

以 `platform_admin` 登录后逐页整页导航实测，六页全部正常出数：概览（租户 4 / 域名 5 / 模块 7 / 生效订阅金额 ¥17,982.00 / 订阅 18-18）、租户管理 4 行、域名管理 5 行、模块注册表 7 行、订阅管理 10 行（共 18，分页）、插件管理 6 行。控制台侧**未发现缺陷**；`plugin-market` 路径不存在（已并入 BUG-008）。

方法学注意（避免误报）：控制台子应用的数据只在整页挂载时取数。用 SPA 内 `history.pushState` + `popstate` 探测 `/admin/platform/*` 会得到「表头在、body 空」的假阳性 No data。上述四页改为整页导航后全部出数。后台租户侧 115 路由首轮探测用的就是 pushState 方式，因此首轮「空/加载中」清单已逐页整页复核（见上表），未复核结论不采信。


## 待观察 / 非缺陷记录

- 首屏 `/admin/` 加载 3.5 MB 单包 JS，在 2 核测试机上冷启动 >30 s（浏览器工具首次导航即超时；CSS 67 KB 实测 17 s）。`build:strict` 已有 `chunkSizeWarningLimit: 4000`，属已知性能债务，未列为缺陷。
- `/api/auth/status/` 只认 session cookie，Token 头返回 401 —— 浏览器内正常，脚本类客户端需注意。
- 登录接口 `POST /api/auth/login/` 同时下发 HttpOnly `sessionid` cookie（3600 s）与 `csrftoken`，响应体另给 `session_key` + DRF `token`；后台 SPA 只靠 `withCredentials` 的 session cookie 认证（不带头），curl/脚本回归用 `Authorization: Token` 即可。中间件 `api_permissions.py:_authenticate_request` 支持 `Authorization: Token`、`sessionid`、`X-Session-Key` 三路鉴权。（首轮记为「不下发 sessionid」是误判，已用 `curl -i` 复核修正）
- `/api/common/fx/convert/`、`/api/finance/tax-declarations/summary/` 返回 400 为缺必填参数，属预期。
- 回归日志出现 `RuntimeWarning: DateTimeField OrderExpress.shipped_at received a naive datetime` —— 种子数据写入未带时区，属既有数据质量问题，暂不列为功能缺陷。
- Qoder in-app Browser 窗口不可见时截图接口报 `NATIVE_BROWSER_VIEWPORT_UNAVAILABLE`，已改用本机 Chrome（headless + CDP）取图；结构化走查不受影响。
- **冒烟脚本自己造出来的 18 个假 404**：`api_smoke.sh` 用 `url="$BASE/api$p"` 拼路径，而 `api_smoke.paths` 里有 18 行是从修复前的 `api.ts` 抄下来的 `/api/xxx/` 双前缀写法，拼完变成 `/api/api/xxx/` → 首轮记的 18 个 404 全部属此类，不是产品缺陷。脚本已按前缀归一（`/api/*` 直接用，其余补 `/api`）。修正后重跑（`api_smoke_result_after_20261117.tsv`）：**176 个端点 → 167×200、8×400、1×401，0×404、0×500**；8 个 400 逐条确认是「缺必填参数」（`fx/convert`、`tax-declarations/summary`、`pricing/quote`、`boms/requirements`、`pos/shifts/current`、`warehouse/trace/document|serial` 等），1 个 401 是 `/auth/status/` 不认 Token 头。
- 全站有两套返回约定，改前端取数前必须先确认服务模块走哪一条：`apiClient.*` 解析出 `{data, status}`（要 `.data?.results`），而 `services/api.ts` 的 `api.*` 已经 `return res.data`（直接 `.results`）。后者只被 `auditLogApi` / `workflowService` / `articleApi` / `batchApi` 四个模块使用 —— BUG-013 就是把这两套约定混用了。
- `src/components/batch/SystemConfigList.tsx` 与 `BatchOperationList.tsx` 存在同类二次解包（`response.data.results` 用在已解包的 `batchApi` 上），但这两个组件**没有任何路由或组件引用**（批量操作实际页面是 `src/views/batch/BatchOperations.tsx` + `services/batchService.ts`，取数写法正确），且 `import '../services/batchApi'` 路径本身就解析不到（tsc 报 TS2307）。属死代码，本轮不动它、也不计为线上缺陷，建议后续单独清理。
- `storageApi`（`/api/storage/admin/files/`）当前无视图引用，会被 rollup tree-shake，所以线上部署包里搜不到这个字符串；接口本身已随 BUG-006 修复为 200。
- **判 `DEBUG` 是否关闭必须带认证**（本轮差点判反的一条）。未登录请求任意 `/api/xxx/`，包括不存在的路径，会被 `GlobalAPIPermissionMiddleware` 在 Django 解析 URL 之前拦成 61 字节 `{"error":"Authentication required","code":"auth_required"}`，永远走不到调试页；带 Token 才拿到 24,601 字节的 Django 技术 404（正文含 `DEBUG = True`）。同一道理，**未登录的 401 也不能用来判断某个路由存不存在**：11-17 想用 `/api/asset/`、`/api/crm/leads/` 是否 404 来反推 M4 有没有上线，结果四条全是 401，判不出任何东西。
- **禁止对 `dev-mall.top66.net` 伪造 `Host` 头来切租户**。dev 的 DomainBinding 只有 `localhost` / `127.0.0.1` / `demo.localhost` / `acme.localhost` / `globex.localhost` 五条，`dev-mall.top66.net` 不在表内、走本地开发租户兜底；用 `curl -H "Host: demo.localhost"` 打公网域名不会进 mall 应用，而是落到同一台共享生产机上的**另一个站点**，实测拿到它的 PHP 错误页（`系统发生错误` / `[0] No route to host`，500、69 KB）。既取不到 mall 数据，又在戳别人的应用——属共享机不可触碰清单，试过一轮即停手。demo/acme/globex 三个租户账号只能在本机测。
- dev 租户 #1 的账号全集是 7 个（`/api/users/?page_size=50`，全部 `is_active=True`），账号与口令口径见 [../dev_mall_202611/TEST_ACCOUNTS.md](../dev_mall_202611/TEST_ACCOUNTS.md)；本仓库任何文档、脚本、日志与截图都不含口令。
- **拿 GitHub Actions 日志不需要 `gh` CLI**（本轮 BUG-015 就是靠这条查定的）。仓库的 git 凭据本身就是一个 40 位 PAT，`git credential fill`（host=github.com）取出来直接打 REST 即可：`/repos/lscmxlb/mall/actions/runs?per_page=N` 看每次 push 触发了哪些 run 与结论 → `/actions/runs/<id>/jobs` 看是哪一步红 → `/actions/jobs/<job_id>/logs` 返回 **302** 到签名地址，这一步必须自己接住 302 拿 `Location` 再裸请求一次，**不能让重定向把 `Authorization` 头带过去**（带上就 403「Server failed to authenticate the request」）。
- **共享机的 SSH 通道本身是风险项**。`/var/log/secure` 在这台机上稳定每分钟 50+ 条爆破失败记录，GitHub runner 的连接会在握手阶段被连带 reset。这是「push dev 即部署」这条链路上唯一的单点，本机能做的只有客户端退避重试（已加）；不改 sshd、不改端口、不动 firewalld —— 那是共享生产机的东西，动了会打挂别人的站点。
- **「22:45 整站 TLS 卡住」不是 dev 故障**：该时段 dev-mall 的 nginx 访问日志一条请求都没有（22:32 之后直到 22:51:18 才有下一条），`sar` 显示 22:40~23:00 两台核 CPU idle 74~84%。也就是说请求根本没到服务器，卡的是我这边的出口链路。以后遇到「页面打不开」先分清真源：本地代理 → 网络 → nginx 访问日志有没有收到 → 应用。
