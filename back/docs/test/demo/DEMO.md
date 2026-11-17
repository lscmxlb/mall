# mall 演示操作手册（dev-mall.top66.net）

> 用途：给客户/自己演示时按这份清单点，每一步都有对应页面、账号、截图和数据包。
> 环境：https://dev-mall.top66.net ｜ 数据基线：2026-11-17 00:03 由 `demo_data.py` 全链路造数（71 次调用，0 失败）
> 截图目录：`screenshots/` ｜ 调用归档：`data/demo_data_calls_20261117-000313.json` ｜ 逐行轨迹：`data/demo_data_trace_20261117-000313.txt`
> ✅ 线上现状（2026-11-17 23:26 复核，`4c5ffef` 那轮部署成功）：BUG-001~013 **逐条线上复测通过**。仪表盘 `/admin/`（含商户排名名称列）、数据统计 `/admin/stats`、操作日志 `/admin/audit-logs`、总账明细账穿透、用户管理、404 兜底页都可以直接演示；M4 的资产/CRM/薪资/打印路由与后端接口（`/api/crm/leads/`、`/api/asset/assets/`、`/api/hr/payrolls/`、`/api/print/formats/`）实测均 200。公网域名的调试页泄露已闭合（带 Token 的 404 = 179 字节纯文本）。日间那轮「after」证据见 `screenshots/after/50-*.png` 与 `api_smoke_result_after_20261117.tsv`（176 端点：167×200、0×404、0×500）。
> ⚠️ 中间确实出过一次事故，值得讲但不用演示：`1903287` / `cbfe7c7` 两轮 push 的自动部署在 SSH 握手阶段就被重置（Actions exit 255），远端命令压根没执行，所以 23:15 前线上仍是 `2aec421` 的旧包，而探活一路 200。根因、证据链和已实施的三层修复见台账 BUG-015 与报告 6.5。
> 演示前只剩两处注意：① `/admin/audit-logs` 的「**用户**」筛选下拉还是写死的 `admin/user1/user2`（BUG-016，已本地修复、待部署），别按人筛日志，用搜索框代替；② 平台控制台只做只读展示，不做租户停用/归档、不切模块开关（dev 是共享生产机）。
> 账号与口令：清单见 [../dev_mall_202611/TEST_ACCOUNTS.md](../dev_mall_202611/TEST_ACCOUNTS.md)（本仓库不含口令），口令在本机 `~/Documents/mall-dev线上测试账号口令-20261117.md`。
> 数据侧：快递公司主数据 `/api/express/admin/list/` 实测仍 `count=0`（八条链没建主数据），链 2 需要快递时先手工建 1 条；采购申请、站内信、个人中心积分/地址本轮未构造。

## 一、三端入口与账号

| 端 | 入口 | 账号 | 口令 | 演示重点 |
| --- | --- | --- | --- | --- |
| 管理后台（租户侧） | https://dev-mall.top66.net/admin/ | admin | 见本机账号文档 | 全模块：商品/订单/采购/生产/库存/财务/结算/渠道 |
| 入驻商工作台 | 同上，登录后自动跳转 | star_boss | 见本机账号文档 | 只看自家商品/订单/结算 |
| 平台控制台 | https://dev-mall.top66.net/admin/platform/login | platform_admin | 见本机账号文档 | 租户、域名、模块开关、插件、订阅 |
| H5 商城（买家） | https://dev-mall.top66.net/h5/ | buyer_test | 见本机账号文档 | 下单、优惠券、订单、售后 |
| 小程序 H5 端 | https://dev-mall.top66.net/uni/ | 同上 | 同上 | uniapp 版首页/分类/商品 |

> 口令一律不落本仓库：账号清单（无口令）见 [../dev_mall_202611/TEST_ACCOUNTS.md](../dev_mall_202611/TEST_ACCOUNTS.md)；明文口令只在本机 `~/Documents/mall-dev线上测试账号口令-20261117.md`（dev 线上，2026-11-17 逐条实测过）与 `~/Documents/mall-本地测试账号与端口用途.md`（本机 sqlite 环境），两份都含明文凭据，仅本机使用、勿外发。下文 curl / 截图示例里的 `***` 同理，替换为真实口令后才能跑通。

## 二、八条核心业务链（演示主线）

每条链给出：页面路径（后台地址 = `/admin` + 路径）、看什么、对应的自动化证据与截图。

### 链 1 · 商城下单 → 支付 → 发货 → 收货 → 结算

1. `/h5/` 首页 → 选「柠檬清洁喷雾 500ml」→ 加入购物车 → 结算下单（`screenshots/11-home.png`、`11-products_263.png`）
2. `/admin/orders` 订单管理：看到 `SO202611170483`，状态 已收货（`30-orders.png`）
3. `/admin/settlement` 结算管理：结算单 `ST202610060029`（云集食品，已确认待打款）（`30-settlement.png`）
   - 演示话术：确认收货后销售台账进结算池，按类目佣金（休闲零食 3%、商家覆盖 2%）出结算单
   - 注意：结算单编号字段是 `number`，不是 `settlement_no`

### 链 2 · 采购下单 → 收货入库 → 应付

`/admin/purchase/orders` 采购单 `PO202611170234`（深圳智造电器工厂，499.00，状态 已收货）→ `/admin/payables` 应付 5 笔（`30-purchase_orders.png`、`30-payables.png`）

### 链 3 · BOM → 生产单 → 领料 → 完工入库

`/admin/production/boms` BOM（多层，含半成品）→ `/admin/production/orders` 生产单 `MO202611170217`（产出 5 件，状态 已完工）→ 完工后该 SKU 库存增加（H5 详情页可见「库存 80 件」）（`30-production_orders.png`）

### 链 4 · 库存单据（出入库/盘点/调拨）

`/admin/warehouse/inouts` 出入库单 13 张，其中 `IO202611170012`（其他入库）、`IO202611170013`（其他出库）已过账（doc_status=CO）→ `/admin/inventory-logs` 库存流水 76 条（`30-warehouse_inouts.png`）

### 链 5 · 财务凭证 → 过账 → 报表

`/admin/finance/journals` 凭证 `GL202611170003`（借 银行存款 1002 / 贷 主营业务收入 6001，过账后 posted=Y）→ `/admin/finance/reports` 试算平衡表 8 行、balanced=True、借合计 7051.30（`30-finance_journals.png`、`30-finance_reports.png`）
   - 演示话术：单据过账动词是 `complete`（DocAction 里没有 `post`）
   - ✅ 从凭证「穿透到明细账」的链接已可用（BUG-011 修复已上线：2026-11-17 实测 `?date_from=2026-11-01&date_to=2026-11-17` 返回 200、74 行里 36 行带产品名），演示可以直接点「明细账」，产品段列能看到「柠檬清洁喷雾 500ml」这类真实名称

### 链 6 · 价目表 → 报价 → 销售订单 → 出库 → 开票 → 应收

`/admin/pricing/lists` 价目表（演示前为空，已自动建 3 张 DEMO 销售价目表）→ `/admin/sales/quotations` 报价单 `QT202611170003` → `/admin/sales/orders` 销售订单 `SO202611170003`（状态 已开票，发票 `SI202611170005`）→ `/admin/finance/receivables` 应收 5 笔（`30-sales_quotations.png`、`30-sales_orders.png`、`30-finance_receivables.png`）

### 链 7 · POS 收银（开班 → 收款 → 小票 → 关班）

`/admin/sales/pos-terminals` 收银终端（演示前为空，已自动建 3 台 DEMO 收银台）→ `/admin/sales/pos` 收银页 → 收银单 `POS2026111700003`（49.90，自动出票 `SI202611170006`，班次已关，现金差额 0.00）（`30-sales_pos-terminals.png`）

### 链 8 · 平台控制台（只读）

`/admin/platform/dashboard`（`40-platform_dashboard.png`）
`/admin/platform/tenants` 4 个租户 ｜ `/admin/platform/domains` 5 条域名绑定 ｜ `/admin/platform/modules` 7 个模块 ｜ `/admin/platform/plugins` 6 个服务插件（抖音已接入）｜ `/admin/platform/subscriptions` 10+ 订阅
**演示时不要点**：租户停用/归档、模块开关——dev 是共享生产机，控制台只做只读展示。

## 三、辅助模块（有时间再看）

| 页面 | 地址 | 看点 | 截图 |
| --- | --- | --- | --- |
| 仪表盘 | `/admin/` | KPI 卡片 + 菜单树 | `30-home.png` |
| 商品管理 | `/admin/products` | 8 个商品，含 3 个推荐位 | `30-products.png` |
| 入驻商 | `/admin/merchants` | 星耀优选 / 云集食品 | `30-merchants.png` |
| 往来单位 | `/admin/partners` | 供应商 / 客户 | `30-partners.png` |
| 仓库 | `/admin/warehouses` | 主仓库 WH-MAIN | `30-warehouses.png` |
| 数据统计 | `/admin/stats` | 热销 Top10 / 支付分布 / 新增用户 | `30-stats.png` |
| 抖音渠道 | `/admin/channels/douyin` | 3 个商品已同步（2 在售/1 下架） | — |
| H5 分类页 | `/h5/products` | 买家浏览 | `11-products.png` |
| 小程序端首页 | `/uni/pages/index/index` | uniapp 版 | `12-uni_pages_index_index.png` |
| 小程序端分类 | `/uni/pages/category/index` | uniapp 版 | `12-uni_pages_category_index.png` |
| 小程序端商品 | `/uni/pages/product/list` | uniapp 版 | `12-uni_pages_product_list.png` |

## 四、重放这批演示数据

```bash
cd mall/back/docs/test/demo
TOKEN=$(curl -s -X POST https://dev-mall.top66.net/api/auth/login/ \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"***"}' | sed -n 's/.*"token": "\([^"]*\)".*/\1/p')
CTOKEN=$(curl -s -X POST https://dev-mall.top66.net/console/api/auth/login/ \
  -H 'Content-Type: application/json' \
  -d '{"username":"platform_admin","password":"***"}' | sed -n 's/.*"token": "\([^"]*\)".*/\1/p')
BASE=https://dev-mall.top66.net ADMIN_TOKEN=$TOKEN CONSOLE_TOKEN=$CTOKEN \
  python3 demo_data.py --chain 1,2,3,4,5,6,7,8 --out data
```

- 每次重放都会新建一批单据（单号带当天日期），不会覆盖旧数据；演示前跑一次即可。
- 链 8 只读，不产生任何写操作。
- 想只跑某条链：`--chain 6`。

## 五、重放截图（需要本机 Chrome）

```bash
cd mall/back/docs/test/demo
V=/Users/liushun/hello_django/erp-mall/mall/back/.venv/bin/python   # 装了 websocket-client
$V shoot_pages.py --username admin --password '***' --out-dir screenshots --prefix 30- \
  / /products /orders /settlement /purchase/orders /production/orders /warehouse/inouts /finance/journals
$V shoot_pages.py --username platform_admin --password '***' --login-path /platform/login \
  --out-dir screenshots --prefix 40- /platform/dashboard /platform/tenants /platform/domains /platform/modules
$V shoot_pages.py --no-login --basename /h5 --window 390,844 --out-dir screenshots --prefix 11- / /products /products/263
$V shoot_pages.py --no-login --basename "" --window 390,844 --out-dir screenshots --prefix 12- \
  /uni/pages/index/index /uni/pages/category/index /uni/pages/product/list
```

登录走的是应用自己的表单（真实 sessionid cookie），所以 RBAC 菜单和列表数据都是线上真实状态；dev 是 2 核共享机，首屏 JS 要 10~20 秒，脚本里已经改成轮询等待，别把等待时间调太小。
