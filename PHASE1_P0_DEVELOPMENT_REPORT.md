# Phase 1 (P0) 开发报告

> 开发日期：2026-05-23
> 对应版本：v0.2 Shop基本功能版
> 开发文档：[FEATURE_GAP_ANALYSIS_V2.md](./FEATURE_GAP_ANALYSIS_V2.md)

---

## 一、开发内容概览

### 后端 (5个功能模块)

| # | 功能 | 涉及文件 | 说明 |
|---|------|----------|------|
| 1 | **SKU多规格管理** | products/models.py | GoodsSpecType(规格类型) + GoodsSpecValue(规格值) + GoodsSpecBase(SKU组合) |
| 2 | **订单状态历史** | orders/models.py | OrderStatusHistory 记录每次状态变更 |
| 3 | **购物车系统** | cart/*(新app) | CartItem模型 + 7个CRUD API |
| 4 | **售后流程** | orders/models.py, orders/views_aftersale.py | OrderAftersale + OrderAftersaleStatusHistory + 6个API |
| 5 | **管理员功能** | users/models.py, users/views_admin.py | AdminProfile + 5个管理端API |

### 前端 (6个组件)

| # | 组件 | 文件 | 说明 |
|---|------|------|------|
| 1 | 购物车页面 | frontend/src/views/Cart.tsx | 列表/数量调整/批量删除/清空 |
| 2 | 售后列表 | frontend/src/views/AftersaleList.tsx | 筛选/审核弹窗/分页 |
| 3 | 售后详情 | frontend/src/views/AftersaleDetail.tsx | 订单摘要/状态历史/管理员操作 |
| 4 | SKU管理 | frontend/src/components/management/SkuManagement.tsx | 规格类型/值管理 + SKU矩阵生成 |
| 5 | 用户管理 | frontend/src/views/AdminUserManagement.tsx | 用户搜索/编辑/启用禁用 |
| 6 | 状态时间线 | frontend/src/components/orders/OrderStatusTimeline.tsx | 可复用的Timeline组件 |

### 新增路由

| 路径 | 组件 | 权限 |
|------|------|------|
| /cart | Cart | 登录用户 |
| /aftersales | AftersaleList | 登录用户 |
| /aftersales/:id | AftersaleDetail | 登录用户 |
| /admin/users | AdminUserManagement | 管理员 |

### 数据库变更 (4次迁移)

| 迁移文件 | 说明 |
|----------|------|
| products/0003_... | has_specs字段 + GoodsSpecType/Value/Base 3表 |
| orders/0006_... | OrderStatusHistory + OrderAftersale + OrderAftersaleStatusHistory 3表 |
| users/0004_... | AdminProfile 1表 |
| cart/0001_initial | CartItem 1表 |

---

## 二、API 端点清单

### 购物车 (/api/cart/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/cart/items/ | 购物车列表 | 登录 |
| POST | /api/cart/add/ | 加入购物车 | 登录 |
| POST | /api/cart/update/ | 更新数量 | 登录 |
| POST | /api/cart/remove/ | 移除单个 | 登录 |
| POST | /api/cart/remove_batch/ | 批量移除 | 登录 |
| POST | /api/cart/clear/ | 清空购物车 | 登录 |
| GET | /api/cart/count/ | 购物车数量 | 登录 |

### 售后 (/api/aftersale/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| POST | /api/aftersale/apply/ | 申请售后 | 登录 |
| GET | /api/aftersale/list/ | 售后列表 | 登录(用户只看自己) |
| GET | /api/aftersale/:id/ | 售后详情+状态历史 | 登录 |
| POST | /api/aftersale/cancel/ | 取消售后 | 登录(仅待审核) |
| POST | /api/admin/aftersale/audit/ | 审核售后 | 管理员 |
| POST | /api/admin/aftersale/confirm_return/ | 确认退货 | 管理员 |

### 管理员 (/api/admin/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/admin/users/ | 用户列表(分页+搜索) | 管理员 |
| GET | /api/admin/users/:id/ | 用户详情 | 管理员 |
| PUT | /api/admin/users/:id/update/ | 更新用户信息 | 管理员 |
| POST | /api/admin/users/:id/toggle_status/ | 启用/禁用用户 | 管理员 |
| GET | /api/admin/dashboard/ | 管理员仪表盘统计 | 管理员 |

---

## 三、数据模型设计

### SKU 规格模型

```
GoodsSpecType (规格类型)
├── product FK → Product
├── name CharField (颜色/尺码)
└── sort_order IntField

GoodsSpecValue (规格值)
├── spec_type FK → GoodsSpecType
├── name CharField (红色/XL)
└── sort_order IntField

GoodsSpecBase (SKU)
├── product FK → Product
├── coding CharField (SKU编码)
├── price DecimalField
├── original_price DecimalField
├── inventory PositiveIntegerField
├── weight DecimalField
├── barcode CharField
├── specs M2M → GoodsSpecValue
└── is_active BooleanField
```

### 售后模型

```
OrderAftersale
├── order FK → Order
├── user FK → User
├── type (仅退款/退货退款)
├── amount DecimalField
├── reason TextField
├── images TextField (JSON)
├── status (pending→waiting_return→reviewing→completed/cancelled/rejected)
├── handled_at DateTimeField
└── handled_by FK → User

OrderAftersaleStatusHistory
├── aftersale FK → OrderAftersale
├── from_status → to_status
├── operator FK → User
└── reason TextField
```

### 售后状态机

```
pending(待审核) → 批准 → only_refund: completed(完成)
                          return_refund: waiting_return(待退货) → completed(完成)
              → 拒绝 → rejected(已拒绝)
              → 用户取消 → cancelled(已取消)
```

---

## 四、验证结果

| 测试项 | 状态 |
|--------|------|
| 购物车添加 | ✅ |
| 购物车列表 | ✅ |
| 购物车更新 | ✅ |
| 购物车清空 | ✅ |
| 售后申请 | ✅ |
| 售后列表 | ✅ |
| 售后详情 | ✅ |
| 管理员审核 | ✅ |
| 用户列表 | ✅ |
| 管理员仪表盘 | ✅ |

---

*报告生成时间：2026-05-23*
