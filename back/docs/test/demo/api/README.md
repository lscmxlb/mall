# 接口响应快照（2026-11-17 00:50 抓取）

用途：演示时对照页面读数，也作为 BUG-001/002/003/004/011 的现场证据留档。
抓取方式：`curl` + `Authorization: Token <admin token>`，基址 `https://dev-mall.top66.net`。
数据基线：演示数据构造完成后的线上租户 #1；每次演示前重新跑 `demo_data.py` 会新建单据，快照只反映当次状态。

| 文件 | 端点 | 状态 | 说明 |
| --- | --- | --- | --- |
| `dashboard_platform_overview.json` | `GET /api/data-visualization/dashboard/platform/overview/?time_range=all` | 200 | 看板 KPI：`gmv 499.0`、`total_orders 6`、`cancelled 1 / delivered 5`、`total_merchants 2`、`platform_commission 0.0`、`avg_rating 0.0`。BUG-002 的 `total_users/total_reviews` 两键修复前不在此响应里 |
| `dashboard_order_trend.json` | `.../dashboard/order-trend/?time_range=all` | 200 | `trend[]` 2 行（11-16 五单、11-17 一单）。BUG-003 修复前前端按 `.results` 取值恒空 |
| `dashboard_revenue_trend.json` | `.../dashboard/revenue-trend/?time_range=all` | 200 | `trend[]` 恒空（`{"time_range":"all","trend":[]}`）——即 BUG-003 现场；修复部署后应逐日出收入 |
| `dashboard_merchant_ranking.json` | `.../dashboard/merchant-ranking/?time_range=all` | 200 | `ranking[]` 1 行且 `value 0`，缺 `order_count/gmv/avg_rating/status` 四字段 = BUG-003 后端部分 |
| `dashboard_city_distribution.json` | `.../dashboard/city-distribution/?time_range=all` | 200 | `distribution[]` 1 行「未填写 6 单」；城市字段取自订单收货地址，演示时多为空 |
| `dashboard_category_distribution.ERROR500_head.txt` | `.../dashboard/category-distribution/?time_range=all` | **500** | BUG-001 现场：`FieldError: Cannot resolve keyword 'category'`（`Product` 只有 M2M `categories`）。响应体是 Django 调试页（BUG-007 未部署前 dev 仍暴露 traceback 与容器内路径），本文件只留异常头 + 前 800 字符 |
| `sales_orders.json` | `GET /api/orders/?page_size=20` | 200 | `count=6`，含演示链 1 的商城订单 |
| `purchase_orders.json` | `GET /api/purchase/orders/?page_size=5` | 200 | `count=7`，链 2 采购单 `PO202611170234` 在内 |
| `production_orders.json` | `GET /api/production/orders/?page_size=5` | 200 | `count=6`，链 3 生产单 `MO202611170217`（已完工） |
| `warehouse_inouts.json` | `GET /api/warehouse/inouts/` | 200 | `count=15`，链 2/4 出入库单，含已过账 `IO202611170012/0013` |
| `warehouse_valuation.json` | `GET /api/warehouse/valuation/` | 200 | 库存估值合计 `total_value 81507.48`，`rows[]` 按仓×SKU 展开（移动加权） |
| `accounting_journals.json` | `GET /api/accounting/journals/` | 200 | `count=3`，链 5 凭证 `GL202611170003` 已 `posted=Y` |
| `accounting_trial_balance.json` | `GET /api/accounting/reports/trial-balance/?date_from=2026-01-01&date_to=2026-11-17` | 200 | `rows[]` 8 行科目本期发生额（链 5 报表口径，`balanced` 见接口） |
| `finance_receivables.json` | `GET /api/finance/receivables/` | 200 | `count=6`，链 6 开票后的应收 |
| `sales_quotations.json` | `GET /api/sales/quotations/` | 200 | `count=3`，链 6 报价单 `QT202611170003` |
| `sales_pos_shifts.json` | `GET /api/sales/pos/shifts/` | 200 | `count=3`，链 7 收银班次（含已关班） |

## 与本地代码的差异提醒

- 本目录是**线上 dev 的实况快照**，不是本地跑出来的结果。本地 `manage.py test` 全绿并不能代表这六张看板图有数据；看板修复（BUG-001~004、BUG-011）推 dev 之后需重新抓一份替换本目录，并同步更新 `../DEMO.md` 的「演示前须先部署」提示。
- `dashboard_category_distribution.ERROR500_head.txt` 抓的是 500 响应头 + 异常三行（Type/Value/Location），不保存 173 KB 完整调试页，避免把容器路径与 settings 变量表带进仓库。

## 复现抓取命令

```bash
BASE=https://dev-mall.top66.net
TOKEN=$(curl -s -X POST "$BASE/api/auth/login/" -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"***"}' | sed -n 's/.*"token": "\([^"]*\)".*/\1/p')
# 看板六接口
for EP in overview order-trend revenue-trend merchant-ranking category-distribution city-distribution; do
  curl -s -H "Authorization: Token $TOKEN" \
    "$BASE/api/data-visualization/dashboard/platform/$EP/?time_range=all" \
    -o "dashboard_$EP.json"; echo "$EP -> $(wc -c < dashboard_$EP.json) bytes"; done
# 业务列表接口
for EP in /orders/?page_size=20 /purchase/orders/?page_size=5 /production/orders/?page_size=5 \
          /warehouse/inouts/ /warehouse/valuation/ /accounting/journals/ \
          "/accounting/reports/trial-balance/?date_from=2026-01-01&date_to=2026-11-17" \
          /finance/receivables/ /sales/quotations/ /sales/pos/shifts/; do
  curl -s -H "Authorization: Token $TOKEN" "$BASE/api$EP" -o "$(basename ${EP%%\?*}).json"; done
```
