# Django 项目功能补充规划文档 v2.0

> 基于 ShopXO 电商系统功能对比分析
> 文档版本：v2.0 | 更新日期：2026-05-22

---

## 一、项目现状

| 项目 | 状态 |
|------|------|
| 当前版本 | v0.1 基础功能版 |
| 备份文件 | django01.zip + django_db_backup_0.1_20260522.sqlite3 |
| ShopXO 对标 | v0.2 Shop基本功能版 |

---

## 二、完整功能差距分析（83表 → Django）

### 2.1 用户&账号体系（缺失 5/9 表）

| 缺失表 | 功能说明 | 优先级 |
|--------|----------|--------|
| `sxo_user` 增强 | 会员码(number_code)、锁定积分(locking_integral)、推荐人(referrer) | P1 |
| `sxo_user_address` | 用户收货地址管理 | P1 |
| `sxo_user_platform` | 多平台账号绑定（微信/支付宝 openid） | P1 |
| `sxo_user_integral_log` | 积分流水记录 | P1 |
| `sxo_admin` | 管理员表 | P0 |

### 2.2 商品体系（缺失 12/19 表）

| 缺失表 | 功能说明 | 优先级 |
|--------|----------|--------|
| `sxo_goods` 增强 | 多规格标识、8种配送类型、虚拟商品、起购限购 | P0 |
| `sxo_goods_spec_base` | SKU基础规格（价格/库存/编码/条形码） | P0 |
| `sxo_goods_spec_type` | 规格类型（颜色/尺码） | P0 |
| `sxo_goods_spec_value` | 规格值（红色/XL） | P0 |
| `sxo_goods_spec_template` | 规格模板 | P1 |
| `sxo_goods_params` | 商品参数值 | P1 |
| `sxo_goods_params_template` | 参数模板 | P1 |
| `sxo_goods_params_template_config` | 参数模板配置项 | P1 |
| `sxo_goods_content_app` | APP端专属详情 | P2 |
| `sxo_brand` | 品牌 | P1 |
| `sxo_brand_category` | 品牌分类 | P1 |
| `sxo_goods_browse` | 浏览记录 | P2 |
| `sxo_goods_favor` | 收藏记录 | P1 |
| `sxo_goods_give_integral_log` | 购买赠积分日志 | P1 |

### 2.3 订单&支付（缺失 10/19 表）

| 缺失表 | 功能说明 | 优先级 |
|--------|----------|--------|
| `sxo_order_detail` | 订单商品明细快照 | P0 |
| `sxo_order_address` | 收货地址快照 | P1 |
| `sxo_order_express` | 发货快递信息 | P1 |
| `sxo_order_status_history` | 订单状态变更历史 | P1 |
| `sxo_order_aftersale` | 售后申请主表 | P0 |
| `sxo_order_aftersale_status_history` | 售后状态历史 | P0 |
| `sxo_order_extraction_code` | 自提核销码 | P1 |
| `sxo_order_fictitious_value` | 虚拟商品核销值 | P2 |
| `sxo_order_goods_inventory_log` | 库存变动日志 | P1 |
| `sxo_order_trace_source` | 订单溯源（推广来源） | P2 |
| `sxo_cart` | 购物车 | P0 |
| `sxo_pay_request_log` | 支付请求日志 | P1 |

### 2.4 仓储&物流（缺失 4/5 表）

| 缺失表 | 功能说明 | 优先级 |
|--------|----------|--------|
| `sxo_warehouse` | 仓库信息 | P1 |
| `sxo_warehouse_goods` | 仓库商品库存 | P1 |
| `sxo_warehouse_goods_spec` | 仓库SKU级库存 | P1 |
| `sxo_express` | 快递公司配置 | P1 |
| `sxo_region` | 行政区划 | P2 |

### 2.5 内容&运营（缺失 9/14 表）

| 缺失表 | 功能说明 | 优先级 |
|--------|----------|--------|
| `sxo_diy` | DIY装修页面 | P2 |
| `sxo_slide` | 轮播广告 | P2 |
| `sxo_navigation` | PC/H5顶部导航 | P2 |
| `sxo_app_tabbar` | APP底部导航栏 | P3 |
| `sxo_app_home_nav` | APP首页导航 | P3 |
| `sxo_app_center_nav` | APP中部导航 | P3 |
| `sxo_quick_nav` | 快捷菜单 | P2 |
| `sxo_link` | 友情链接 | P2 |
| `sxo_search_history` | 用户搜索历史 | P2 |
| `sxo_screening_price` | 价格筛选区间 | P2 |

### 2.6 表单&媒体（缺失 2/5 表）

| 缺失表 | 功能说明 | 优先级 |
|--------|----------|--------|
| `sxo_form_input` | 自定义表单定义 | P3 |
| `sxo_form_input_data` | 表单提交数据 | P3 |

### 2.7 系统&日志（缺失 5/11 表）

| 缺失表 | 功能说明 | 优先级 |
|--------|----------|--------|
| `sxo_config` | 全局配置KV | P1 |
| `sxo_plugins` | 插件注册表 | P3 |
| `sxo_email_log` | 邮件发送日志 | P1 |
| `sxo_sms_log` | 短信发送日志 | P1 |
| `sxo_message` | 站内消息 | P2 |

---

## 三、核心功能补充清单

### Phase 1: P0 核心交易（必须实现）

| # | 功能 | 涉及表 | 工作量 | 说明 |
|---|------|--------|--------|------|
| 1 | **多规格SKU管理** | goods_spec_base/type/value | 5天 | 颜色尺码组合 |
| 2 | **完整订单状态** | order + status_history | 3天 | 7状态流转 |
| 3 | **购物车** | cart | 3天 | 加购/删改/失效 |
| 4 | **售后申请流程** | order_aftersale + status | 5天 | 仅退款/退货退款 |
| 5 | **管理员表** | admin | 2天 | 后台用户 |

### Phase 2: P1 运营基础

| # | 功能 | 涉及表 | 工作量 | 说明 |
|---|------|--------|--------|------|
| 1 | 规格模板/参数模板 | spec_template/params_template | 2天 | 一键导入 |
| 2 | 品牌管理 | brand/brand_category | 2天 | 品牌分类 |
| 3 | 积分系统 | user_integral_log | 3天 | 赠送/抵扣/锁定 |
| 4 | 仓库管理 | warehouse/warehouse_goods | 3天 | 多仓库库存 |
| 5 | 快递公司 | express | 1天 | 配送配置 |
| 6 | 收货地址 | user_address | 2天 | 增删改查 |
| 7 | 多平台绑定 | user_platform | 2天 | 微信/支付宝 |
| 8 | 收藏记录 | goods_favor | 1天 | 收藏/取消 |
| 9 | 全局配置 | config | 2天 | KV配置 |
| 10 | 短信/邮件 | sms_log/email_log | 2天 | 通知服务 |
| 11 | 订单快照 | order_detail/address | 2天 | 详情快照 |
| 12 | 库存日志 | goods_inventory_log | 1天 | 变动记录 |
| 13 | 支付日志 | pay_request_log | 1天 | 请求记录 |

### Phase 3: P2 体验优化

| # | 功能 | 涉及表 | 工作量 | 说明 |
|---|------|--------|--------|------|
| 1 | 轮播图 | slide | 1天 | 广告管理 |
| 2 | 导航菜单 | navigation | 2天 | PC/H5导航 |
| 3 | 快捷菜单 | quick_nav | 1天 | 悬浮菜单 |
| 4 | 搜索历史 | search_history | 1天 | 关键词记录 |
| 5 | 浏览记录 | goods_browse | 1天 | 历史记录 |
| 6 | 门店管理 | （扩展warehouse） | 2天 | 到店自提 |
| 7 | 发货信息 | order_express | 1天 | 快递单号 |
| 8 | 站内消息 | message | 2天 | 通知中心 |
| 9 | 订单溯源 | order_trace_source | 2天 | 推广来源 |
| 10 | 商品复制 | （扩展goods） | 0.5天 | 快速复制 |

### Phase 4: P3 高级功能

| # | 功能 | 涉及表 | 工作量 | 说明 |
|---|------|--------|--------|------|
| 1 | DIY页面装修 | diy | 10天 | 可视化拖拽 |
| 2 | 可视化表单 | form_input | 10天 | 30+字段 |
| 3 | 插件市场 | plugins | 10天 | 插件化架构 |
| 4 | 多语言 | config扩展 | 5天 | 国际化 |
| 5 | 存储驱动 | config扩展 | 5天 | OSS/COS |
| 6 | APP导航 | app_tabbar等 | 5天 | 移动端 |

---

## 四、数据模型设计要点

### 4.1 SKU规格模型

```python
# 规格类型
class GoodsSpecType(models.Model):
    goods = models.ForeignKey('Product', related_name='spec_types')
    name = models.CharField(max_length=50)  # 颜色、尺码
    
# 规格值
class GoodsSpecValue(models.Model):
    spec_type = models.ForeignKey(GoodsSpecType, related_name='values')
    name = models.CharField(max_length=50)  # 红色、S码
    
# SKU
class GoodsSpecBase(models.Model):
    goods = models.ForeignKey('Product', related_name='skus')
    price = DecimalField(max_digits=10, decimal_places=2)
    original_price = DecimalField(...)
    inventory = PositiveIntegerField(default=0)
    weight = DecimalField(max_digits=8, decimal_places=2)  # kg
    volume = DecimalField(max_digits=8, decimal_places=4)  # m³
    coding = CharField(max_length=50)  # SKU编码
    barcode = CharField(max_length=50)  # 条形码
    specs = models.ManyToManyField(GoodsSpecValue)  # 多对多
```

### 4.2 订单状态机

```
pending(待确认) → confirmed(已确认) → paid(已支付) → 
shipped(已发货) → delivered(已送达) → completed(已完成)
         ↓                              ↓
      cancelled                     refunded
         ↓
       closed
```

### 4.3 售后状态机

```
pending(待确认) → waiting_return(待退货) → reviewing(待审核) → completed(已完成)
                      ↓                      ↓
                   cancelled              rejected
```

---

## 五、接口规划（对标 ShopXO）

### 5.1 前台API

| 模块 | 接口 | 说明 |
|------|------|------|
| 用户 | /api/user/login, /reg, /token | 登录注册 |
| 商品 | /api/goods/detail, /spec, /stock | 商品详情 |
| 购物车 | /api/cart/add, /index | 购物车 |
| 订单 | /api/order/add, /pay, /cancel | 订单流程 |
| 售后 | /api/aftersale/apply | 售后申请 |

### 5.2 管理端API

| 模块 | 接口 | 说明 |
|------|------|------|
| 商品 | /admin/goods/save, /status | 商品CRUD |
| 订单 | /admin/order/delivery, /confirm | 发货确认 |
| 售后 | /admin/aftersale/audit | 审核售后 |
| 用户 | /admin/user/index, /detail | 用户管理 |

---

## 六、开发顺序建议

```
第1周：SKU规格模型 + 商品多规格前端
第2周：购物车 + 订单状态全流程
第3周：售后申请 + 退款流程
第4周：积分系统 + 支付日志
第5周：仓库/快递 + 库存管理
第6周：品牌/模板 + 运营工具
第7周：搜索/收藏/浏览 + 前端优化
第8周：数据统计 + 站点设置
```

---

## 七、总结

| 阶段 | 功能数 | 涉及表 | 预计工期 |
|------|--------|--------|----------|
| P0 | 5 | 8 | 18天 |
| P1 | 13 | 15 | 25天 |
| P2 | 10 | 10 | 15天 |
| P3 | 6 | 6 | 45天 |

**总计**：44个功能，39张表缺失，约 100+ 工作量
