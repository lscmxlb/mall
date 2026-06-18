# 客户端 H5 开发文档

> 版本：v1.0 | 日期：2026-05-26 | 状态：初稿

---

## 一、产品概述

### 1.1 产品定位

本平台是一个**多商户电商 marketplace**，客户端面向 C 端消费者，提供商品浏览、下单购买、售后维权、优惠券领取等完整购物体验。

### 1.2 技术选型

| 项目 | 选型 | 说明 |
|---|---|---|
| 前端框架 | Vue 3 / React（待定） | H5 SPA 应用 |
| UI 组件 | Vant / Ant Design Mobile | 移动端组件库 |
| 打包工具 | Vite | 快速构建 |
| 运行环境 | H5 浏览器 + 微信 WebView | 同一套代码，嵌入小程序 WebView |
| 后端 API | 已有 Django REST Framework | Base URL: `/api` |
| 认证方式 | Session Cookie + CSRF Token | 浏览器环境自动携带 |

### 1.3 后端地址

- **开发环境**：`http://127.0.0.1:8020`（Vite 代理 `/api` 到后端）
- **生产环境**：同域名 `/api` 前缀

### 1.4 认证机制

后端使用 **Django Session** 认证（非 JWT），H5 在浏览器中通过 Cookie 自动维持会话，需处理 CSRF Token。

**认证流程：**
1. 首次访问调用 `GET /api/auth/csrf/` 获取 CSRF Cookie
2. 登录时 POST 携带 CSRF Token（Header: `X-CSRFToken`）
3. 登录成功后 Session 有效期 1 小时，每次请求自动续期
4. 收到 401 响应时跳转登录页

**支持的登录方式：**
- 用户名/密码登录（`POST /api/auth/login/`）
- 手机号+验证码登录（`POST /api/auth/sms/login/`）—— 移动端推荐方式

---

## 二、客户端功能模块总览

```
客户端 H5
├── 1. 用户系统
│   ├── 手机号注册
│   ├── 用户名/密码登录
│   ├── 个人信息管理
│   └── 收货地址管理
├── 2. 首页
│   ├── Banner 轮播
│   ├── 导航入口
│   ├── 推荐商品
│   └── 公告/文章
├── 3. 商品浏览
│   ├── 商品列表（分页、筛选、排序）
│   ├── 商品分类
│   ├── 商品详情（图文、规格 SKU、评价）
│   ├── 搜索（历史、热门）
│   └── 商品收藏
├── 4. 购物车
│   ├── 加购/改量/删除
│   ├── 批量选择
│   └── 失效商品检测
├── 5. 订单
│   ├── 确认下单（选择地址、优惠券）
│   ├── 订单列表（按状态筛选）
│   ├── 订单详情（物流、退款入口）
│   ├── 取消订单
│   └── 确认收货
├── 6. 支付
│   ├── 创建支付记录
│   ├── 支付方式选择
│   └── 支付结果
├── 7. 售后
│   ├── 申请售后（仅退款/退货退款）
│   ├── 售后列表
│   └── 售后详情/取消
├── 8. 优惠券
│   ├── 可领取优惠券
│   ├── 我的优惠券
│   └── 下单时计算优惠
├── 9. 评价
│   ├── 商品评价列表
│   └── 提交评价
├── 10. 消息中心
│   ├── 系统消息
│   └── 订单消息
└── 11. 个人中心
    ├── 我的订单
    ├── 我的收藏
    ├── 我的优惠券
    ├── 我的售后
    ├── 浏览历史
    ├── 积分余额
    └── 设置
```

---

## 三、接口详细说明

### 3.1 用户系统

#### 3.1.1 获取 CSRF Token

```
GET /api/auth/csrf/
```

**响应**：设置 `csrftoken` Cookie，后续所有 POST/PUT/DELETE 请求需在 Header 中携带 `X-CSRFToken: <csrftoken值>`。

#### 3.1.2 用户注册

```
POST /api/users/create/
```

> **状态**：已开放 `AllowAny`，无需登录即可注册。注册成功后自动创建 Session（等同于登录）。

**请求体：**
```json
{
  "username": "手机号或用户名",
  "phone": "13800138000",
  "password": "123456",
  "nickname": "我的昵称"
}
```

**必填字段**：`username`、`password`（最小长度 6）
**可选字段**：`name`、`email`、`phone`、`nickname`、`gender`、`city`、`address`、`is_active`

**响应（201）：**
```json
{
  "id": 10,
  "username": "13800138000",
  "name": "",
  "email": "",
  "phone": "13800138000",
  "nickname": "我的昵称",
  "gender": "",
  "city": "",
  "address": "",
  "is_active": true,
  "date_joined": "2026-05-26T10:00:00Z",
  "last_login": "2026-05-26T10:00:00Z",
  "role_name": "无角色"
}
```

#### 3.1.3 登录

```
POST /api/auth/login/
Content-Type: application/json
X-CSRFToken: <token>
```

**请求体：**
```json
{
  "username": "用户名或手机号",
  "password": "密码"
}
```

**响应（200）：**
```json
{
  "id": 1,
  "username": "liu",
  "email": "liu@example.com",
  "is_superuser": false,
  "is_staff": false
}
```

**失败响应：**
```json
{ "message": "用户名或密码错误" }  // 401
```

#### 3.1.3.1 发送手机验证码

```
POST /api/auth/sms/send/
Content-Type: application/json
```

**请求体：**
```json
{
  "phone": "13800138000"
}
```

**响应（200）：**
```json
{ "message": "验证码已发送" }
```

**说明：**
- 验证码为 6 位数字，有效期 5 分钟
- 同一手机号 60 秒内只能获取一次
- 生产环境使用阿里云短信服务（需配置 `sms_access_key_id`/`sms_access_key_secret`/`sms_sign_name`/`sms_template_code`）
- 开发模式（配置缺失时自动降级）：验证码打印到后端控制台（终端）

#### 3.1.3.2 手机号+验证码登录

```
POST /api/auth/sms/login/
Content-Type: application/json
```

**请求体：**
```json
{
  "phone": "13800138000",
  "code": "123456"
}
```

**响应（200）：**
```json
{
  "id": 1,
  "username": "phone_13800138000",
  "phone": "13800138000",
  "nickname": "",
  "is_new_user": false
}
```

**说明：** 首次使用该手机号登录时会自动创建用户账号。

#### 3.1.4 获取当前用户信息

```
GET /api/auth/user/
```

**响应（200）：**
```json
{
  "id": 1,
  "username": "liu",
  "email": "liu@example.com",
  "is_superuser": false,
  "is_staff": false,
  "first_name": "",
  "last_name": ""
}
```

#### 3.1.5 检查登录状态

```
GET /api/auth/check-session/
```

**响应：**
```json
{ "valid": true }   // 或 false
```

#### 3.1.6 登出

```
POST /api/auth/logout/
```

#### 3.1.7 更新个人信息

```
PUT /api/users/<user_id>/
```

**请求体（部分更新，PATCH）：**
```json
{
  "nickname": "新昵称",
  "gender": "male",
  "city": "北京",
  "address": "朝阳区xxx"
}
```

#### 3.1.8 收货地址管理

> **状态**：已确认模型字段，前后端已对齐。接口位于 `/api/users/addresses/` 系列。

| 接口 | 方法 | 路径 | 说明 |
|---|---|---|---|
| 地址列表 | GET | `/api/users/addresses/` | 返回当前登录用户的地址列表（`results` 数组） |
| 新增地址 | POST | `/api/users/address/create/` | 新增一个收货地址 |
| 修改地址 | PUT | `/api/users/address/<id>/update/` | 修改地址信息 |
| 删除地址 | DELETE | `/api/users/address/<id>/delete/` | 软删除（设置 `is_active=False`） |

**UserAddress 模型字段：**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `name` | string | 是 | 收货人姓名 |
| `phone` | string | 是 | 联系电话 |
| `province` | string | 是 | 省份 |
| `city` | string | 是 | 城市 |
| `district` | string | 是 | 区县 |
| `detail` | string | 是 | 详细地址 |
| `postal_code` | string | 否 | 邮编 |
| `is_default` | boolean | 否 | 是否默认地址，默认 false |

**新增地址请求体示例：**
```json
{
  "name": "张三",
  "phone": "13800138000",
  "province": "北京市",
  "city": "北京市",
  "district": "朝阳区",
  "detail": "xxx街道xxx号",
  "postal_code": "100000",
  "is_default": true
}
```

**地址列表响应示例：**
```json
{
  "results": [
    {
      "id": 1,
      "name": "张三",
      "phone": "13800138000",
      "province": "北京市",
      "city": "北京市",
      "district": "朝阳区",
      "detail": "xxx街道xxx号",
      "postal_code": "100000",
      "is_default": true
    }
  ]
}
```

#### 3.1.9 积分

| 接口 | 方法 | 路径 |
|---|---|---|
| 积分余额 | GET | `/api/users/integral/balance/` |
| 积分明细 | GET | `/api/users/integral/logs/` |

#### 3.1.10 浏览历史

| 接口 | 方法 | 路径 |
|---|---|---|
| 浏览历史 | GET | `/api/interaction/browse/history/` |
| 清除历史 | POST | `/api/interaction/browse/history/clear/` |

---

### 3.2 首页

#### 3.2.1 Banner 轮播

```
GET /api/display/slides/
```

**说明**：获取首页轮播图，返回图片 URL、跳转链接、标题。无需登录。

#### 3.2.2 导航入口

```
GET /api/display/navigation/
GET /api/display/quick-nav/
```

**说明**：获取首页导航菜单（金刚区），无需登录。

#### 3.2.3 首页 DIY 页面

```
GET /api/diy/pages/<page_code>/
```

**说明**：后台通过拖拽搭建的首页布局，返回 JSON 组件配置。`page_code` 如 `home`。

#### 3.2.4 文章/公告列表

```
GET /api/articles/?status=published
```

#### 3.2.5 友情链接

```
GET /api/links/
```

---

### 3.3 商品浏览

#### 3.3.1 商品列表

> **状态**：已添加分页支持，默认每页 20 条。仅返回 `status=published` 的商品。

```
GET /api/products/
```

**查询参数：**

| 参数 | 类型 | 说明 |
|---|---|---|
| `page` | int | 页码，默认 1 |
| `page_size` | int | 每页数量，默认 20 |
| `title` / `q` | string | 关键词搜索（标题或摘要模糊匹配） |
| `category_id` | int | 分类筛选 |
| `min_price` | number | 最低价格 |
| `max_price` | number | 最高价格 |
| `ordering` | string | 排序字段，默认 `-created_at`（最新在前） |

**响应（分页包装）：**
```json
{
  "count": 50,
  "page": 1,
  "page_size": 20,
  "results": [
    {
      "id": 49,
      "title": "商品名称",
      "slug": "product-slug",
      "summary": "商品简介",
      "content": "商品详情HTML",
      "status": "published",
      "price": "99.00",
      "original_price": "199.00",
      "stock": 100,
      "sku": "SKU001",
      "is_featured": true,
      "featured_image": {
        "id": 1,
        "url": "/media/products/xxx.jpg"
      },
      "categories": [...],
      "tags": [...]
    }
  ]
}
```
]
```

#### 3.3.2 商品详情

```
GET /api/products/<id>/
```

**额外信息需组合获取：**
- 商品图片：`GET /api/products/<id>/images/`
- 商品规格 SKU：`GET /api/products/<id>/spec-types/`
- 商品评价：`GET /api/reviews/?model=product&object_id=<id>`

#### 3.3.3 商品分类

```
GET /api/products/categories/
```

**说明**：树形结构分类数据，用于侧边栏筛选和分类页。

#### 3.3.4 品牌列表

```
GET /api/brand/list/
```

#### 3.3.5 搜索

| 接口 | 方法 | 路径 | 说明 |
|---|---|---|---|
| 搜索商品 | GET | `/api/search/products/?q=关键词` | 商品搜索 |
| 热门搜索 | GET | `/api/interaction/search/hot/` | 热门搜索词 |
| 搜索历史 | GET | `/api/interaction/search/history/` | 当前用户搜索历史 |
| 清除历史 | POST | `/api/interaction/search/history/clear/` | 清除搜索历史 |

#### 3.3.6 商品收藏

| 接口 | 方法 | 路径 | 说明 |
|---|---|---|---|
| 我的收藏 | GET | `/api/products/favors/` | 收藏列表 |
| 切换收藏 | POST | `/api/products/favor/toggle/` | 收藏/取消收藏 |

**收藏请求体：**
```json
{ "product_id": 49 }
```

---

### 3.4 购物车

#### 3.4.1 购物车列表

```
GET /api/cart/items/?page=1&page_size=50
```

**响应：**
```json
{
  "count": 3,
  "page": 1,
  "page_size": 50,
  "results": [
    {
      "id": 1,
      "product_id": 49,
      "product_name": "商品名称",
      "product_image": "/media/products/xxx.jpg",
      "price": "99.00",
      "sku_id": null,
      "sku_specs": [],
      "quantity": 2,
      "subtotal": "198.00"
    }
  ]
}
```

#### 3.4.2 加购

```
POST /api/cart/add/
```

**请求体：**
```json
{
  "product_id": 49,
  "sku_id": 5,        // 可选，有 SKU 时传
  "quantity": 1       // 可选，默认 1
}
```

#### 3.4.3 其他购物车操作

| 操作 | 方法 | 路径 | 请求体 |
|---|---|---|---|
| 更新数量 | POST | `/api/cart/update/` | `{ "item_id": 1, "quantity": 3 }` |
| 删除单项 | POST | `/api/cart/remove/` | `{ "item_id": 1 }` |
| 批量删除 | POST | `/api/cart/remove_batch/` | `{ "item_ids": [1,2,3] }` |
| 清空 | POST | `/api/cart/clear/` | `{}` |
| 购物车数量 | GET | `/api/cart/count/` | - |
| 检测失效商品 | GET | `/api/cart/check-invalid/` | - |

---

### 3.5 订单

#### 3.5.1 创建订单（C 端下单）

> **状态**：已实现后端自动计算总价、库存校验、优惠券折扣。前端无需传递 `unit_price` 和 `total_price`，后端会根据商品实际价格计算。

```
POST /api/orders/create/
```

**请求体：**
```json
{
  "order_type": "normal",
  "payment_method": "wechat",
  "shipping_address": "北京市朝阳区xxx街道xxx号",
  "billing_address": "同收货地址",
  "notes": "买家留言",
  "city": "北京",
  "coupon_user_id": 5,
  "items": [
    {
      "product_id": 49,
      "quantity": 2
    }
  ]
}
```

**字段说明：**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `order_type` | string | 是 | 订单类型，默认 `normal` |
| `payment_method` | string | 是 | 支付方式：`wechat`/`alipay`/`balance`/`cod`/`bank_transfer` |
| `shipping_address` | string | 是 | 收货地址 |
| `items` | array | 是 | 订单项列表，仅需 `product_id` + `quantity` |
| `coupon_user_id` | int | 否 | 使用的优惠券 ID |
| `notes` | string | 否 | 买家留言 |
| `appointment_time` | datetime | 否 | 预约时间（服务型商品） |
| `service_address` | string | 否 | 服务地址 |
| `latitude` / `longitude` | float | 否 | 地理位置 |

**后端自动处理：**
1. 校验商品是否存在且状态为 `published`
2. 校验库存是否充足（不足则返回错误列表）
3. 使用商品实际价格计算 `total_amount`
4. 应用优惠券计算 `discount_amount` 和 `final_amount`
5. 扣减库存并记录库存日志
6. 更新商户订单数

**响应（201）：** 返回订单详情，包含 `order_number`、`total_amount`、`discount_amount`、`final_amount` 等。

#### 3.5.1.1 订单预览（计算总价，不创建订单）

```
POST /api/orders/preview/
```

**请求体：**
```json
{
  "items": [
    { "product_id": 49, "quantity": 2 },
    { "product_id": 50, "quantity": 1 }
  ],
  "coupon_user_id": 5
}
```

**响应（200）：**
```json
{
  "items": [
    {
      "product_id": 49,
      "product_name": "商品名称",
      "quantity": 2,
      "unit_price": 99.00,
      "subtotal": 198.00,
      "stock": 100
    }
  ],
  "total_amount": 198.00,
  "discount_amount": 20.00,
  "final_amount": 178.00,
  "coupon": {
    "id": 5,
    "name": "满100减20",
    "type": "discount",
    "discount": 20.00
  }
}
```

**用途**：下单前展示订单确认页时使用，验证库存和计算价格，不实际创建订单。

#### 3.5.2 订单列表

```
GET /api/orders/?page=1&page_size=20&status=pending
```

**status 筛选值：**

| 值 | 含义 |
|---|---|
| `pending` | 待付款/待处理 |
| `confirmed` | 已确认 |
| `shipped` | 已发货 |
| `delivered` | 已送达 |
| `cancelled` | 已取消 |
| `refunded` | 已退款 |

**响应：**
```json
{
  "count": 10,
  "page": 1,
  "page_size": 20,
  "results": [
    {
      "id": 1,
      "order_number": "ORD1234567890",
      "merchant_name": "商户名称",
      "status": "pending",
      "order_type": "normal",
      "total_amount": "198.00",
      "final_amount": "198.00",
      "items_count": 1,
      "created_at": "2026-05-26T10:00:00Z"
    }
  ]
}
```

#### 3.5.3 订单详情

```
GET /api/orders/<id>/
```

**响应包含：** 订单基本信息、商户信息、订单项列表、支付记录、退款记录。

**订单项详情接口：**
```
GET /api/orders/<order_id>/details/
```

**物流信息：**
```
GET /api/order/<order_id>/express/
```

#### 3.5.4 订单操作

| 操作 | 方法 | 路径 | 说明 |
|---|---|---|---|
| 取消订单 | POST | `/api/orders/<id>/cancel/` | 仅待处理状态可取消 |
| 确认收货 | POST | `/api/orders/<id>/confirm/` | 确认已收到商品 |
| 状态流转 | POST | `/api/orders/<id>/transition/` | 通用状态流转 |
| 再次购买 | POST | `/api/orders/<id>/repurchase/` | 一键加购同样商品 |

**状态流转规则：**
```
pending → confirmed / cancelled
confirmed → shipped / refunded
shipped → delivered
delivered → refunded
```

#### 3.5.5 订单日志

```
GET /api/orders/<order_id>/logs/
```

---

### 3.6 支付

#### 3.6.1 创建支付

```
POST /api/orders/payments/create/
```

**请求体：**
```json
{
  "order": 1,
  "amount": 198.00,
  "payment_method": "wechat"
}
```

**说明**：创建支付记录后，根据 `payment_method` 调起对应支付（微信 JSAPI/支付宝 H5 等）。后端当前直接标记为 `success`，后续需对接真实支付网关。

#### 3.6.2 支付列表

```
GET /api/orders/payments/?order=1
```

#### 3.6.3 手动标记支付（P5）

```
POST /api/orders/<id>/manual-pay/
```

---

### 3.7 退款

#### 3.7.1 申请退款

```
POST /api/orders/refunds/create/
```

**请求体：**
```json
{
  "order": 1,
  "amount": 198.00,
  "reason": "商品与描述不符"
}
```

**注意**：只有 `confirmed`/`shipped`/`delivered` 状态的订单可申请退款。

#### 3.7.2 退款列表

```
GET /api/orders/refunds/?page=1&page_size=20
```

#### 3.7.3 退款详情

```
GET /api/orders/refunds/<id>/
```

---

### 3.8 售后

#### 3.8.1 申请售后

```
POST /api/aftersale/apply/
```

**请求体：**
```json
{
  "order_id": 1,
  "type": "return_refund",       // 或 "only_refund"
  "amount": 198.00,
  "reason": "商品有质量问题",
  "images": ["/media/uploads/1.jpg", "/media/uploads/2.jpg"]
}
```

**说明**：只有 `confirmed`/`shipped`/`delivered` 状态的订单可申请售后。同一订单同时只能有一个进行中的售后。

#### 3.8.2 售后列表

```
GET /api/aftersale/list/?page=1&page_size=20&status=pending
```

**status 值：** `pending`/`reviewing`/`waiting_return`/`returned`/`completed`/`cancelled`/`rejected`

#### 3.8.3 售后详情

```
GET /api/aftersale/<id>/
```

#### 3.8.4 取消售后

```
POST /api/aftersale/cancel/
```

**请求体：**
```json
{ "aftersale_id": 1 }
```

---

### 3.9 优惠券

#### 3.9.1 可领取的优惠券

```
GET /api/coupons/
```

**说明**：返回当前用户未领取的、有效期内的优惠券。

#### 3.9.2 领取优惠券

```
POST /api/coupons/<coupon_id>/claim/
```

**响应：**
```json
{ "message": "领取成功" }     // 201
```

**可能的错误：**
```json
{ "error": "优惠券不存在" }
{ "error": "优惠券不在有效期内" }
{ "error": "已领取过该优惠券" }
{ "error": "优惠券已领完" }
```

#### 3.9.3 我的优惠券

```
GET /api/coupons/my/?status=unused
```

**status 值：** `unused`/`used`/`expired`

#### 3.9.4 计算优惠金额

```
POST /api/coupons/<coupon_user_id>/calculate/
```

**请求体：**
```json
{
  "order_amount": 198.00
}
```

**响应：**
```json
{
  "coupon_name": "满100减20",
  "coupon_type": "discount",
  "order_amount": 198.00,
  "discount": 20.00,
  "final_amount": 178.00
}
```

**优惠券类型说明：**

| 类型 | 说明 |
|---|---|
| `discount` | 固定金额减免，`value` 为减免金额 |
| `percentage` | 折扣，`value` 为折扣比例（如 0.8 = 8折） |
| `free_shipping` | 包邮券，不抵扣金额 |

---

### 3.10 评价

#### 3.10.1 评价列表

```
GET /api/reviews/?product_id=49&page=1&page_size=10
```

**响应**：返回该商品的评价列表，包含评分、内容、图片、商家回复。

#### 3.10.2 商品评价统计

```
GET /api/reviews/merchant/<merchant_id>/stats/
```

#### 3.10.3 提交评价

```
POST /api/reviews/create/
```

**请求体：**
```json
{
  "order_id": 1,
  "product_id": 49,
  "rating": 5,
  "content": "商品很好",
  "images": [1, 2]   // MediaFile ID 列表
}
```

#### 3.10.4 点赞评价

```
POST /api/reviews/<id>/like/
```

---

### 3.11 消息中心

```
GET  /api/interaction/messages/
GET  /api/interaction/messages/<id>/
POST /api/interaction/messages/mark-read/
POST /api/interaction/messages/clear/
```

**消息类型：** `system`/`order`/`aftersale`/`promotion`/`personal`

---

## 四、页面路由设计

```
/                       首页
/login                  登录
/register               注册
/products               商品列表
/products/:id           商品详情
/search                 搜索结果
/cart                   购物车
/checkout               确认下单
/orders                 订单列表
/orders/:id             订单详情
/orders/:id/pay         订单支付
/aftersales             售后列表
/aftersales/apply/:orderId  申请售后
/aftersales/:id         售后详情
/coupons                可领取优惠券
/my/coupons             我的优惠券
/reviews                我的评价
/reviews/create/:orderId  提交评价
/messages               消息中心
/user                   个人中心
/user/profile           个人资料
/user/addresses         收货地址
/user/favorites         我的收藏
/user/history           浏览历史
/user/integral          积分明细
/user/settings          设置
```

---

## 五、后端需补充/调整的接口

### 5.1 已完成（P0 — 可开始客户端开发）

| 序号 | 内容 | 状态 |
|---|---|---|
| 1 | **用户注册接口** | ✅ `POST /api/users/create/` 已开放 `AllowAny`，注册成功后自动创建 Session |
| 2 | **手机号+验证码登录** | ✅ 新增 `POST /api/auth/sms/send/` + `POST /api/auth/sms/login/`，首次登录自动创建用户 |
| 3 | **地址模型确认** | ✅ 已确认模型字段：`name`/`phone`/`province`/`city`/`district`/`detail`/`postal_code`/`is_default`，客户端接口已存在 |
| 4 | **商品列表分页** | ✅ 已添加分页支持（page/page_size），仅返回 `status=published` 的商品，支持搜索/分类/价格筛选/排序 |
| 5 | **订单创建自动计算** | ✅ 已实现后端自动校验商品状态/库存、按实际价格计算总额、支持优惠券抵扣、扣减库存并记录日志。新增 `POST /api/orders/preview/` 预览接口 |

### 5.2 建议补充（P1）

| 序号 | 内容 | 说明 |
|---|---|---|
| 6 | **微信/支付宝 H5 支付对接** | 当前 `payment_create` 直接标记成功，需对接真实支付回调 |
| 7 | **商品评价时关联订单** | 确保只有购买过该商品的用户才能评价 |
| 8 | **SKU 规格选择接口** | 商品详情页需要根据 `spec-types` 和 `skus` 构建规格选择器 |
| 9 | **Token 认证支持** | 除 Session 外，支持 DRF Token 认证，方便小程序端（无 Cookie 环境） |

### 5.3 体验优化（P2）

| 序号 | 内容 | 说明 |
|---|---|---|
| 10 | **图片 CDN / 缩略图** | 商品列表使用缩略图，详情页使用原图 |
| 11 | **物流轨迹查询** | 对接快递鸟/快递 100 等第三方物流查询 |
| 12 | **WebSocket 实时通知** | 订单状态变更、售后审核结果实时推送 |
| 13 | **分享链接** | 商品详情页生成分享链接，支持微信分享 |

---

## 六、数据结构关键模型

### 6.1 用户模型（User）

```python
id, username, name, email, phone,
nickname, gender, city, address,
is_active, user_status, is_deleted,
date_joined, last_login
```

### 6.2 商品模型（Product）

```python
id, title, slug, summary, content,
status(draft/published/archived),
price, original_price, stock, sku,
weight, dimensions, is_featured,
merchant_id, categories[], tags[],
featured_image, published_at
```

### 6.3 订单模型（Order）

```python
id, order_number, user_id, merchant_id,
status(pending/confirmed/shipped/delivered/cancelled/refunded),
order_type, total_amount, discount_amount, final_amount,
payment_method, shipping_address, billing_address,
notes, appointment_time, service_address,
latitude, longitude, distance, order_source
```

### 6.4 订单项（OrderItem）

```python
id, order_id, product_id, product_name,
quantity, unit_price, total_price, sku
```

### 6.5 优惠券（Coupon）

```python
id, name, type(discount/percentage/free_shipping),
value, min_order_amount, max_discount,
total_count, used_count,
start_at, end_at, status
```

### 6.6 售后（OrderAftersale）

```python
id, order_id, user_id,
type(only_refund/return_refund),
amount, reason, images(JSON),
status(pending/reviewing/waiting_return/returned/completed/cancelled/rejected)
```

---

## 七、技术注意事项

### 7.1 CSRF 处理

H5 浏览器环境下：
1. 页面加载后调用 `GET /api/auth/csrf/` 获取 Cookie
2. 所有 POST/PUT/DELETE/PATCH 请求 Header 携带 `X-CSRFToken`
3. 从 Cookie 中读取 `csrftoken` 值

```javascript
function getCsrfToken() {
  const match = document.cookie.match(/csrftoken=([^;]+)/);
  return match ? match[1] : '';
}
```

### 7.2 Session 过期处理

- 后端 Session 有效期 1 小时，`SESSION_SAVE_EVERY_REQUEST = True`（每次请求续期）
- 前端收到 `401` 响应时清除本地用户状态并跳转 `/login`
- 前端可设置 50 分钟无操作提醒用户即将过期

### 7.3 图片 URL 拼接

后端返回的图片 URL 为相对路径（如 `/media/products/xxx.jpg`），前端需根据环境拼接完整 URL：

```javascript
const MEDIA_BASE = process.env.NODE_ENV === 'production'
  ? window.location.origin
  : 'http://127.0.0.1:8020';

const fullUrl = url.startsWith('http') ? url : `${MEDIA_BASE}${url}`;
```

### 7.4 分页响应格式

后端大部分列表接口返回以下格式：

```json
{
  "count": 100,
  "page": 1,
  "page_size": 20,
  "results": [...]
}
```

部分接口直接返回数组，前端需兼容两种格式。

### 7.5 状态枚举值汇总

**订单状态：** `pending` → `confirmed` → `shipped` → `delivered`，任意阶段可 `cancelled`（仅 pending）或 `refunded`（confirmed 之后）

**商品状态：** `draft`（草稿）/ `published`（已发布）/ `archived`（已归档）

**售后状态：** `pending`（待审核）/ `reviewing`（审核中）/ `waiting_return`（待退货）/ `returned`（已退货）/ `completed`（已完成）/ `cancelled`（已取消）/ `rejected`（已拒绝）

**支付方式：** `wechat` / `alipay` / `balance` / `cod`（货到付款）/ `bank_transfer`

---

## 八、开发阶段建议

### 第一阶段（MVP）

| 模块 | 页面 |
|---|---|
| 用户注册/登录 | 登录页、注册页 |
| 首页 | Banner + 导航 + 推荐商品 |
| 商品浏览 | 列表、分类、搜索、详情 |
| 购物车 | 加购、列表、结算入口 |
| 下单 | 确认页、地址选择 |
| 我的订单 | 列表、详情、取消、确认收货 |
| 个人中心 | 入口聚合页 |

### 第二阶段

| 模块 | 页面 |
|---|---|
| 支付对接 | 微信支付、支付宝 |
| 优惠券 | 领取、使用 |
| 售后 | 申请、列表、详情 |
| 评价 | 提交、查看 |
| 收藏 | 收藏/取消、收藏列表 |

### 第三阶段

| 模块 | 页面 |
|---|---|
| 积分系统 | 余额、明细、抵扣 |
| 消息中心 | 系统消息、订单消息 |
| 浏览历史 | 记录、清除 |
| 物流追踪 | 物流信息查询 |
| 分享 | 微信分享、小程序分享 |

---

## 九、微信小程序适配说明

H5 代码通过 WebView 嵌入小程序时需注意：

1. **Cookie 不可用**：小程序 WebView 不支持 Cookie，需改用 **Token 认证**。后端需为 `/api/auth/login/` 返回 DRF Token（或新增 `/api/auth/login/token/` 接口）。
2. **微信 JS-SDK**：需通过 `wx.miniProgram.postMessage` 与小程序通信。
3. **支付**：小程序内支付需调用小程序的 `wx.requestPayment`，不能直接用 H5 支付。
4. **建议方案**：H5 和小程序共享同一套 API，H5 用 Session 认证，小程序用 Token 认证，后端同时支持两种认证方式（当前已配置 `TokenAuthentication + SessionAuthentication`，只需登录接口返回 Token 即可）。
