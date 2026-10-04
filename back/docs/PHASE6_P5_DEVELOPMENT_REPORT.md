# Phase 6 - P5 开发报告

## 概述

P5 (Phase 5) 是电商系统的最终阶段，包含了高级功能：数据统计、商品筛选、购物车验证、积分抵扣、用户软删除等。

## 新增模型 (orders/models_p5.py)

| 模型 | 说明 | 关键字段 |
|------|------|---------|
| RefundLog | 退款操作日志 | refund, action, operator, reason |
| OrderServiceInfo | 订单增值服务 | order, service_type, fee |
| GoodsGiveIntegralLog | 购买赠积分日志 | order, user, product, integral_amount |

## 模型扩展

### Product (products/models.py)
- `min_order_quantity` - 最小起订量
- `max_purchase_quantity` - 限购数量

### Order (orders/models.py)
- `merchant_remark` - 商家备注

### OrderAftersale (orders/models.py)
- `refund_method` / `refund_method_text` - 退款方式

### OrderExpress (orders/models.py)
- 从 OneToOne 改为 ForeignKey（支持多快递）

### Payment (orders/models.py)
- 新增支付方式：`cod`（货到付款）、`bank_transfer`（银行转账）

### User (users/models.py)
- `user_status` - 用户状态（normal/banned_comment/banned_login）
- `is_deleted` - 软删除标记
- `deleted_at` - 注销时间

## API 端点 (orders/views_p5.py)

| 端点 | 方法 | 权限 | 说明 |
|------|------|------|------|
| `/api/orders/<id>/manual-pay/` | POST | 管理员 | 手动标记支付（线下转账） |
| `/api/search/products/` | GET | 公开 | 商品筛选（分类/品牌/价格/规格） |
| `/api/cart/check-invalid/` | GET | 登录 | 检查购物车失效商品 |
| `/api/integral/calculate-deduction/` | POST | 登录 | 计算积分抵扣 |
| `/api/users/<id>/integral/adjust/` | POST | 管理员 | 管理员调整积分 |
| `/api/orders/<id>/repurchase/` | POST | 登录 | 订单再次购买 |
| `/api/users/deactivate/` | POST | 登录 | 用户软删除/注销 |
| `/api/stats/top-products/` | GET | 管理员 | 热销商品 Top N |
| `/api/stats/payment-distribution/` | GET | 管理员 | 支付方式分布 |
| `/api/stats/user-trend/` | GET | 管理员 | 新增用户趋势 |

## 前端组件 (frontend/src/views/p5/)

| 组件 | 说明 |
|------|------|
| StatsDashboard.tsx | 数据统计仪表板（热销商品/支付分布/用户趋势） |
| ProductFilter.tsx | 商品筛选（分类/品牌/价格范围） |
| CartInvalidItems.tsx | 购物车失效商品检查 |
| IntegralDeduction.tsx | 积分抵扣计算器 |
| UserManagement.tsx | 用户软删除 + 管理员积分调整 |

## 路由更新

- `/stats` - 数据统计
- `/product-filter` - 商品筛选
- `/cart-invalid` - 失效商品
- `/integral-deduction` - 积分抵扣
- `/user-soft-delete` - 用户管理

## 中间件更新

- `GlobalAPIPermissionMiddleware` 添加 `/api/search/` 为公开端点

## 数据库迁移

| 应用 | 迁移文件 | 变更 |
|------|---------|------|
| products | 0006_product_max_purchase_quantity_and_more | +min_order_quantity, +max_purchase_quantity |
| orders | 0009_order_merchant_remark_orderaftersale_refund_method_and_more | +merchant_remark, +refund_method, OrderExpress→FK, 3个新模型 |
| users | 0007_user_deleted_at_user_is_deleted_user_user_status | +user_status, +is_deleted, +deleted_at |

## 测试 (orders/tests_p5.py)

18 个测试用例，全部通过：
- Stats API 权限测试 (3)
- Payment distribution 测试 (1)
- User trend 测试 (1)
- Product filter 公开访问测试 (2)
- Cart invalid 测试 (2)
- Integral deduction 测试 (2)
- Admin integral adjust 测试 (2)
- User deactivate 测试 (2)
- Manual payment 测试 (2)
- Order repurchase 测试 (1)

## 修复

1. `admin_adjust_integral` 视图：修正了字段名（balance_before→balance），修复了 amount 类型转换
2. `GlobalAPIPermissionMiddleware`：添加 `/api/search/` 为公开端点
3. 商品筛选 URL 从 `/api/products/filtered/` 改为 `/api/search/products/`，避免与 `products/<int:pk>/` 冲突

## 技术要点

- 商品筛选使用 `@authentication_classes([])` + `@permission_classes([])` 实现公开访问
- 用户软删除同时匿名化敏感数据（username/email/phone/first_name/last_name）
- 积分抵扣计算支持配置转换比例（默认 100积分 = 1元）
- 数据统计使用 Django ORM 聚合（Count/Sum/TruncDay）
