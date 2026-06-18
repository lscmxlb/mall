# Phase 3 (P2) 开发报告

> 开发日期：2026-05-23
> 对应版本：v0.3 体验优化版
> 对应文档：[FEATURE_GAP_ANALYSIS_V2.md](./FEATURE_GAP_ANALYSIS_V2.md)

---

## 一、开发内容概览

### 后端 - 新增3个App

| # | App | 模型 | 说明 |
|---|-----|------|------|
| 1 | **display** | Slide, Navigation, QuickNav | 轮播图 + 导航菜单 + 快捷菜单 |
| 2 | **interaction** | SearchHistory, GoodsBrowse, Message | 搜索历史 + 浏览记录 + 站内消息 |
| 3 | **store** | Store | 门店管理（到店自提） |

### 后端 - 现有App扩展

| # | App | 新增模型 | 说明 |
|---|-----|----------|------|
| 4 | **orders** | OrderExpress, OrderTraceSource | 发货信息 + 订单溯源 |
| 5 | **products** | GoodsCopy（复用Product） | 商品复制 |

### 前端 (5个组件)

| # | 组件 | 文件 | 说明 |
|---|------|------|------|
| 1 | 轮播图管理 | frontend/src/views/p2/SlideManagement.tsx | 轮播图CRUD + 时间控制 |
| 2 | 导航菜单管理 | frontend/src/views/p2/NavigationManagement.tsx | 多级导航管理 |
| 3 | 消息中心 | frontend/src/views/p2/MessageCenter.tsx | 消息列表 + 已读标记 |
| 4 | 订单溯源 | frontend/src/views/p2/TraceSourceView.tsx | 来源筛选 + 数据展示 |
| 5 | 门店管理 | frontend/src/views/p2/StoreManagement.tsx | 门店CRUD + 自提配置 |

### 新增路由

| 路径 | 组件 | 权限 |
|------|------|------|
| /slides | SlideManagement | 管理员 |
| /navigation | NavigationManagement | 管理员 |
| /messages | MessageCenter | 登录用户 |
| /trace-sources | TraceSourceView | 管理员 |
| /stores | StoreManagement | 管理员 |

### 数据库变更 (4次迁移)

| 迁移文件 | 说明 |
|----------|------|
| display/0001_initial | Slide + Navigation + QuickNav 3表 |
| interaction/0001_initial | SearchHistory + GoodsBrowse + Message 3表 |
| store/0001_initial | Store 1表 |
| orders/0008_... | OrderExpress + OrderTraceSource 2表 |

---

## 二、API 端点清单

### 轮播图 (/api/display/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/display/slides/ | 轮播图列表（公开） | 公开 |
| GET | /api/display/admin/slides/ | 轮播图管理列表 | 管理员 |
| POST | /api/display/admin/slides/create/ | 创建轮播图 | 管理员 |
| PUT | /api/display/admin/slides/:id/update/ | 更新轮播图 | 管理员 |
| DELETE | /api/display/admin/slides/:id/delete/ | 删除轮播图 | 管理员 |

### 导航菜单 (/api/display/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/display/navigation/ | 导航菜单列表 | 公开 |
| GET | /api/display/admin/navigation/ | 导航管理列表 | 管理员 |
| POST | /api/display/admin/navigation/create/ | 创建导航 | 管理员 |
| PUT | /api/display/admin/navigation/:id/update/ | 更新导航 | 管理员 |
| DELETE | /api/display/admin/navigation/:id/delete/ | 删除导航 | 管理员 |

### 快捷菜单 (/api/display/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/display/quick-nav/ | 快捷菜单列表 | 公开 |
| POST | /api/display/admin/quick-nav/create/ | 创建快捷菜单 | 管理员 |
| PUT | /api/display/admin/quick-nav/:id/update/ | 更新快捷菜单 | 管理员 |
| DELETE | /api/display/admin/quick-nav/:id/delete/ | 删除快捷菜单 | 管理员 |

### 搜索历史 (/api/interaction/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| POST | /api/interaction/search/record/ | 记录搜索 | 登录用户 |
| GET | /api/interaction/search/history/ | 搜索历史 | 登录用户 |
| DELETE | /api/interaction/search/history/clear/ | 清空搜索 | 登录用户 |

### 浏览记录 (/api/interaction/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/interaction/browse/history/ | 浏览历史 | 登录用户 |
| DELETE | /api/interaction/browse/history/clear/ | 清空浏览 | 登录用户 |

### 站内消息 (/api/interaction/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/interaction/messages/ | 消息列表 | 登录用户 |
| GET | /api/interaction/messages/:id/ | 消息详情（自动标记已读） | 登录用户 |
| POST | /api/interaction/messages/mark-read/ | 批量标记已读 | 登录用户 |
| DELETE | /api/interaction/messages/clear/ | 清空消息 | 登录用户 |

### 门店 (/api/store/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/store/list/ | 门店列表（公开） | 公开 |
| GET | /api/store/admin/list/ | 门店管理列表 | 管理员 |
| POST | /api/store/admin/create/ | 创建门店 | 管理员 |
| PUT | /api/store/admin/:id/update/ | 更新门店 | 管理员 |
| DELETE | /api/store/admin/:id/delete/ | 删除门店 | 管理员 |

### 发货信息 (/api/orders/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| POST | /api/orders/orders/:id/express/ | 录入发货信息 | 管理员 |
| GET | /api/orders/order/:id/express/ | 查看发货信息 | 登录用户 |

### 订单溯源 (/api/orders/)

| 方法 | 路径 | 说明 | 权限 |
|------|------|------|------|
| GET | /api/orders/trace-sources/ | 溯源列表 | 管理员 |

---

## 三、数据模型设计

### 轮播图 (Slide)

```
Slide
├── title CharField
├── image_url CharField
├── position (home/category/product)
├── target_type (product/category/article/url)
├── target_id / target_url
├── sort_order IntField
├── is_active BooleanField
├── start_at / end_at DateTimeField
├── click_count IntField
└── created_at / updated_at
```

### 站内消息 (Message)

```
Message
├── user FK → User
├── type (system/order/aftersale/promotion/personal)
├── title CharField
├── content TextField
├── is_read BooleanField
├── related_type / related_id
├── sender FK → User
└── created_at / read_at
```

### 门店 (Store)

```
Store
├── name / code CharField
├── phone CharField
├── province / city / district / address
├── latitude / longitude DecimalField
├── business_hours CharField
├── status (open/closed/maintenance)
├── manager CharField
└── is_pickup_point BooleanField
```

### 发货信息 (OrderExpress)

```
OrderExpress
├── order OneToOne → Order
├── express FK → Express
├── tracking_no CharField
├── sender_name / sender_phone
└── shipped_at DateTimeField
```

### 订单溯源 (OrderTraceSource)

```
OrderTraceSource
├── order FK → Order
├── source_type (organic/search/ad/share/coupon/affiliate/qr_code)
├── source_name / campaign_id
├── utm_source / utm_medium / utm_campaign
├── referrer_url URLField
├── share_user FK → User
└── created_at
```

---

## 四、测试统计

| 模块 | 测试数 | 状态 |
|------|--------|------|
| 轮播图 | 2 | ✅ |
| 导航菜单 | 2 | ✅ |
| 快捷菜单 | 1 | ✅ |
| 搜索历史 | 2 | ✅ |
| 浏览记录 | 2 | ✅ |
| 站内消息 | 2 | ✅ |
| 门店管理 | 2 | ✅ |
| 发货信息 | 1 | ✅ |
| 订单溯源 | 1 | ✅ |
| 商品复制 | 1 | ✅ |
| **合计** | **16** | **全部通过** |

---

*报告生成时间：2026-05-23*
