# Phase 2 (P1) 开发报告

> 开发日期：2026-05-23
> 对应版本：v0.2 Shop基本功能版
> 对应文档：[FEATURE_GAP_ANALYSIS_V2.md](./FEATURE_GAP_ANALYSIS_V2.md)

---

## 一、开发内容概览

### 后端 - 新增4个App

| # | App | 模型 | 说明 |
|---|-----|------|------|
| 1 | **brand** | BrandCategory, Brand | 品牌分类 + 品牌管理 |
| 2 | **warehouse** | Warehouse, WarehouseGoods | 多仓库库存管理 |
| 3 | **express** | Express | 快递公司配置 |
| 4 | **notifications** | SMSLog, EmailLog | 短信/邮件通知日志 |

### 后端 - 现有App扩展

| # | App | 新增模型 | 说明 |
|---|-----|----------|------|
| 5 | **users** | UserIntegralLog, UserAddress, UserPlatform | 积分/地址/平台绑定 |
| 6 | **products** | SpecTemplate, ParamsTemplate, GoodsFavor | 规格/参数模板 + 收藏 |
| 7 | **orders** | OrderDetail, OrderAddress, GoodsInventoryLog, PayRequestLog | 订单快照/库存日志/支付日志 |
| 8 | **batch** | Config | 全局KV配置 |

### 前端 (9个组件)

| # | 组件 | 文件 | 说明 |
|---|------|------|------|
| 1 | 品牌管理 | frontend/src/views/p1/BrandManagement.tsx | 品牌CRUD + 分类 |
| 2 | 仓库管理 | frontend/src/views/p1/WarehouseManagement.tsx | 仓库CRUD + 库存 |
| 3 | 快递公司 | frontend/src/views/p1/ExpressManagement.tsx | 快递公司CRUD |
| 4 | 通知日志 | frontend/src/views/p1/NotificationLogs.tsx | 短信/邮件日志查看 |
| 5 | 全局配置 | frontend/src/views/p1/ConfigManagement.tsx | KV配置管理 |
| 6 | 库存日志 | frontend/src/views/p1/InventoryLogView.tsx | 库存变动记录 |
| 7 | 个人中心 | frontend/src/views/p1/UserCenter.tsx | 积分/地址/平台绑定 |
| 8 | 我的收藏 | frontend/src/views/p1/FavorList.tsx | 收藏列表 |
| 9 | 模板管理 | frontend/src/views/p1/TemplateManagement.tsx | 规格/参数模板 |
| 10 | 支付日志 | frontend/src/views/p1/PayRequestLogView.tsx | 支付请求记录 |

### 新增路由

| 路径 | 组件 | 权限 |
|------|------|------|
| /brands | BrandManagement | 管理员 |
| /warehouses | WarehouseManagement | 管理员 |
| /express | ExpressManagement | 管理员 |
| /notifications | NotificationLogs | 管理员 |
| /config | ConfigManagement | 管理员 |
| /inventory-logs | InventoryLogView | 管理员 |
| /pay-requests | PayRequestLogView | 管理员 |
| /user-center | UserCenter | 登录用户 |
| /favors | FavorList | 登录用户 |
| /templates | TemplateManagement | 管理员 |

### 数据库变更 (7次迁移)

| 迁移文件 | 说明 |
|----------|------|
| brand/0001_initial | BrandCategory + Brand 2表 |
| warehouse/0001_initial | Warehouse + WarehouseGoods 2表 |
| express/0001_initial | Express 1表 |
| notifications/0001_initial | SMSLog + EmailLog 2表 |
| products/0004_... | SpecTemplate + ParamsTemplate + GoodsFavor 3表 |
| users/0005_... | UserAddress + UserIntegralLog + UserPlatform 3表 |
| orders/0007_... | OrderAddress + OrderDetail + GoodsInventoryLog + PayRequestLog 4表 |
| batch/0003_config | Config 1表 |

---

## 二、API 端点清单

### 品牌 (/api/brand/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/brand/categories/ | 品牌分类列表 | 管理员 |
| POST | /api/brand/categories/create/ | 创建品牌分类 | 管理员 |
| GET | /api/brand/list/ | 品牌列表 | 公开 |
| POST | /api/brand/create/ | 创建品牌 | 管理员 |
| PUT | /api/brand/:id/update/ | 更新品牌 | 管理员 |
| DELETE | /api/brand/:id/delete/ | 删除品牌 | 管理员 |

### 仓库 (/api/warehouse/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/warehouse/list/ | 仓库列表 | 管理员 |
| POST | /api/warehouse/create/ | 创建仓库 | 管理员 |
| PUT | /api/warehouse/:id/update/ | 更新仓库 | 管理员 |
| GET | /api/warehouse/goods/ | 仓库商品列表 | 管理员 |
| PUT | /api/warehouse/goods/:id/update/ | 更新库存 | 管理员 |

### 快递 (/api/express/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/express/list/ | 快递公司列表 | 公开 |
| GET | /api/express/admin/list/ | 快递公司列表(含停用) | 管理员 |
| POST | /api/express/admin/create/ | 创建快递公司 | 管理员 |
| PUT | /api/express/admin/:id/update/ | 更新快递公司 | 管理员 |
| DELETE | /api/express/admin/:id/delete/ | 删除快递公司 | 管理员 |

### 通知 (/api/notifications/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/notifications/sms/ | 短信日志列表 | 管理员 |
| GET | /api/notifications/email/ | 邮件日志列表 | 管理员 |

### 用户P1 (/api/users/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/users/integral/balance/ | 积分余额 | 登录用户 |
| GET | /api/users/integral/logs/ | 积分日志 | 登录用户 |
| GET | /api/users/addresses/ | 地址列表 | 登录用户 |
| POST | /api/users/address/create/ | 创建地址 | 登录用户 |
| PUT | /api/users/address/:id/update/ | 更新地址 | 登录用户 |
| DELETE | /api/users/address/:id/delete/ | 删除地址 | 登录用户 |
| GET | /api/users/platforms/ | 平台绑定列表 | 登录用户 |
| POST | /api/users/platform/unbind/ | 解绑平台 | 登录用户 |

### 产品P1 (/api/products/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/products/spec-templates/ | 规格模板列表 | 公开 |
| POST | /api/products/spec-templates/create/ | 创建规格模板 | 管理员 |
| DELETE | /api/products/spec-templates/:id/delete/ | 删除规格模板 | 管理员 |
| GET | /api/products/params-templates/ | 参数模板列表 | 公开 |
| POST | /api/products/params-templates/create/ | 创建参数模板 | 管理员 |
| DELETE | /api/products/params-templates/:id/delete/ | 删除参数模板 | 管理员 |
| GET | /api/products/favors/ | 收藏列表 | 登录用户 |
| POST | /api/products/favor/toggle/ | 收藏/取消 | 登录用户 |

### 订单P1 (/api/orders/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/orders/orders/:id/details/ | 订单详情快照 | 登录用户 |
| GET | /api/orders/orders/:id/address/ | 订单地址快照 | 登录用户 |
| GET | /api/orders/inventory-logs/ | 库存日志列表 | 管理员 |
| GET | /api/orders/pay-requests/ | 支付请求日志 | 管理员 |

### 配置 (/api/batch/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/batch/config/public/ | 公开配置 | 公开 |
| GET | /api/batch/config/ | 配置列表 | 管理员 |
| POST | /api/batch/config/create/ | 创建配置 | 管理员 |
| PUT | /api/batch/config/:id/update/ | 更新配置 | 管理员 |
| DELETE | /api/batch/config/:id/delete/ | 删除配置 | 管理员 |

---

## 三、测试统计

| 模块 | 测试数 | 状态 |
|------|--------|------|
| 品牌管理 | 2 | ✅ |
| 仓库管理 | 3 | ✅ |
| 快递公司 | 1 | ✅ |
| 通知日志 | 2 | ✅ |
| 积分系统 | 1 | ✅ |
| 收货地址 | 2 | ✅ |
| 平台绑定 | 2 | ✅ |
| 收藏记录 | 2 | ✅ |
| 规格模板 | 1 | ✅ |
| 参数模板 | 1 | ✅ |
| 全局配置 | 1 | ✅ |
| 库存日志 | 1 | ✅ |
| 支付日志 | 1 | ✅ |
| 订单快照 | 2 | ✅ |
| **合计** | **22** | **全部通过** |

---

## 四、已知问题

1. **P0测试审计日志JSON序列化错误**：audit middleware尝试将datetime/Decimal对象写入JSONField时失败，导致部分P0测试在TransactionTestCase中失败。此为已有问题，不影响P1功能。

---

*报告生成时间：2026-05-23*
