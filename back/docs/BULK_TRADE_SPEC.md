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
- API 前缀：`/api/trade/`；设备回调 `/api/trade/weighbridge/callback/`，鉴权为环境变量 `TRADE_WEIGH_CALLBACK_TOKEN` 对应的 `X-Weigh-Token` 请求头（`hmac.compare_digest` 比较），或已登录且具备 `trade:weigh:manage` 的账号；回调路径已加入全局 API 中间件公开白名单。

---

## 9. API 草案

| 模块 | 端点 |
|---|---|
| 合同 | `GET/POST /api/trade/contracts/`、`GET/PUT /contracts/<id>/`、`POST /contracts/<id>/submit|approve|activate|terminate/`、`GET/POST /contracts/<id>/lines/` |
| 价格 | `GET/POST /api/trade/indexes/`、`GET/POST /indexes/<id>/quotes/`、`POST /contracts/<id>/lock-price/` |
| 付款 | `GET/POST /contracts/<id>/payment-nodes/`、`GET/POST /contracts/<id>/deposits/`、`GET/POST /credit-limits/` |
| 提货 | `GET/POST /delivery-plans/`、`GET/PATCH/DELETE /delivery-plans/<id>/`、`POST /delivery-plans/<id>/confirm\|cancel/`、`GET/POST /delivery-orders/`、`GET/PATCH/DELETE /delivery-orders/<id>/`、`POST /delivery-orders/<id>/dispatch\|load\|sign\|close\|cancel/`、`POST /delivery-orders/<id>/weigh-in\|weigh-out/` |
| 物流 | `GET/POST /transport-orders/`、`GET /transport-orders/<id>/`、`POST /transport-orders/<id>/load\|depart\|deliver\|settle\|cancel/`、`GET/POST /vehicles/`、`GET/PATCH/DELETE /vehicles/<id>/`、`GET/POST /drivers/`、`GET/PATCH/DELETE /drivers/<id>/`、`GET/POST /freight-settlements/`（T3） |
| 过磅 | `GET/POST /weigh-tickets/`、`POST /weigh-tickets/<id>/confirm\|void/`、`GET/POST /weigh-devices/`、`GET/PATCH/DELETE /weigh-devices/<id>/`、`POST /weighbridge/callback/`（令牌/权限）、`POST /weighbridge/poll/`（适配器轮询） |
| 质检 | `GET/POST /quality-standards/`、`GET/POST /quality-inspections/`、`POST /quality-inspections/<id>/confirm/` |
| 结算 | `GET/POST /settlements/`、`POST /settlements/<id>/confirm|invoice|close/` |
| 竞拍 | `GET/POST /auctions/`、`GET/POST /auctions/<id>/lots/`、`POST /lots/<id>/bid/`、`POST /auctions/<id>/close|award/` |
| 报表 | 合同执行进度、库存与在途、过磅差异、质量扣罚、运费与毛利 |

---

## 10. 下一期验收标准

- [x] 现货：合同 → 定金 → 提货计划 → 派车 → 两次过磅 → 质检 → 结算 → 发票/应收，全链贯通
- [x] 长协：年度合同 → 月度计划 → 分批提货 → 指数均价结算，价格窗口正确
- [x] 竞拍：场次/标的 → 保证金校验 → 出价 → 成交转合同，越权/无保证金被拒
- [x] 溢短装、质量奖罚、运费扣减三类调整金额与手工核算一致（误差 ≤ 0.01）
- [x] 地磅适配器可切换设备协议，断线可补录，车牌/车次重复被拦截
- [x] 通用 B2B 与 B2C 不受影响，平台抽佣与销售员佣金互不干扰
- [x] 权限/多租户/审计/期间过账与现有域一致

**M6 验收结论（2026-11-22）**：以上七项由 `trade` **150 项单测**（`tests.py` / `tests_t2..t6.py`）与 `m6_trade_e2e.sh` **83 项验收**覆盖：现货/长协/竞拍全链、三类调整金额、设备协议切换（`adapter_code` 注册表）与断线人工补录、车辆车牌唯一与磅单号归属校验、普通用户 403、四租户菜单与编号种子；通用 B2B/B2C 与两类佣金由既有域回归验证不受影响，期间过账沿用 M1 结账/过账门禁。真实厂商协议按 §12-5 接入。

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

### T1 交付状态（2026-11-22，已完成）

- **范围**：`trade` app 骨架（租户平面注册、`/api/trade/` 挂载）、合同与合同行、价格指数/行情/锁价、客户协议价、付款节点/定金/授信；T2 提货与过磅未开工。
- **合同**：`TradeContract`（TC 取号，现货/长协/竞拍三型，draft→审批中→active/executing→completed/closed/terminated），`DocumentModel` + 统一引擎钩子驱动完成/关闭/作废；提交走 `workflow.request_approval('trade_contract')`，策略命中转审批中、免审直通生效，驳回回草稿；`before_complete` 限已生效/执行中，完成/关闭回写时间戳与业务状态。`TradeContractLine` 行级定价与质量条款，可覆盖合同溢短装/最小提货量/提货倍数。
- **定价**：`PriceIndex`/`PriceQuote`（指数×报价日唯一，draft/confirmed/voided）+ 采样窗口均价；固定/浮动（指数均价+升贴水）/暂定/锁价四种模式，行级优先于合同级；锁价 `PriceLock` 逐日留痕，锁价后不再随指数变动；一客一价 `CustomerPriceAgreement` 按客户×SKU×币种×生效日唯一，取价优先级为锁价 > 协议价 > 指数/固定价。
- **付款与授信**：`TradePaymentNode` 多节点（签约/发货前/到货/验收/月度/开票后，比例或金额 + 账期天数 + 到期日，比例合计 ≤100%）；`Deposit` 定金收取/抵扣/退还状态机；`CreditLimit` 客户×币种授信，可用额 = 额度 − 已用，下单/生效前校验，生效与完成回写占用、终止释放。
- **API/权限/菜单**：`/api/trade/` 下合同 CRUD 与 submit/activate/execute/complete/close/terminate、行、价格试算/锁价、付款节点、定金、指数/行情/采样、协议价、授信、`meta/` 共用下拉；权限键 `trade:contract|payment|index|agreement|credit:*`；`roles.0051` 种 7000 段四菜单（合同台账/价格指数/客户协议价/授信额度）与按钮授权；`core.0029` 种 `trade_contract` 编号规则（TC + 日期 + 4 位流水）。
- **前端**：admin 新增合同台账（列表/筛选/建单编辑含行编辑器/详情抽屉含明细·付款节点·定金·锁价·价格试算页签与状态动作）、价格指数（含行情抽屉与采样均价）、客户协议价、授信额度四页，路由 `/trade/*` 与菜单一致。
- **验证**：`trade/tests.py` 31 项全绿（定价四种模式/协议价回退/采样与锁价/行覆盖、生命周期提交审批与拒绝、信用校验与占用回写、付款节点与定金状态机、API 401/403/全链/`meta` 权限）；`check` 0 issues、`makemigrations --check` 干净；四租户 `migrate_all_tenants` 已应用 `trade.0001`；admin `npm run build`（tsc + vite）通过。

### T2 交付状态（2026-11-22，已完成）

- **范围**：提货计划、提货单、车辆/司机档案、派车单、地磅设备与磅单；提货签收驱动 M2 销售出库；运费结算（`FreightSettlement`）、质检与结算单仍留 T3。
- **提货计划**：`DeliveryPlan` 按合同×计划期唯一，计划量累计受合同总量 ×(1+溢短装) 约束，仅 `active/executing` 合同可建；状态 `planned → confirmed → executing → completed`，可 `cancelled`；确认/取消/改删均由服务层校验，已有提货单的计划不可取消，已确认或已有提货单的计划不可删除。提货单派车后自动把计划推进到执行中，签收累计实提量达到计划量时自动完成。
- **提货单**：`DeliveryOrder`（TD 取号）继承 `DocumentModel`，业务状态 `planned → dispatched → weighing_in → loading → weighing_out → signed → settled → closed`、异常 `cancelled`，并映射 `doc_status`。建单校验 SKU 在合同行内、累计提货量不超合同允许范围、最小提货量/提货倍数；UOM 可覆盖并按商品换算为整数基本数量。公路/铁路/水运派车前必须存在有效派车单，客户自提可直接派车；签收要求已完成出场过磅，`after_complete` 钩子调用 `warehouse.services_docs.create_inout` 生成并完成 `SALES_ISSUE`，`source_doc=trade_delivery:<单号>`；仅 `planned` 可编辑/删除。
- **物流**：`Vehicle`（车牌唯一）、`Driver`（证件号脱敏）挂在供应商/Both 类型承运商下；`TransportOrder`（TO 取号）校验车辆/司机归属同一承运商且启用，运费金额 = 计划提货量 × 运费单价（4 位小数），运费承担默认继承合同；状态 `dispatched → loaded → in_transit → delivered → settled`，可 `cancelled`（已送达/已结算不可取消），动作 `load/depart/deliver/settle/cancel`。
- **过磅**：`WeighbridgeDevice` 注册编码/协议（serial/tcp/http/sdk）/接入地址/适配器/仓库/启停；`WeighTicket`（WT 取号）净重 = 毛重 − 皮重，统一入口 `ingest_weigh_ticket` 同时服务人工补录、设备回调与适配器轮询。只给毛重 → `weighed_in` 并推进提货单；再给皮重 → `weighed_out` 并回写实提量与基本数量；`confirm` 仅限已出场磅单；`void` 在提货单已签收后拒绝，作废最后一张磅单时回退实提量与提货单状态。设备回调按车牌匹配有效派车单或显式提货单，适配器未注册时轮询明确报“未接入地磅系统”。
- **API/权限/菜单**：`/api/trade/` 下提货计划与提货单 CRUD、`dispatch/load/sign/close/cancel`、`weigh-in/weigh-out`；车辆/司机 CRUD、派车单创建与 `load/depart/deliver/settle/cancel`；磅单录入与 `confirm/void`、地磅设备 CRUD、`weighbridge/callback/`、`weighbridge/poll/`。权限键 `trade:delivery:view|create|update|delete|status|plan|weigh`、`trade:logistics:view|manage|dispatch`、`trade:weigh:view|manage|device`；`roles.0052` 种 7050 提货管理、7060 物流管理、7070 过磅管理及按钮授权；`core.0030` 种 `trade_transport`（TO）与 `weigh_ticket`（WT）编号规则；`meta/` 增补承运商、仓库、车辆、司机、地磅设备与四组状态/来源字典。
- **前端**：admin 新增提货管理（提货单/提货计划双页签；提货单详情抽屉含派车、装货、进出场过磅、签收、关闭、取消动作及派车单/磅单子表）、物流管理（派车单/车辆/司机）、过磅管理（磅单/地磅设备）三页，路由 `/trade/deliveries`、`/trade/logistics`、`/trade/weigh` 与菜单一致；侧边栏补 `ContainerOutlined`、`SafetyCertificateOutlined` 图标映射。
- **验证**：`trade/tests_t2.py` 31 项全绿，`trade` 累计 **71 项 OK**（T1 40 + T2 31）；`check` 0 issues、`makemigrations --check` 无漂移；admin `npm run build`（tsc + vite）通过；全量标签回归 **1279 项 OK**（退出码 0，含 `trade` 71 项）。

### T3 交付状态（2026-11-22，已完成）

- **范围**：质检标准与质检单、质量奖罚计算、大宗结算单（数量/单价/质量调整/运费调整/其他调整/溢短装判定）、结算开票驱动应收、承运商运费结算驱动应付；竞拍（T4）、长协执行与报表（T5）未开工。
- **质检**：`QualityStandard`（名称×版本唯一，SKU/分类/通用三级适用范围）以 JSON 保存指标 `{code,name,unit,min,max,target,direction(higher/lower),penalty_rate,bonus_rate}`，服务层校验编码唯一、方向合法、数值可解析、上下限有序、奖罚率 0–100；已被质检单引用的标准只能停用不能删除。`QualityInspection`（QC 取号）挂在提货单下，结论 `pass/downgrade/reject`、状态 `pending → sampled → testing → confirmed/rejected`，仅完成出场过磅的提货单可质检；自动选标准顺序为 SKU → 商品分类 → 通用模板。质量调整额 = Σ 结算数量 × 单价 × 指标奖罚率/100：低于下限或高于上限按 `penalty_rate` 扣罚，达标且优于目标值按 `bonus_rate` 加价，总扣罚率下限 −100%；拒收单调整额为 0 并阻断该提货单进入正常结算，已确认/已拒收的质检单不可再改。
- **结算**：`Settlement`（TS 取号）继承 `DocumentModel`，按“合同 × 结算期”唯一（作废不占用），状态 `draft → confirmed → invoiced → received → closed`、异常 `voided`，映射 `doc_status` DR/IP/CO/CO/CL/VO。建单校验合同为已生效/执行中/已完成、提货单同合同且已签收/已结算/已完成、未在其它结算单中、无拒收质检、实提量 > 0 且物料在合同行内；数量按提货单 UOM 折算合同 UOM，单价走 `resolve_line_price`，质量调整取已确认质检单，运费调整按派车单承担方带符号（买方 +、平台 −、供方 0），最终金额 = 货款 + 质量调整 + 运费调整 + 其他调整，均价 = 货款/数量，并按合同总量 ×(1±溢短装) 标记 `over_tolerance`。草稿可改期/日期/其他调整/备注，确认、开票、收款、关闭、作废逐级守卫。
- **开票与应收**：`invoice_settlement` 生成方向为销售的 `accounting.Invoice`，账期继承合同，把整单运费/其他调整按金额比例摊入各明细单价、行内质量调整并入该行，保证发票合计 = 结算最终金额；统一引擎完成发票后由 `finance` 钩子生成等额应收，提货单由 `signed` 推进到 `settled`，结算单转 `invoiced`。`mark_received` 登记收款时间并转 `received`，已开票/已收款可关闭，已开票及之后不可作废。
- **运费结算**：`FreightSettlement`（FS 取号）按“承运商 × 结算期”唯一（作废不占），状态 `draft → confirmed → paid`、异常 `voided`；建单选已送达/已结算的派车单，同一派车单不可重复计费，金额 = 派车单运费合计。确认后生成 `finance.Payable`（到期日 = 结算日 + 承运商账期，默认 30 天）并把派车单置 `settled`；支付记录支付时间；作废释放应付与派车单。
- **API/权限/菜单**：`/api/trade/` 新增质检标准与质检单 CRUD、质检单 `confirm`；结算单 CRUD 与 `confirm/invoice/receive/close/void`；运费结算 CRUD 与 `confirm/pay/void`；`meta/` 增补质检标准、结论与三组状态字典。权限键 `trade:quality:view|manage|inspect|confirm`、`trade:settlement:view|create|confirm|invoice|close|void`、`trade:freight:manage`；`roles.0053` 种 7080 质量管理、7090 结算管理及按钮授权；`core.0031` 种 `trade_quality`（QC）、`trade_settlement`（TS）、`trade_freight`（FS）编号规则。
- **前端**：admin 新增质量管理（质检单/质检标准双页签；质检单建单编辑含指标结果编辑器、确认弹窗可覆盖结算数量与单价、详情抽屉；标准含指标模板编辑器与启停）、结算管理（结算单/运费结算双页签；结算建单选合同后列出可结算提货单，详情抽屉展示明细与确认/开票/收款/关闭/作废动作；运费建单选承运商后列出可结算派车单，详情抽屉展示应付与确认/支付/作废动作），路由 `/trade/quality`、`/trade/settlements` 与菜单一致。
- **验证**：`trade/tests_t3.py` 23 项全绿，`trade` 累计 **94 项 OK**（T1 40 + T2 31 + T3 23）；`check` 0 issues、`makemigrations --check` 无漂移；`migrate_all_tenants` 四租户（local/demo/acme/globex）应用 `trade.0003`/`roles.0053`/`core.0031`；admin `npm run build`（tsc + vite）通过；全量标签回归 **1378 项 OK**（退出码 0，skipped 44，含 `trade` 94 项）。

### T4 交付状态（2026-11-22，已完成）

- **范围**：竞拍场次、标的、保证金、出价、截标与成交转合同。英式增价与密封一次性报价两种模式共用同一套模型与服务；长协执行与报表（T5）、设备联调与验收（T6）未开工。
- **规则定稿**：竞价方式**两种都支持**（场次 `mode` 为 `english` / `sealed`）；保证金**按标的估值比例并可覆盖**（场次默认 10%，标的可覆盖金额；缴纳/冻结 → 未中标退还 → 中标转定金 → 违约没收）；成交后**自动生成现货合同草稿**（`contract_type=auction`，固定价，成交量与成交价直接落合同行）。
- **场次与标的**：`Auction`（AU 取号）状态 `draft → published → bidding → closed → awarded`、异常 `cancelled`，`is_editable` 仅草稿、`is_biddable` 覆盖已发布/竞价中；`AuctionLot` 按“场次 × 行号”唯一，记录数量/UOM/基本数量、起拍价、最小加价、一口价、保留价、保证金覆盖与状态 `draft/active/sold/unsold/cancelled`，校验数量 > 0、价格非负、一口价/保留价不低于起拍价。草稿期可增删改标的，发布要求至少一个标的；`start` 要求到达开始时间并把标的置 `active`。
- **保证金**：`AuctionDeposit` 按“标的 × 客户”唯一，默认金额 = 数量 × 起拍价 × 场次保证金比例 / 100，标的可覆盖；状态 `pending → paid → refunded/forfeited/converted`。缴纳要求场次可竞价、客户有效、标的状态为草稿/竞价中且无重复；出价前校验该标的应付保证金已缴纳（比例为 0 时免缴）；未中标可退还、违约可没收、成交转定金。
- **出价与截标**：`AuctionBid` 记录价格/数量/保证金/状态 `valid/outbid/won/lost/withdrawn`。英式：首价不低于起拍价，后续不低于当前最高价 + 最小加价，新价把原有效报价置 `outbid`，一口价达成立即按一口价截标；密封：每客户每标的仅一次报价，截标时最高价中标（同价取最早），低于保留价则流拍。英式在 `end_at` 前 `extension_window_minutes` 分钟内有出价则按 `extension_minutes` 顺延。出价按整标数量，报价须在开始与截止之间、标的状态为 `active`、客户类型有效。
- **截标与成交**：`close` 在已发布/竞价中执行，逐标的取最高有效报价，对比保留价决定 `sold`（生成 `AuctionResult` `pending`）或 `unsold`（其余报价置 `lost`），场次转 `closed`。`award` 要求场次已截标，对每条 `pending` 结果调用 `services.create_contract` 生成 DRAFT 竞拍合同（标的量、成交价、固定价，定金按成交保证金生成）并写入合同行，同时建 `Deposit` 状态 `RECEIVED`、保证金 `AuctionDeposit` 置 `converted`、结果置 `awarded`，全部完成后场次转 `awarded`。`cancel` 支持草稿/已发布/竞价中，取消标的、作废报价、已缴保证金退还。
- **API/权限/菜单**：`/api/trade/` 新增场次 CRUD 与 `publish/start/close/award/cancel`、标的 CRUD、标的出价列表与 `bid`、场次保证金登记与 `pay/refund/forfeit`、成交结果列表；`meta/` 增补竞拍方式与场次/标的/出价/保证金/结果五组状态字典。权限键 `trade:auction:view|manage|bid|award|deposit`；`roles.0054` 种 7100 竞拍管理及 7101–7104 按钮授权；`core.0032` 种 `trade_auction`（AU）编号规则。
- **前端**：admin 新增竞拍管理页（场次列表与筛选、建单含 Form.List 标的多行、详情抽屉含场次信息与发布/开始/截标/成交/取消动作、标的表含出价与保证金入口、保证金表含支付/退还/没收、成交结果表），路由 `/trade/auctions` 与菜单一致；侧边栏补 `TrophyOutlined`。
- **验证**：`trade/tests_t4.py` 24 项全绿（场次与标的约束、保证金默认额/覆盖/重复/免缴、英式加价/一口价/顺延/越界、密封单次报价与最高价成交、保留价流拍、成交转合同与定金转存、取消退款、API 401/403/全链/`meta`），`trade` 累计 **118 项 OK**（T1 40 + T2 31 + T3 23 + T4 24）；`check` 0 issues、`makemigrations --check` 无漂移；`migrate_all_tenants` 四租户（local/demo/acme/globex）应用 `trade.0004`/`roles.0054`/`core.0032`；admin `npm run build`（tsc + vite）通过；全量标签回归 **1402 项 OK**（退出码 0，skipped 44，含 `trade` 118 项）。

### T5 交付状态（2026-11-22，已完成）

- **范围**：长协执行与月度计划、指数采样窗口口径、暂定价补差（独立补差单 + 差额发票）、大宗经营报表；设备模拟联调与 M6 验收（T6）未开工。
- **规则定稿**：指数采样**按自然日**取窗口内已确认行情均价（缺报价日跳过，零样本报错，不做工作日/提货日口径）；长协月度计划**自动均摊 + 可手工调整**（剩余合同量在有交付月份内平均分摊，最后月吸收余数，已存在计划期跳过）；暂定价补差**独立补差单 + 差额发票**（正差补开销售发票形成新应收，负差开红字发票冲减原结算应收，原发票不作废）；经营报表提供执行进度、过磅差异、质量扣罚、运费与毛利、库存与在途五类。
- **采样窗口**：`TradeContract.sampling_basis`（`natural` 自然日 / `workday` 工作日 / `delivery` 提货日）随合同维护；`services.sampling_window(contract, period|start/end|basis)` 计算窗口，自然日按自然月首末日、工作日过滤周末与节假日表、提货日取窗口内已签收提货单日期（可显式传 `delivery_dates`）；`sampling_average` 只统计已确认行情，自然日/工作日无报价分别报“无已确认行情/无工作日行情”，提货日无提货记录报“没有提货记录”；`sampling_preview` 返回窗口起止、适用行（自定价行 `applicable=False`）、暂定价行的窗口均价、样本数与按均价试算的单价。
- **长协月度计划**：`services.generate_long_term_plans(contract, ..., monthly_qty=None)` 要求 `contract_type=long_term` 且合同有有效起止日期；剩余量 = 合同总量 − 已提交计划量，按有效月份（合同起止覆盖的 YYYY-MM）均摊，最后一个月吸收整除余数，已存在未取消计划的月份跳过；`planned_date` 取当月末日；显式 `monthly_qty` 时按固定月量生成多月；非长协、无有效日期、月份格式非法、全部月份已有计划均明确报错。`contract_execution` 汇总实提量（提货单实提按合同 UOM 折算）、计划量（未取消计划合计）、已结算金额、长协月份总数/已过月数、应有进度量与缺口，合同生效/执行中且缺口为负时给出滞后预警。
- **价格补差**：新增 `PriceAdjustment`（`doc_type=trade_adjustment`，PA 取号）与 `PriceAdjustmentLine`，按“结算单 × 行”唯一，状态 `draft → confirmed → invoiced → closed`、异常 `voided`，映射 `doc_status` DR/IP/CO/CL/VO；仅已开票/已收款/已关闭且含暂定价明细的结算单可生成，同一结算单不可重复生成。逐行 `delta = 最终指数均价 − 暂定单价`、`price_amount = 数量 × delta`，质量差额按 `quality_adjust × delta / 暂定单价` 等比调整，行金额 = 两者之和；表头按数量加权汇总暂定价/最终价与总差额。确认 / 开票 / 关闭 / 作废逐级守卫，作废后可重新生成；开票时正差生成普通销售发票形成新应收，负差生成 `is_return=True` 红字发票并 `return_of` 原结算发票（数量取正、单价取绝对值），由 `finance.apply_sales_return` 冲减原应收（`return_ar_adjusted`），无可冲余额时生成退款应付，原结算发票与应收不被作废篡改。
- **经营报表**：`reports/execution/` 合同执行（长协/现货过滤、进度与滞后）、`reports/weigh/` 过磅差异（计划量/实提量/差异）、`reports/quality/` 质量扣罚（质检单与调整额、扣罚张数）、`reports/freight/` 运费与毛利（货款/质量调整/运费/净额与运费成本）、`reports/inventory/` 库存与在途（当前库存余额 + 未签收提货单在途量）；统一支持 `contract_id`/`date_from`/`date_to`/`limit`，未知类型 404。
- **API/权限/菜单/编号**：`/api/trade/` 新增合同 `sampling-window/`、`execution/`、`generate-plans/`，补差单列表/详情/创建/修改与 `confirm/invoice/close/void`，报表 `reports/<kind>/`；`meta/` 增补 `sampling_bases` 与 `adjustment_statuses`；权限键 `trade:report:view`、`trade:adjustment:view|manage`；`roles.0055` 种 7110 经营报表（`/trade/reports`）、7120 价格补差（`/trade/adjustments`）及 7121 维护与开票按钮授权；`core.0033` 种 `trade_adjustment`（PA）编号规则。采样/执行/计划接口对 `trade:contract:view|update` 任一放行，报表与补差按上述键校验。
- **前端**：admin 结算管理页新增“价格补差”页签（可结算单选已开票及之后状态、补差列表/详情抽屉含行明细与确认/开票/关闭/作废、生成弹窗），路由 `/trade/adjustments` 以默认页签复用同一页面；新增经营报表中心（执行进度/过磅差异/质量扣罚/运费与毛利/库存与在途五页签，合同与日期筛选、汇总行与库存/在途双表），路由 `/trade/reports`；侧边栏既有 `LineChartOutlined`/`MoneyCollectOutlined` 图标映射直接生效。
- **验证**：`trade/tests_t5.py` **19 项全绿**（采样三种口径与零样本报错、预览适用行、长协均摊/跳过/显式月量/守卫/执行滞后、补差正负差计算与红字冲应收、生命周期与重复/范围守卫、API 401/403/全链/`meta`/报表 `Decimal` 断言），`trade` 累计 **137 项 OK**（T1 40 + T2 31 + T3 23 + T4 24 + T5 19）；`check` 0 issues、`makemigrations --check` 无漂移；`migrate_all_tenants` 四租户（local/demo/acme/globex）应用 `trade.0005`/`roles.0055`/`core.0033`；admin `npm run build`（tsc + vite）通过；全量标签回归 **1421 项 OK**（退出码 0，skipped 44，含 `trade` 137 项）。

### T6 交付状态（2026-11-22，已完成）

- **范围**：地磅设备模拟联调与健康检查、M6 验收 E2E 脚本、四租户迁移复核与文档收口；M6（T1–T6）收官。真实地磅厂商对接留待商务确认后按适配器扩展。
- **模拟适配器**：新增 `trade/simulators.py` 的 `SimulatedWeighbridgeAdapter`，`trade.apps.ready()` 自动以 `adapter_code='simulator'` 注册到 `common_doc.integrations.WEIGHBRIDGE_ADAPTERS`。适配器为进程内实现（线程锁保护），按设备维护待读队列、推送/读取计数与最近 50 条历史；`push` 校验至少一个重量、毛重 > 0、皮重 ≥ 0、皮重 < 毛重，支持毛重进场、皮重出场**两段推送**并自动生成 `SIM-<设备码>-0001` 票号；`read_ticket` 按票号或队首取单，空队列报“模拟地磅 … 队列为空，请先推送磅单（simulate）”；`queued_for`/`health`/`clear` 供健康检查与验收使用。真实设备只需按 `adapter_code` 注册实现 `WeighbridgeAdapter.read_ticket` 的适配器，轮询/回调/补录、磅单、实提量与出入库链路不变。
- **健康检查**：`GET /api/trade/weighbridge/health/`（`trade:weigh:view`）返回 `status/adapters/simulator_enabled/callback_token_configured`、模拟器统计（`queued/pushed/read/last_error/devices/recent`）与逐设备行（`code/name/protocol/adapter_code/is_active/adapter_available/queued`），上线前可直接确认适配器注册与回调令牌配置。
- **模拟联调入口**：`POST /api/trade/weighbridge/simulate/`（`trade:weigh:manage`）由 `TRADE_WEIGH_SIMULATOR_ENABLED` 控制（环境变量未设置时跟随 `DEBUG`，关闭返回 403）；`mode=poll` 先推送磅单再走 `services.poll_weighbridge`（两段过磅，出场回写实提量），`mode=callback` 走 `services.ingest_weighbridge_callback`（按在途派车单车牌匹配），`mode=manual` 走 `services.ingest_weigh_ticket(source=manual)` 断线补录；响应 `{mode, ticket, health}`，复用既有净重计算、提货单状态机与 `InOut(SALES_ISSUE)` 出库。
- **验收脚本**：新增 `back/docs/test/m6_trade_e2e.sh` + `m6_trade_e2e.py`，在源库副本（`/tmp`）上依次执行 `migrate`、`manage.py test trade` 与 **83 项断言**验收：菜单 7000 段（含 7110 经营报表 / 7120 价格补差 / 7121 按钮）及 `/api/roles/menus/mine/` 路由、TC/TD/TO/WT/QC/TS/FS/AU/PA 九条编号规则、T6 健康检查与设备接入、poll/callback/manual 三入口、T5 采样窗口/6 个月自动计划/执行摘要/五类报表/补差列表、普通用户 403、`M6ACC-` 前缀终清理与取号还原；退出码即验收结论，不触碰开发库。
- **验证**：`trade/tests_t6.py` **13 项全绿**（适配器注册与协议、两段推送净重、参数校验、按票号读取与计数清理、健康检查 401/403 与设备行、模拟入口开关/权限/校验/三模式链路），`trade` 累计 **150 项 OK**（T1 40 + T2 31 + T3 23 + T4 24 + T5 19 + T6 13）；`m6_trade_e2e.sh` 全绿（migrate / trade tests / 验收 **83/83**）；`check` 0 issues、`makemigrations --check` 无漂移（T6 无新模型/迁移）；`migrate_all_tenants` 四租户（local/demo/acme/globex）无待应用迁移；全量标签回归 **1434 项 OK**（退出码 0，skipped 44，含 `trade` 150 项）。

---

## 12. 未决项（下一期开工前确认）

1. ~~竞拍规则细则：英式/密封、延时出价、保留价、违约保证金扣罚比例。~~ **T4 已定稿**：英式与密封双模式、临期顺延、保留价流拍、保证金按比例并可覆盖、违约没收、成交自动转合同草稿。
2. ~~指数来源与采样窗口：人工录入还是第三方 API；均价按自然日、工作日还是提货日。~~ **T5 已定稿**：行情保持人工录入（预留指数适配器扩展），采样默认**自然日**并支持工作日/提货日口径，缺报价日跳过、零样本报错。
3. ~~质量指标模板：煤炭（热值/灰分/硫分/水分）、农产品（水分/杂质/容重）具体阈值与奖罚率。~~ **M6-7 已定稿**：内置 `coal_power`（收到基低位发热量 5000–5500 kcal/kg 奖励 2%/扣罚 5%、灰分 ≤15% 目标 10% 扣 3%/奖 1%、全硫 ≤1% 目标 0.6% 扣 5%/奖 1%、全水分 ≤12% 目标 8% 扣 2%）与 `agri_grain`（水分 ≤14% 目标 13% 扣 2%/奖 0.5%、杂质 ≤1% 目标 0.5% 扣 1.5%/奖 0.5%、容重 ≥680 g/L 目标 720 扣 2%/奖 1%）两套行业模板；模板仅作预填，租户可在质检标准页面逐项调整阈值/奖罚率后保存，API `GET quality-standards/presets/`、`POST quality-standards/from-preset/`。
4. ~~运费税务与结算对象：承运商是否单独开票，运费是否含税。~~ **M6-7 已定稿**：承运商单独开具运输服务发票，默认税率 **9%**、派车单运费视为**含税价**；确认运费结算时拆分不含税运费与进项税额（也支持不含税价另加税与 0 税率），生成应付按价税合计，过账 `借 销售费用—运输费(6403) + 借 应交税费—进项税额 / 贷 应付账款`，作废时通过单据引擎冲销凭证并删除未付款应付；承运商发票号/收票时间单独登记留痕，不重复过账。历史数据迁移按 9% 含税口径回填拆分。
5. ~~地磅厂商与协议：设备型号、串口/TCP/SDK、是否需要车牌识别与摄像头。~~ **T6 已定稿**：本期以内置模拟适配器（`adapter_code='simulator'`）联调三入口与两段过磅，设备协议字段保留 serial/tcp/http/sdk；真实厂商确认后按 `adapter_code` 注册 `WeighbridgeAdapter`（实现 `read_ticket`）即可切换，车牌识别/摄像头不在本期范围。
6. ~~长协价格调整频率：月度/季度/提货日，补差单的开票与红冲规则。~~ **T5 已定稿**：补差按指数采样窗口生成独立补差单，正差补开销售发票形成新应收，负差开红字发票冲减原结算应收（原发票保留），补差单走确认→开票→关闭/作废。
