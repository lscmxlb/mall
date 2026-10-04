# Phase 5 (P4) 开发报告

> 开发日期：2026-05-23
> 对应版本：v0.5 电商增强版
> 对应文档：[FEATURE_GAP_ANALYSIS.md](./FEATURE_GAP_ANALYSIS.md)

---

## 一、开发内容概览

### 后端 - 新增3个App

| # | App | 模型 | 说明 |
|---|-----|------|------|
| 1 | **coupon** | Coupon, CouponUser, CouponUsageLog | 优惠券系统（满减/折扣/包邮） |
| 2 | **link** | Link | 友情链接管理 |
| 3 | **screening** | ScreeningPrice | 价格筛选区间 |

### 后端 - 现有App扩展

| # | App | 新增字段/功能 | 说明 |
|---|-----|----------|------|
| 4 | **products** | video_url, share_image_url, origin, manufacturer, approval_number, batch_number, inventory_deduct_at | 商品P4字段扩展 |
| 5 | **interaction** | hot_search_list API | 热门搜索排行 |

### 前端 (4个组件)

| # | 组件 | 文件 | 说明 |
|---|------|------|------|
| 1 | 优惠券管理 | frontend/src/views/p4/CouponManagement.tsx | 优惠券CRUD + 类型/有效期/门槛 |
| 2 | 友情链接管理 | frontend/src/views/p4/LinkManagement.tsx | 链接CRUD + 排序/启用 |
| 3 | SEO设置 | frontend/src/views/p4/SEOSettings.tsx | 站点标题/关键词/描述/Open Graph |
| 4 | 价格筛选管理 | frontend/src/views/p4/ScreeningPriceManagement.tsx | 价格区间CRUD |

### 新增路由

| 路径 | 组件 | 权限 |
|------|------|------|
| /coupons | CouponManagement | 管理员 |
| /links | LinkManagement | 管理员 |
| /seo | SEOSettings | 管理员 |
| /screening-prices | ScreeningPriceManagement | 管理员 |

### 数据库变更 (4次迁移)

| 迁移文件 | 说明 |
|----------|------|
| coupon/0001_initial | Coupon + CouponUser + CouponUsageLog 3表 |
| link/0001_initial | Link 1表 |
| screening/0001_initial | ScreeningPrice 1表 |
| products/0005_... | Product 7个新字段 |

---

## 二、API 端点清单

### 优惠券 (/api/coupons/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/coupons/ | 可领取优惠券列表 | 登录用户 |
| POST | /api/coupons/:id/claim/ | 领取优惠券 | 登录用户 |
| GET | /api/coupons/my/ | 我的优惠券 | 登录用户 |
| POST | /api/coupons/:couponUserId/calculate/ | 计算抵扣金额 | 登录用户 |
| GET | /api/coupons/admin/list/ | 优惠券管理列表 | 管理员 |
| POST | /api/coupons/admin/create/ | 创建优惠券 | 管理员 |
| PUT | /api/coupons/admin/:id/update/ | 更新优惠券 | 管理员 |
| DELETE | /api/coupons/admin/:id/delete/ | 删除优惠券 | 管理员 |
| GET | /api/coupons/admin/usage-logs/ | 使用日志 | 管理员 |

### 友情链接 (/api/links/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/links/ | 友情链接列表（公开） | 公开 |
| GET | /api/links/admin/list/ | 链接管理列表 | 管理员 |
| POST | /api/links/admin/create/ | 创建链接 | 管理员 |
| PUT | /api/links/admin/:id/update/ | 更新链接 | 管理员 |
| DELETE | /api/links/admin/:id/delete/ | 删除链接 | 管理员 |

### 价格筛选 (/api/screening/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/screening/prices/ | 价格区间列表（公开） | 公开 |
| GET | /api/screening/admin/prices/ | 价格区间管理列表 | 管理员 |
| POST | /api/screening/admin/prices/create/ | 创建价格区间 | 管理员 |
| PUT | /api/screening/admin/prices/:id/update/ | 更新价格区间 | 管理员 |
| DELETE | /api/screening/admin/prices/:id/delete/ | 删除价格区间 | 管理员 |

### 热门搜索 (/api/interaction/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/interaction/search/hot/ | 热门搜索排行 | 公开 |

---

## 三、数据模型设计

### 优惠券 (Coupon)

```
Coupon
├── name CharField
├── code CharField (unique)
├── type (discount/percentage/free_shipping)
├── value DecimalField (金额或折扣比例)
├── min_order_amount DecimalField (使用门槛)
├── max_discount DecimalField (折扣券上限)
├── total_count IntField (0表示不限制)
├── used_count IntField
├── status (active/inactive/expired)
├── start_at / end_at DateTimeField
├── description TextField
└── created_at / updated_at

CouponUser
├── user FK → User
├── coupon FK → Coupon
├── status (unused/used/expired)
├── order FK → Order (nullable)
├── used_at DateTimeField
└── created_at

CouponUsageLog
├── coupon_user FK → CouponUser
├── order FK → Order
├── amount DecimalField
└── created_at
```

### 友情链接 (Link)

```
Link
├── name CharField
├── url URLField
├── icon CharField
├── description TextField
├── sort_order IntField
├── is_active BooleanField
└── created_at
```

### 价格筛选 (ScreeningPrice)

```
ScreeningPrice
├── label CharField
├── min_price DecimalField
├── max_price DecimalField (NULL表示无上限)
├── sort_order IntField
├── is_active BooleanField
└── created_at
```

### 商品扩展字段 (Product)

```
Product (新增字段)
├── video_url URLField (商品视频)
├── share_image_url URLField (分享图)
├── origin CharField (产地)
├── manufacturer CharField (生产厂家)
├── approval_number CharField (批准文号)
├── batch_number CharField (批号)
└── inventory_deduct_at CharField (下单扣减/付款扣减)
```

---

## 四、测试统计

| 模块 | 测试数 | 状态 |
|------|--------|------|
| 优惠券 | 3 | ✅ |
| 用户优惠券 | 1 | ✅ |
| 友情链接 | 1 | ✅ |
| 价格筛选 | 2 | ✅ |
| 商品视频/分享图 | 1 | ✅ |
| 商品产地/厂家 | 1 | ✅ |
| 库存扣减开关 | 1 | ✅ |
| **合计** | **10** | **全部通过** |

**累计测试**：P2(16) + P3(13) + P4(10) = **39 测试全部通过**

---

## 五、前端集成

### 侧边栏菜单

新增"电商增强"菜单组，包含：
- 优惠券
- 价格筛选
- 友情链接
- SEO设置

### API服务层

新增4个API模块：
- `couponApi` - 优惠券管理（领取/计算抵扣/管理CRUD）
- `linkApi` - 友情链接管理
- `screeningApi` - 价格筛选区间
- `interactionSearchApi` - 热门搜索排行

---

*报告生成时间：2026-05-23*
