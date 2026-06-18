# Phase 2 (P1) 测试用例清单

> 测试日期：2026-05-23
> 测试框架：Django TestCase
> 运行命令：`python manage.py test products.tests_p1`

---

## 一、品牌管理 (brand)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_brand_creation | 品牌创建 + 分类关联 + __str__ | ✅ |
| 2 | test_brand_category_ordering | 品牌分类按sort_order排序 | ✅ |

## 二、仓库管理 (warehouse)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_warehouse_creation | 仓库创建 + 默认仓库 + __str__ | ✅ |
| 2 | test_warehouse_default_switch | 默认仓库切换（新默认自动取消旧默认） | ✅ |
| 3 | test_warehouse_goods | 仓库商品关联 + __str__ | ✅ |

## 三、快递公司 (express)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_express_creation | 快递公司创建 + __str__ | ✅ |

## 四、通知日志 (notifications)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_sms_log_creation | 短信日志创建 + __str__ | ✅ |
| 2 | test_email_log_creation | 邮件日志创建 + __str__ | ✅ |

## 五、积分系统 (users - UserIntegralLog)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_integral_log_creation | 积分日志创建（注册奖励） | ✅ |

## 六、收货地址 (users - UserAddress)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_address_creation | 地址创建 + 默认地址 + __str__ | ✅ |
| 2 | test_default_address_switch | 默认地址切换 | ✅ |

## 七、多平台绑定 (users - UserPlatform)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_platform_binding | 平台绑定创建 + __str__ | ✅ |
| 2 | test_platform_unique_constraint | platform+openid唯一约束 | ✅ |

## 八、收藏记录 (products - GoodsFavor)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_favor_creation | 收藏创建 + 反向关联 | ✅ |
| 2 | test_favor_unique_constraint | user+product唯一约束 | ✅ |

## 九、规格模板 (products - SpecTemplate)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_spec_template_creation | 规格模板创建 + 规格值解析 | ✅ |

## 十、参数模板 (products - ParamsTemplate)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_params_template_creation | 参数模板创建 + JSON参数列表 | ✅ |

## 十一、全局配置 (batch - Config)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_config_creation | 配置创建 + 公开标记 + __str__ | ✅ |

## 十二、库存日志 (orders - GoodsInventoryLog)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_inventory_log_creation | 库存日志创建（采购入库） | ✅ |

## 十三、支付请求日志 (orders - PayRequestLog)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_pay_request_log_creation | 支付请求日志创建 + 关联订单 | ✅ |

## 十四、订单快照 (orders)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_order_detail_creation | 订单详情快照创建 | ✅ |
| 2 | test_order_address_creation | 订单地址快照创建 | ✅ |

---

## 测试统计

| 模块 | 测试数 | 通过 | 说明 |
|------|--------|------|------|
| 品牌管理 | 2 | 2 | 模型 2 |
| 仓库管理 | 3 | 3 | 模型 3 |
| 快递公司 | 1 | 1 | 模型 1 |
| 通知日志 | 2 | 2 | 模型 2 |
| 积分系统 | 1 | 1 | 模型 1 |
| 收货地址 | 2 | 2 | 模型 2 |
| 平台绑定 | 2 | 2 | 模型 2 |
| 收藏记录 | 2 | 2 | 模型 2 |
| 规格模板 | 1 | 1 | 模型 1 |
| 参数模板 | 1 | 1 | 模型 1 |
| 全局配置 | 1 | 1 | 模型 1 |
| 库存日志 | 1 | 1 | 模型 1 |
| 支付日志 | 1 | 1 | 模型 1 |
| 订单快照 | 2 | 2 | 模型 2 |
| **合计** | **22** | **22** | **全部通过** |

---

## 运行方式

```bash
# 运行全部 P1 测试
python manage.py test products.tests_p1

# 运行单个测试类
python manage.py test products.tests_p1.BrandModelTest
python manage.py test products.tests_p1.WarehouseModelTest

# 运行单个测试
python manage.py test products.tests_p1.BrandModelTest.test_brand_creation
```

---

*测试清单生成时间：2026-05-23*
