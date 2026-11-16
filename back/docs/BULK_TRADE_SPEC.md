# 大宗供应链交易系统开发 Spec（Trade，下一期）

> 状态：产品负责人 2026-11-16 拍板，作为**下一期独立改造项目**开发。
> 本期 M3 只做通用采购销售链，**不在通用 B2B 上叠加**；本 Spec 先行定稿，M3 中预留接口项。
> 适用品种：煤炭、农产品优先；钢材、化工同模型可扩展。四类均按过磅计量。

---

## 0. 决策与边界

### 0.1 本期拍板结论

| # | 决策 | 结论 |
|---|---|---|
| 1 | 通用 B2B | **保留**，按标准品销售链独立建设（M3-4） |
| 2 | 大宗交易 | **独立系统/独立 app `trade`**，不改造通用 B2B，不做"先通用再打补丁" |
| 3 | 计价方式 | 过磅计量（吨/千克），支持固定价、基准价+升贴水、暂定价、锁价 |
| 4 | 交易模式 | 现货、年度长协、竞拍 |
| 5 | 资金条款 | 定金/保证金 + 多付款节点，同时保留账期 |
| 6 | 物流 | 系统管理运输：派车、车辆/司机、运费计算与结算 |
| 7 | 质量 | 质量指标、化验结果、扣罚/升贴水公式，进入结算金额 |
| 8 | 地磅 | 必须接地磅系统（设备直连或中间件），本期仅预留适配接口 |
| 9 | 建设节奏 | 本 Spec 定稿；M3 预留接口；下一期按 T1–T6 实施 |

建议基线编号：**D32 大宗交易独立域**（待基线 v12 回填时正式登记）。

### 0.2 与现有域的关系

- **不进入** `orders`（B2C 商城），也**不进入** `sales`（通用 B2B）。
- **复用**：`partners`（客户/供应商/承运商）、`products` + `common_doc.UOM`（吨/千克换算）、`warehouse`（实际出入库与成本）、`accounting`（销售发票、应收）、`finance`（收款/核销/授信）、`workflow`（合同与价格审批）、`core`（编号/审计）。
- **独立**：合同条款、执行计划、过磅、质检、物流、结算、竞拍。平台抽佣 `settlement` 与销售员佣金仍与大宗结算无关。
- **链路总览**：

```
TradeContract（现货/长协/竞拍成交）
  → 定金/付款节点 → DeliveryPlan（分批）
  → DeliveryOrder + TransportOrder（派车）
  → WeighTicket（进出场过磅） + QualityInspection（化验）
  → Settlement（实提量 × 结算价 ± 质量奖罚 − 运费扣减）
  → SalesInvoice（accounting.Invoice sales） → Receivable → Payment → Allocation
```

---

## 1. 业务角色

| 角色 | 职责 |
|---|---|
| 销售/贸易员 | 合同、报价、客户价格协议、提货计划 |
| 合同审批人 | 价格/账期/授信超限审批 |
| 调度员 | 提货计划、派车、承运商与运价 |
| 司磅员 | 过磅、磅单补录、异常处理 |
| 质检员 | 取样、指标录入/化验室对接、判定 |
| 结算员 | 结算单、质量奖罚、运费扣减、开票 |
| 财务 | 定金/保证金、收付款、核销、授信 |
| 竞拍管理员 | 场次、标的、保证金、成交转合同 |

---

## 2. 交易模式

### 2.1 现货（spot）

一次或少数几次交付，合同签订后按付款节点收款，提货计划可一次性或短期分批。

### 2.2 年度长协（long_term）

年度框架约定总量、价格公式、质量标准和月度执行节奏；按月下达执行计划，按批次提货，按月度（或约定窗口）指数均价结算。

### 2.3 竞拍（auction）

创建场次与标的（品种/数量/起拍价/最小加价/封顶价），客户缴纳保证金后竞价，成交自动生成 `TradeContract`（`contract_type=auction`），保证金可转定金。

---

## 3. 领域模型

金额 `Decimal(18,4)`，数量 `Decimal(18,4)`（基本单位），单价 `Decimal(18,6)`，百分比 `Decimal(7,4)`，最终金额按 2 位四舍五入。所有业务表带 `org/department/created_by/created_at/updated_at`，单据继承 `common_doc.DocumentModel`。

### 3.1 合同与价格

| 模型 | 关键字段 | 说明 |
|---|---|---|
| `TradeContract` | `doc_no`、`partner`、`contract_type(spot/long_term/auction)`、`sign_date`、`valid_from/to`、`currency`、`uom`、`total_qty`、`tolerance_pct`、`min_order_qty`、`order_multiple`、`pricing_mode(fixed/floating/pending/locked)`、`price_index`、`premium`、`payment_term`、`deposit_required`、`deposit_amount`、`delivery_mode`、`freight_bearer`、`load_place`、`unload_place`、`quality_standard`、`status`、`owner` | 合同主表，条款唯一事实源 |
| `TradeContractLine` | `contract`、`line_no`、`sku`、`qty`、`uom`、`qty_base`、`pricing_mode`、`price_index`、`premium`、`fixed_price`、`quality_standard`、`delivery_period`、`tolerance_pct`、`min_order_qty`、`order_multiple` | 行级覆盖合同默认条款 |
| `PriceIndex` | `code`、`name`、`source(manual/api)`、`quote_unit`、`currency`、`uom`、`sampling_rule`、`is_active` | 基准价指数（如动力煤/玉米现货指数） |
| `PriceQuote` | `index`、`quote_date`、`price`、`source_ref`、`status` | 指数行情，按日/周采样 |
| `PriceLock` | `contract`、`contract_line`、`lock_date`、`lock_price`、`locked_by`、`reason` | 锁价记录，锁价后不随指数变动 |
| `CustomerPriceAgreement` | `partner`、`sku`、`uom`、`price`、`min_qty`、`valid_from/to`、`currency` | 一客一价/协议价，合同签订时校验 |

### 3.2 付款与授信

| 模型 | 关键字段 | 说明 |
|---|---|---|
| `TradePaymentNode` | `contract`、`seq`、`trigger(sign/before_delivery/arrival/acceptance/monthly/after_invoice)`、`ratio`、`amount`、`due_days`、`status` | 多付款节点；账期通过 `due_days` 保留 |
| `Deposit` | `contract`、`direction(receive/pay)`、`amount`、`due_date`、`status`、`payment` | 定金/保证金，可转货款或退还 |
| `CreditLimit` | `partner`、`currency`、`limit_amount`、`used_amount`、`status` | 客户授信，合同/发货前校验 |

### 3.3 交付与物流

| 模型 | 关键字段 | 说明 |
|---|---|---|
| `DeliveryPlan` | `contract`、`period`、`planned_qty`、`planned_date`、`status` | 长协月度/批次执行计划 |
| `DeliveryOrder` | `doc_no`、`contract`、`plan`、`partner`、`warehouse`、`transport_mode(road/rail/water/pickup)`、`load_place`、`unload_place`、`planned_qty`、`actual_qty`、`status` | 提货/发货执行单，完成后驱动 `warehouse.InOut` |
| `Vehicle` | `carrier`、`plate_no`、`vehicle_type`、`max_load`、`status` | 车辆档案 |
| `Driver` | `carrier`、`name`、`phone`、`id_no_masked`、`license_no`、`status` | 司机档案，证件脱敏 |
| `TransportOrder` | `delivery_order`、`carrier`、`vehicle`、`driver`、`freight_rate`、`freight_amount`、`freight_bearer`、`status` | 派车单 |
| `FreightSettlement` | `carrier`、`period`、`transport_orders`、`amount`、`status`、`payable` | 承运商运费结算，生成应付 |

### 3.4 计量与质量

| 模型 | 关键字段 | 说明 |
|---|---|---|
| `WeighbridgeDevice` | `code`、`name`、`protocol(serial/tcp/http/sdk)`、`endpoint`、`warehouse`、`is_active` | 地磅设备注册 |
| `WeighTicket` | `ticket_no`、`delivery_order`、`device`、`plate_no`、`gross_weight`、`tare_weight`、`net_weight`、`weigh_in_at`、`weigh_out_at`、`photos`、`source(device/manual)`、`operator`、`status` | 磅单；净重=毛重−皮重，以净重结算 |
| `QualityStandard` | `name`、`sku`/`category`、`indicators(JSON)`、`version`、`is_active` | 指标模板：名称、单位、下限、上限、目标值、奖罚规则 |
| `QualityInspection` | `inspection_no`、`delivery_order`、`sample_no`、`inspector`、`inspected_at`、`results(JSON)`、`conclusion(pass/downgrade/reject)`、`adjust_amount` | 化验/质检结果，直接算质量调整额 |

### 3.5 结算

| 模型 | 关键字段 | 说明 |
|---|---|---|
| `Settlement` | `doc_no`、`contract`、`partner`、`period`、`qty`、`avg_price`、`amount`、`quality_adjust`、`freight_deduction`、`other_adjust`、`final_amount`、`status`、`invoice` | 按实提量结算，驱动销售发票与应收 |
| `SettlementLine` | `settlement`、`delivery_order`、`weigh_ticket`、`qty`、`price`、`amount`、`quality_adjust` | 明细可追溯到磅单 |

### 3.6 竞拍

| 模型 | 关键字段 | 说明 |
|---|---|---|
| `Auction` | `code`、`title`、`mode(english/sealed)`、`start_at`、`end_at`、`deposit_rule`、`status` | 竞拍场次 |
| `AuctionLot` | `auction`、`sku`、`qty`、`uom`、`start_price`、`min_increment`、`buy_now_price`、`reserve_price`、`status` | 标的 |
| `AuctionBid` | `lot`、`partner`、`price`、`qty`、`deposit`、`status`、`created_at` | 出价；保证金校验 |
| `AuctionResult` | `lot`、`winner`、`deal_price`、`deal_qty`、`contract`、`status` | 成交结果，自动生成合同 |

---

## 4. 状态机

| 单据 | 状态流转 |
|---|---|
| `TradeContract` | `draft → pending_approval → active → executing → completed → closed`；`terminated`（审批驳回/违约终止） |
| `DeliveryPlan` | `planned → confirmed → executing → completed`；`cancelled` |
| `DeliveryOrder` | `planned → dispatched → weighing_in → loading → weighing_out → signed → settled → closed`；`cancelled` |
| `WeighTicket` | `pending → weighed_in → weighed_out → confirmed`；`voided`（异常作废） |
| `QualityInspection` | `pending → sampled → testing → confirmed`；`rejected` |
| `Settlement` | `draft → confirmed → invoiced → received → closed`；`voided` |
| `Auction` | `draft → published → bidding → closed → awarded`；`cancelled` |
| `TransportOrder` | `dispatched → loaded → in_transit → delivered → settled`；`cancelled` |

单据动作沿用 `common_doc.engine.apply_action`；过账走 `register_posting_adapter`。结算完成 → 生成销售发票 → 应收；定金/收款走 `finance.Payment` 与核销。

---

## 5. 计价与结算规则

### 5.1 结算数量

```
净重 = 毛重 − 皮重（同一车次进出场两次称重）
结算数量 = Σ 净重（按基本单位折算）
允许范围：合同总量 × (1 ± tolerance_pct)
超出溢短装：默认按合同价结算并标记超差，或按条款只结算合同量（合同字段配置）
```

### 5.2 结算单价

| 模式 | 公式 |
|---|---|
| `fixed` | 合同/行单价 |
| `floating` | 指数采样窗口均价 + `premium`（升贴水） |
| `pending` | 先按暂定价开票，指数发布后生成价格调整单并补差 |
| `locked` | `PriceLock` 锁定价，不再随指数变动 |

### 5.3 质量调整

```
quality_adjust = Σ (结算数量 × 结算单价 × 指标奖罚率)
```

奖罚率由 `QualityStandard.indicators` 配置，支持区间外扣罚、优于标准加价；`conclusion=reject` 时整批退货或降级为其他 SKU，不进入正常结算。

### 5.4 运费扣减

- `freight_bearer=supplier`：运费计入售价或不单列；
- `freight_bearer=buyer`：运费由客户承担，结算单加收；
- `freight_bearer=platform`：从结算额扣减，进入运费成本；
- 承运商运费单独生成 `FreightSettlement` → 应付，不混入客户结算发票。

### 5.5 结算金额

```
amount = 结算数量 × 结算单价
final_amount = amount + quality_adjust + freight_adjust + other_adjust
```

行级先四舍五入到 2 位，合计再汇总，避免尾差在整单层漂移。

---

## 6. 外部集成

### 6.1 地磅

- 接入方式按设备：串口/RS232、TCP、厂商 SDK、HTTP 中间件；统一适配器接口：

```python
class WeighbridgeAdapter(Protocol):
    def read_ticket(self, device_code: str) -> dict: ...
    def health(self, device_code: str) -> bool: ...
```

- 数据：磅单号、车牌、毛重、皮重、净重、进出场时间、设备号、照片（可选）。
- 防作弊：进出场两次称重、车牌与派车单校验、照片留档、异常人工复核、设备离线补录（`source=manual`）。
- 对接方式：适配器注册表 + 每设备配置；不把厂商协议写进业务模型。

### 6.2 质检

手工录入优先；预留化验室系统/文件导入适配器，指标结构 JSON 存储，奖罚规则由 `QualityStandard` 配置。

### 6.3 价格指数

手工录入优先；预留第三方行情 API 适配器（`PriceIndexProvider.fetch`），按采样窗口计算均价。

### 6.4 发票与电子签

复用 `accounting.Invoice`、现有电子签插件；竞拍成交合同可接电子签。

---

## 7. 本期（M3）预留接口项

> 原则：只留扩展点，不建 trade 业务表、不做 trade 菜单、不引入设备依赖。M3 的通用能力必须对大宗可扩展。

| # | 预留点 | M3 落点 | 说明 |
|---|---|---|---|
| R1 | 计价公式枚举与解析器 | `pricing` app：`PriceList`/`ProductPrice` 带 `pricing_mode`，`pricing.services` 提供 `register_formula_resolver()` 注册表 | M3 只实现 `fixed`；`floating/pending/locked` 预留解析器接口 |
| R2 | 数量精度 | `sales` 订单行、发票行使用 `Decimal(18,4)` 数量与 `Decimal(18,6)` 单价 | 大宗按吨/千克，避免 `PositiveIntegerField` 卡死 |
| R3 | 订单来源扩展 | `SalesOrder.source_type` 含 `manual/quotation/trade_contract`（最后一项本期不下发 UI） | 下一期合同直接生成执行单 |
| R4 | 单据类型注册 | `common_doc` 预留 `trade_contract/trade_delivery/weigh_ticket/trade_settlement` 常量与 `doc_type` 命名空间 | 过账适配器按需注册 |
| R5 | 过磅适配器协议 | 新增 `common_doc/integrations.py`：`WeighbridgeAdapter`、`FreightCalculator`、`QualityPolicy`、`PriceIndexProvider` 协议 + 注册表 + 空实现 | 无设备依赖，下一期接厂商 |
| R6 | 出入库来源 | `warehouse.InOut` 用 `source_doc` 派生来源（下一期写 `trade_delivery:<no>`） | M3 不改表结构 |
| R7 | 菜单与权限段 | 预留 6000 段菜单、`trade:*` 权限命名空间、编号规则 `TC/TD/WT/TS/AU` | M3 不种子，下一期直接使用 |
| R8 | 商品过磅标记 | 下一期在 `Sku` 增加 `is_weighbridge_product`/默认 MOQ；本期仅在 Spec 记录 | 避免本期加无用字段 |

---

## 8. 菜单、权限与编号

- 菜单段：`6000` 大宗交易（合同/提货/过磅/质检/物流/结算/竞拍/指数）。
- 权限键：`trade:contract:*`、`trade:delivery:*`、`trade:weigh:*`、`trade:quality:*`、`trade:logistics:*`、`trade:settlement:*`、`trade:auction:*`、`trade:index:*`。
- 编号规则（`core.NumberRule`）：合同 `TC`、提货单 `TD`、磅单 `WT`、结算单 `TS`、竞拍 `AU`、派车 `TO`。
- API 前缀：`/api/trade/`；设备回调 `/api/trade/weighbridge/callback/`（独立鉴权）。

---

## 9. API 草案

| 模块 | 端点 |
|---|---|
| 合同 | `GET/POST /api/trade/contracts/`、`GET/PUT /contracts/<id>/`、`POST /contracts/<id>/submit|approve|activate|terminate/`、`GET/POST /contracts/<id>/lines/` |
| 价格 | `GET/POST /api/trade/indexes/`、`GET/POST /indexes/<id>/quotes/`、`POST /contracts/<id>/lock-price/` |
| 付款 | `GET/POST /contracts/<id>/payment-nodes/`、`GET/POST /contracts/<id>/deposits/`、`GET/POST /credit-limits/` |
| 提货 | `GET/POST /delivery-plans/`、`GET/POST /delivery-orders/`、`POST /delivery-orders/<id>/dispatch|weigh-in|weigh-out|sign|settle/` |
| 物流 | `GET/POST /transport-orders/`、`GET/POST /vehicles/`、`GET/POST /drivers/`、`GET/POST /freight-settlements/` |
| 过磅 | `GET/POST /weigh-tickets/`、`POST /weigh-tickets/<id>/confirm|void/`、`POST /weighbridge/callback/` |
| 质检 | `GET/POST /quality-standards/`、`GET/POST /quality-inspections/`、`POST /quality-inspections/<id>/confirm/` |
| 结算 | `GET/POST /settlements/`、`POST /settlements/<id>/confirm|invoice|close/` |
| 竞拍 | `GET/POST /auctions/`、`GET/POST /auctions/<id>/lots/`、`POST /lots/<id>/bid/`、`POST /auctions/<id>/close|award/` |
| 报表 | 合同执行进度、库存与在途、过磅差异、质量扣罚、运费与毛利 |

---

## 10. 下一期验收标准

- [ ] 现货：合同 → 定金 → 提货计划 → 派车 → 两次过磅 → 质检 → 结算 → 发票/应收，全链贯通
- [ ] 长协：年度合同 → 月度计划 → 分批提货 → 指数均价结算，价格窗口正确
- [ ] 竞拍：场次/标的 → 保证金校验 → 出价 → 成交转合同，越权/无保证金被拒
- [ ] 溢短装、质量奖罚、运费扣减三类调整金额与手工核算一致（误差 ≤ 0.01）
- [ ] 地磅适配器可切换设备协议，断线可补录，车牌/车次重复被拦截
- [ ] 通用 B2B 与 B2C 不受影响，平台抽佣与销售员佣金互不干扰
- [ ] 权限/多租户/审计/期间过账与现有域一致

---

## 11. 分期计划（T1–T6）

| 阶段 | 内容 | 前置 |
|---|---|---|
| T1 | `trade` app 骨架、合同与行、价格指数/报价/锁价、付款节点/定金/授信 | M3-1 价格主数据 |
| T2 | 提货计划/提货单、派车、车辆/司机、过磅适配器与磅单 | T1、M2 出入库 |
| T3 | 质检模板/化验、结算单、质量奖罚、运费结算、开票与应收 | T2、M3-3 匹配、M1 会计 |
| T4 | 竞拍场次/标的/保证金/出价/成交转合同 | T1 |
| T5 | 长协执行、指数采样窗口、暂定价补差、报表 | T1–T3 |
| T6 | 设备联调、E2E、迁移、权限菜单、验收与文档 | T1–T5 |

---

## 12. 未决项（下一期开工前确认）

1. 竞拍规则细则：英式/密封、延时出价、保留价、违约保证金扣罚比例。
2. 指数来源与采样窗口：人工录入还是第三方 API；均价按自然日、工作日还是提货日。
3. 质量指标模板：煤炭（热值/灰分/硫分/水分）、农产品（水分/杂质/容重）具体阈值与奖罚率。
4. 运费税务与结算对象：承运商是否单独开票，运费是否含税。
5. 地磅厂商与协议：设备型号、串口/TCP/SDK、是否需要车牌识别与摄像头。
6. 长协价格调整频率：月度/季度/提货日，补差单的开票与红冲规则。
