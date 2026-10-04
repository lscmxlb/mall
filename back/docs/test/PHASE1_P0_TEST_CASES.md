# Phase 1 (P0) 测试用例清单

> 测试日期：2026-05-23
> 测试框架：Django TestCase + pytest
> 运行命令：`python manage.py test cart products.tests_sku orders.tests_aftersale`

---

## 一、购物车模块 (cart/tests.py)

### 模型测试 (CartModelTest)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_create_cart_item | 创建购物车项，验证数量和总价计算 | ✅ |
| 2 | test_unique_constraint_get_or_create | 唯一约束验证，重复创建走 get_or_create | ✅ |

### API 测试 (CartAPITest)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 3 | test_add_to_cart_unauthenticated | 未认证用户返回 401/403 | ✅ |
| 4 | test_add_to_cart | 正常添加商品到购物车 | ✅ |
| 5 | test_add_duplicate_increments_quantity | 重复添加自动合并增加数量 | ✅ |
| 6 | test_add_nonexistent_product | 添加不存在的商品返回 404 | ✅ |
| 7 | test_cart_list | 购物车列表，验证分页和数据格式 | ✅ |
| 8 | test_cart_update | 更新购物车项数量 | ✅ |
| 9 | test_cart_remove | 移除单个购物车项 | ✅ |
| 10 | test_cart_clear | 清空整个购物车 | ✅ |
| 11 | test_cart_count | 购物车商品总数 | ✅ |
| 12 | test_remove_batch | 批量移除购物车项 | ✅ |

---

## 二、SKU 规格模块 (products/tests_sku.py)

### 模型测试 (SKUModelTest)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_spec_type_creation | 创建规格类型（颜色/尺码） | ✅ |
| 2 | test_spec_value_creation | 创建规格值（红色/XL） | ✅ |
| 3 | test_sku_creation | 创建 SKU 并关联规格值 | ✅ |
| 4 | test_sku_cascade_delete | 商品删除时 SKU 级联删除 | ✅ |
| 5 | test_product_has_specs_field | Product.has_specs 字段读写 | ✅ |
| 6 | test_multiple_spec_types | 多规格类型 + M2M 关联 | ✅ |
| 7 | test_spec_type_ordering | 规格类型按 sort_order 排序 | ✅ |
| 8 | test_sku_string_representation | SKU __str__ 包含规格名称和价格 | ✅ |
| 9 | test_bulk_sku_creation_scenario | 3颜色 × 3尺码 = 9个SKU 批量场景 | ✅ |

---

## 三、售后模块 (orders/tests_aftersale.py)

### 模型测试 (AftersaleModelTest)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_create_aftersale | 创建售后申请，验证默认状态为 pending | ✅ |
| 2 | test_status_history | 售后状态变更历史记录 | ✅ |

### API 测试 (AftersaleAPITest)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 3 | test_apply_aftersale | 正常申请售后 | ✅ |
| 4 | test_apply_aftersale_missing_fields | 缺少必填字段返回 400 | ✅ |
| 5 | test_apply_aftersale_wrong_status | 不允许的订单状态返回 400 | ✅ |
| 6 | test_apply_duplicate | 重复申请返回 400 | ✅ |
| 7 | test_aftersale_list_user_scope | 用户只能看自己的售后 | ✅ |
| 8 | test_aftersale_detail | 售后详情+状态历史 | ✅ |
| 9 | test_cancel_aftersale | 用户取消待审核售后 | ✅ |
| 10 | test_cancel_non_pending | 取消非待审核售后返回 400 | ✅ |
| 11 | test_admin_audit_approve | 管理员批准售后(仅退款→完成) | ✅ |
| 12 | test_admin_audit_reject | 管理员拒绝售后 | ✅ |
| 13 | test_admin_audit_non_pending | 审核非待审核售后返回 400 | ✅ |
| 14 | test_return_refund_flow | 退货退款完整流程：申请→批准→确认退货 | ✅ |

### 模型测试 (OrderStatusHistoryTest)

| # | 测试方法 | 测试内容 | 状态 |
|---|----------|----------|------|
| 1 | test_create_status_history | 创建订单状态历史记录 | ✅ |

---

## 四、测试统计

| 模块 | 测试数 | 通过 | 说明 |
|------|--------|------|------|
| 购物车 | 12 | 12 | 模型 2 + API 10 |
| SKU规格 | 9 | 9 | 模型 9 |
| 售后流程 | 15 | 15 | 模型 3 + API 12 |
| **合计** | **36** | **36** | 全部通过 |

---

## 五、API 端到端验证 (curl)

| # | 测试流程 | 验证点 | 状态 |
|---|----------|--------|------|
| 1 | 购物车添加→列表→更新→清空 | 数据正确持久化 | ✅ |
| 2 | 售后申请→列表→详情→管理员审核 | 状态机正确流转 | ✅ |
| 3 | 管理员仪表盘统计 | 数据聚合正确 | ✅ |
| 4 | 用户列表(分页+搜索) | 数据格式正确 | ✅ |

---

## 六、运行方式

```bash
# 运行全部 P0 测试
python manage.py test cart products.tests_sku orders.tests_aftersale

# 单独运行某个模块
python manage.py test cart                    # 购物车
python manage.py test products.tests_sku      # SKU规格
python manage.py test orders.tests_aftersale  # 售后流程

# 运行单个测试
python manage.py test cart.tests.CartAPITest.test_add_to_cart
```

---

*测试清单生成时间：2026-05-23*
