# Compiere 功能全量复刻 Spec

> 路线 A：以 erp-mall 为主体，Compiere 3.02 作为功能基准与设计参考（非代码基础）
>
> 版本 v1.0 ｜ 2026-11-15 ｜ 状态：待评审
> 决策依据：2026-11-15 拍板 —— ①路线 A ②全量复刻 ③uniapp 商城+移动 ERP ④PostgreSQL+Celery
> 兼容基线：`SAAS_ARCHITECTURE_BASELINE.md` v10（D1–D25），本 spec 新增决策 D26–D31（见 §0.2）

---

## 0. 决策记录与范围

### 0.1 已拍板决策

| # | 决策 | 选择 |
|---|---|---|
| 1 | 主体路线 | **A：以 erp-mall 为主体补齐**。Django 后端继续演进，Compiere 源码仅作功能基准与会计/库存引擎设计参考，不做 Java 重写 |
| 2 | 复刻范围 | **全量复刻** Compiere 3.02 全部业务域，含项目/工时、资产、知识库、绩效、POS、竞价、催收等 |
| 3 | uniapp 定位 | **商城 + 移动 ERP**：补齐商城缺口（券/售后/评价），新增移动审批/库存查询/报表/工单 |
| 4 | 基础设施 | **PostgreSQL + Celery/Redis** 一并落地（兑现基线 D21），SQLite 退役 |

### 0.2 新增架构决策（追加到基线台账）

- **D26 统一单据框架**：所有业务单据收敛到统一状态机 `DocStatus` + 动作 `DocAction` + 过账钩子（§3），借鉴 Compiere `DocAction/DocStatus`，兼容现有各 app 状态机。
- **D27 自动过账引擎**：新增 `accounting` app，单据 `complete` 触发分录生成（§5.4），借鉴 Compiere `serverRoot/.../acct/Doc_*` + `Fact_Acct`。
- **D28 库存单据化**：现有 `StockMovement` 唯一写入口保留为内核，其上补库位/收发货/盘点/调拨/批次/成本引擎（§6）。
- **D29 生产数据库 PostgreSQL**：控制平面与租户平面统一 PG，dev 用 docker-compose，SQLite 仅保留单测临时库。
- **D30 异步调度 Celery**：过账/审批超时/补货/告警/催收/订阅到期/SLA 全部走 Celery beat，任务内 `activate_tenant` 切租户库。
- **D31 轻量元数据**：借鉴 AD 字典思想做"单据类型/打印格式/权限键"配置化，**不**复刻完整 AD_Table/AD_Column 运行时字典（避免过度工程）。

### 0.3 范围边界

- **In scope**：Compiere 3.02 全部业务域（附录 A 全量映射表）+ 必要基础设施 + admin/uniapp 前端。
- **Out of scope（本期不做）**：Compiere 的 Swing 客户端、EJB/JBoss、SQLJ 存储过程、webCM 的 XML/XSLT 老 CMS（erp-mall 已有更现代 CMS）、数据复制 Replication（运维级，列附录 B 待定）。
- **超出 3.02 的增强项**：统一标注 `[增强]`（如完整 MRP 净需求、工作中心/工艺路线、资产完整折旧引擎、POS 完整收银）。Compiere 3.02 的 POS 结账与资产折旧本身是半成品，复刻时需自研完整逻辑，不能照搬。

### 0.4 不可丢弃的 erp-mall 独有增量

SaaS 控制平面（租户开通/域名/订阅计费/模块开关）、商户入驻+类目抽佣结算（`settlement`）、渠道 listing（抖音）、微信生态登录支付、电子签插件体系、DIY 装修、优惠券营销。**复刻过程中这些域只增不改其既有语义**；新增的销售员佣金（`Commission`）与平台抽佣（`settlement`）是两套独立机制，不得合并。

---

## 1. 现状基线与差距摘要

### 1.1 已有高质量资产（复用，不重写）

| 资产 | 位置 | 复用方式 |
|---|---|---|
| 库存唯一写入口（行锁+锁定量+三重校验） | `back/warehouse/services.py:28 record_movement` | 作为库存内核，所有新库存单据 complete 时调用 |
| 多层 BOM 防环+版本+成本卷积 | `back/production/services.py`、`costing.py` | 保留，成本引擎接入会计过账 |
| 订单拆单+幂等落账 | `back/orders/services.py` | 保留，销售发票/应收在其上叠加 |
| 平台抽佣结算台账 | `back/settlement/services.py` | 保留，独立于销售员佣金 |
| 配置驱动审批引擎 | `back/workflow/services.py` | 保留，新单据 doc_type 注册接入 |
| 每租户独立库+域名路由 | `back/tenants/services.py`、`db_routers.py` | 保留，PG 化后路由逻辑不变 |
| 三段式 RBAC+版本缓存 | `back/roles/services.py` | 保留，新权限键按 §10 追加 |
| 统一取号（行锁防重） | `back/core/services.py next_number` | 保留，所有新单据编号走它 |
| 全局审计 | `back/audit/signals.py` | 增强为字段级 diff（§4.4） |

### 1.2 三大缺口（复刻主战场）

1. 🔴 **财务会计层**：科目表/凭证/总账/自动过账/应收/核销/银行对账/税务/财务报表/期末结账 几乎全空白。
2. 🔴 **库存单据层**：只有流水内核，无库位/盘点/调拨/批次/成本引擎/补货计算。
3. 🟠 **采购销售前端单据链**：无 PR/RFQ/报价/发票/三单匹配/价格表/POS/销售员佣金。

### 1.3 其他缺口

UOM/批次序列号/信用额度/数据权限未接线/真实调度引擎/会签并行/工单 SLA/项目工时/资产/知识库/绩效/单据打印引擎。

---

## 2. 总体架构原则

### 2.1 Django app 划分

新增 app 与现有 app 扩展并行，遵循基线"一域一 app"：

| app | 类型 | 职责 | 阶段 |
|---|---|---|---|
| `accounting` | 新增 | 科目/期间/凭证/总账/过账/应收应付/核销/银行/税务/报表/结账/催收 | M1 |
| `warehouse` | 扩展 | 库位/收发货/盘点/调拨/批次/属性集/成本/补货 | M2 |
| `procurement` | 新增 | 采购申请/询价/采购发票/三单匹配（`purchase` 保留为采购订单） | M3 |
| `sales` | 新增 | 报价/价格表/销售发票/POS/销售员佣金/订阅（`orders` 保留为商城订单） | M3 |
| `production` | 扩展 | 需求/预测/资源排程/MRP[增强] | M4 |
| `project` | 新增 | 项目/阶段/任务/工时费用 | M4 |
| `asset` | 新增 | 资产卡片/分组/交付/处置/注册/折旧[增强] | M4 |
| `knowledge` | 新增 | 知识条目/分类/全文索引 | M4 |
| `performance` | 新增 | 目标/指标/比率/绩效报表/SLA | M4 |
| `request` | 新增 | 服务工单/SLA/升级 | M4 |
| `auction` | 新增 | 竞价拍卖（B_ 域） | M4 |
| `crm` | 新增 | 线索/商机/销售阶段/合同/活动（CRM_ 域） | M4 |
| `hr` | 新增 | 职位/薪资（HR_/C_Job 域） | M4 |
| `print_engine` | 新增 | 单据打印格式/PDF/条码/套打/归档 | M4 |
| `scheduling` | 新增 | Celery 任务编排/告警/调度日志 | M0 |
| `common_doc` | 新增 | 统一单据框架（§3）/UOM/汇率/数据权限接线 | M0 |

> `orders`/`purchase`/`settlement`/`merchants`/`tenants` 等既有 app 语义不变，新域通过外键与钩子协作，避免大重构。

### 2.2 分层与依赖

```
common_doc(单据框架/UOM/汇率) ──┐
accounting(过账引擎) ───────────┼──> 所有业务单据 app
warehouse(库存内核) ────────────┘
scheduling(Celery) ──> accounting/warehouse/workflow/request/performance
```

- 业务单据 app 依赖 `common_doc`（状态机）与 `accounting`（过账钩子），不反向依赖。
- 过账引擎通过**注册表**解耦：`accounting` 定义 `Doc` 基类，各业务 app 注册自己的凭证适配器（借鉴 Compiere `MDocBaseType.getAccountingInstance` 反射）。

### 2.3 多租户

- 延续每租户独立库 + 控制平面（`tenants`/`console`/`service_plugins` 在 control 库）。
- 所有新 app 表建在**租户库**；Celery 任务、过账、报表均须在 `activate_tenant(tenant)` 上下文内执行。
- 模块开关 `TenantModule` 追加新域键（accounting/procurement/sales/project/asset/...），默认关闭，租户按需开通。

---

## 3. 统一单据框架（common_doc，核心机制）

借鉴 Compiere `ad/src/org/compiere/process/DocAction.java`、`DocumentEngine.java`、`doc/DocStatus.txt`。
（勘误：v1.0 写的 `StateEngine.java` 是**流程**状态机「Process State Engine, based on OMG Workflow State」，
单据状态机在 `DocumentEngine.java`，824 行。）

### 3.1 DocStatus 状态机

```
Drafted(DR) → InProgress(IP) → Completed(CO) → Closed(CL)
                    │              │
                    │              ├─→ Voided(VO)   作废(未过账/未履约)
                    │              └─→ Reversed(RE) 冲销(已过账,生成红冲分录)
                    └─→ NotApproved(NA) 审批拒绝
```

| 状态 | 码 | 含义 | 允许动作 |
|---|---|---|---|
| Drafted | DR | 草稿 | prepare, complete, void |
| InProgress | IP | 处理中(已提交待审批/待履约) | approve, reject, complete, void |
| Completed | CO | 已完成(履约+过账) | close, reverse, reactivate, void |
| Closed | CL | 已关闭 | reactivate |
| Voided | VO | 已作废 | — |
| Reversed | RE | 已冲销 | — |
| NotApproved | NA | 审批未通过 | reactivate, void |

> 口径（2026-11-15 拍板）：**七态简化**，不引入 Compiere 的 AP/IN/WP/WC/?? 等历史状态。
> `reactivate` 在 CO/CL 上要求先撤销过账（`posted=Y` 时拒绝，错误码 `doc_posted_locked`）；
> CO 且已过账时 `void` 由引擎转为 `reverse` 生成红冲（对标 `MInvoice.voidIt → reverseCorrectIt`）。

### 3.2 DocAction 动作

`prepare / complete / approve / reject / void / reverse / close / reactivate`（**8 个**）。

> 勘误：v1.0 把 `reactivate / reActivate` 并列写成 9 个，实为同一动作的重复大小写。

- 端点约定：`POST /api/{domain}/{doc}/{id}/{action}/`（如 `/api/procurement/purchase-order/12/complete/`）。
- 动作模板（借鉴 `DocActionTemplate`）：`before{Action}` 校验 → 状态迁移 → `after{Action}` 钩子（过账/库存/审批/审计）。
  钩子只有 before/after 两个时机，`before` 抛 `DocActionError` 即中止迁移、状态不变。
- `complete` 钩子链：库存单据 → `record_movement`；财务相关 → 过账适配器注册表（§2.2）；审批命中策略 → 转 `InProgress` 等审批回调。
- 审批回调再次 `complete` 时须带 `approval_granted=True`，否则会对同一单据反复发起审批。

### 3.3 与现有状态机兼容映射

| 现有 | 现状态 | 映射 DocStatus | 迁移策略 |
|---|---|---|---|
| `orders.Order` | pending/confirmed/shipped/delivered/cancelled/refunded | DR/IP/CO/CO/VO/RE | 加 `doc_status` 影子字段，旧字段保留供商城前端 |
| `purchase.PurchaseOrder` | draft/confirmed/partial_received/received/cancelled | DR/IP/IP/CO/VO | 同上 |
| `production.ProductionOrder` | draft/confirmed/in_progress/completed/cancelled | DR/IP/IP/CO/VO | 同上 |
| `settlement.Settlement` | pending/confirmed/paid | DR/IP/CO | 同上 |

> 原则：**旧 `status` 仍是唯一事实源**，`doc_status` 是派生影子字段，统一供过账/审批/打印/报表使用。
>
> 勘误（实现口径）：v1.0 写的「由信号同步」在本仓库行不通——四个旧单据的状态写入全部走
> `save(update_fields=[...])` 白名单，`post_save` 里改 instance 不落库，补一次 `save()` 又会二次触发
> 全局审计（`audit/signals.py` 无 sender 过滤）。改为 `common_doc.models.ShadowDocStatusMixin`
> 在 `save()` 内派生并把 `doc_status` 补进 `update_fields`：单条 UPDATE、原子、不重复审计。
> 存量行由各 app 的 `00xx_backfill_*_doc_status` 数据迁移按映射回填。
> 影子单据**不走** `apply_action`（引擎会拒绝，错误码 `doc_legacy_shadow`），仍走各自服务层改 `status`。

### 3.4 过账状态 Posted（独立于 DocStatus）

Compiere 真实九码（`serverRoot/src/main/server/org/compiere/acct/Doc.java:41-57`，AD_Reference_ID=234，**大小写敏感**）：

| 码 | 常量 | 含义 |
|---|---|---|
| N | STATUS_NotPosted | 未过账 |
| b | STATUS_NotBalanced | 借贷不平衡 |
| c | STATUS_NotConvertible | 无法折算 |
| p | STATUS_PeriodClosed | 期间已关闭 |
| i | STATUS_InvalidAccount | 科目无效 |
| y | STATUS_PostPrepared | 已选待过账 |
| Y | STATUS_Posted | 已过账 |
| E | STATUS_Error | 过账错误 |
| e | STATUS_DocumentError | 单据错误 |

> 勘误：v1.0 写的 `{N 未过账, b 过账中, p 已过账, e 过账错误, i 忽略, Y 已选待过账}` 六码且释义错位
> （`p` 是期间关闭不是已过账，`Y` 才是已过账，`y` 是已选待过账）。

`complete` 不阻塞于过账：过账异步（Celery）或同步可选，失败置 `posted=e` 并写 `posting_note`，支持重过账（先删旧分录）。
过账适配器用 savepoint 包住：PG 下适配器抛错会污染外层事务，不回滚到保存点就写不进 `posted=e`。

### 3.5 横切约定

- **编号**：一律 `core.next_number(biz_type)`，新单据注册 NumberRule（§10.3）。
- **审批**：`workflow.request_approval(doc_type, obj)`，新单据注册 doc_type 与回调。
- **审计**：`audit` 信号自动留痕 + 字段级 diff（§4.4）。
- **权限**：端点 `require_permission("{domain}:{doc}:{action}")`。
- **并发**：状态迁移与金额/库存写操作 `select_for_update` + `transaction.atomic`。

---

## 4. 基础设施（M0）

### 4.1 PostgreSQL 迁移（D29）

- `settings.py`：`default`（租户平面）与 `control`（控制平面）均改 `django.db.backends.postgresql`，连接参数走环境变量；`db_routers.py` 路由逻辑不变。
  实现：`DB_ENGINE` 开关（`postgresql` 默认 / `sqlite3` 回退），单测自动走 `TEST_DB_ENGINE`（默认 sqlite3）。
- `docker-compose.yml`：postgres 16 + redis 7 + back + admin + front + uniapp(H5)。
  实现：默认只起基础设施（`docker compose up -d`），应用服务在 `apps` profile（`--profile apps`）；
  worker/beat 独立服务；`scripts/docker/pg-init/01-control-db.sh` 首次初始化建控制平面库。
- 迁移脚本：`scripts/migrate_sqlite_to_pg.py`（逐租户 dump→load，校验行数/关键聚合）；SQLite 文件归档不删。
  实现：三段式 `dump` / `load` / `verify`，产物落 `back/archive_sqlite/<时间戳>/`（已 gitignore）；
  load 后必须重置 PG 序列（loaddata 保留原主键，序列不前进会导致后续插入冲突）；
  `Tenant.db_name` 由 SQLite 文件名改写为 PG 库名。
- 租户开通 `provision_tenant` 改为 `CREATE DATABASE`（替换 SQLite 建文件），`migrate_tenant` 不变。
  实现：`tenants.services.create_tenant_database()` 走维护库 + autocommit（`CREATE DATABASE` 不能在事务块内执行），
  库名用 `psycopg.sql.Identifier` 参数化；默认库名 `default_tenant_db_name(code)` 按引擎给出。
- 单测可用 SQLite 临时库加速，但 CI 增加 PG 服务跑全量回归（`.github/workflows/ci.yml` 的 `back-pg` job）。

### 4.2 Celery + Redis（D30）

- `scheduling` app：Celery app 实例、beat  schedule、任务基类 `TenantTask`（执行前 `activate_tenant`，执行后复位）。
  实现：`TenantTask` 复用 `tenants.services.tenant_db`（恢复到「进入前」的连接配置而非基础库，防 worker 进程串租户）。
- 任务幂等：以 `(tenant, biz_type, biz_id, period)` 去重；失败重试+死信日志。
  实现：`scheduling.TaskRunLog`（控制平面）+ `task_run()` 上下文管理器，
  幂等键 = sha256(`tenant|task|biz_type|biz_id|period`) 唯一约束；超过 `max_retries` 置 `dead`。
- beat 任务清单（**M0 只落已实现的两项**，其余随所属里程碑接入）：

| 任务 | 频率 | 对标 Compiere |
|---|---|---|
| `accounting.post_pending` | 每 5 分钟 | AcctProcessor |
| `workflow.expire_timeouts` | 每小时 | WorkflowProcessor 超时催办 |
| `warehouse.run_replenish` | 每日 | Replenish 计算 |
| `scheduling.run_alerts` | 每 15 分钟 | AlertProcessor |
| `accounting.run_dunning` | 每日 | DunningRun |
| `request.process_escalation` | 每小时 | RequestProcessor/ECR |
| `performance.calc_sla` | 每日 | SLAGoalProcess |
| `tenants.expire_subscriptions` | 每日 | （erp-mall 扩展） |
| `production.run_mrp`[增强] | 每日 | M_Demand/Replenish |

- 替换 `tools` 的 `time.sleep(1)` mock 调度为真实 Celery 触发。
  实现：`ScheduledTask.celery_task` 存任务路径，`run_task_now` 建 `TaskExecutionLog` 后
  `scheduling.tasks.run_scheduled_task.apply_async(...)` 立即返回（不再阻塞请求线程），
  执行结果由任务回填日志；未配置任务路径返回 400 而非假成功。

> 任务名口径：Celery 按模块生成名字，实际注册名是 `scheduling.tasks.*`
> （如 `scheduling.tasks.workflow_expire_timeouts`），beat 与 `dispatch_tenant_task` 均用全名。
> M0 已落地：`ping` / `dispatch_tenant_task` / `workflow_expire_timeouts` / `expire_subscriptions` / `run_scheduled_task`。
> 订阅宽限期天数尚未拍板（`Subscription` 无 `grace_days` 字段），当前口径为 `end_date` 已过即置 `expired`，
> `grace` 状态留给人工置位；审批超时过期只写 `ApprovalLog(action=timeout)`，不回调业务单据（无 `expired` 处理器）。

### 4.3 数据权限接线

- 落地 `roles/data_scope.py DataScopeManager.for_user()`：在采购/销售/库存/财务/工单的 QuerySet 上按 `self/department/department_below/all` 过滤。
- 组织维度：新增 `Org`（对标 AD_Org，租户内组织树），单据带 `org_id`，数据权限按组织+部门双维。

> 实现口径（已落地）：
> - 模型声明三维修剪路径（`scope_user_field` / `scope_dept_field` / `scope_org_field`，支持跨关系如 `warehouse__org`、`purchase_order__org`）：
>   采购单/生产单/库存流水/审批单（`created_by·operator` + `department` + `org`）、商城订单与仓库/仓库商品（仅 `org`，订单无员工归属人维度）、应付与付款（沿 `purchase_order__*`）。
> - 组织可见范围 = 角色授权组织（`RoleOrg`）∪ 本人组织（`AdminProfile.org`）；**两者都未配置时组织维度整体跳过**（存量账号/单组织部署兼容）。
> - `self` 档：命中归属人；模型无归属人维度时只剩组织裁剪，组织也未配置则不可见（防「无维度模型被整表放行」）。
> - `department` / `department_below`：命中「角色授权部门（`RoleDept`）∪ 本人部门（及下级）」；本人无部门且角色未授权部门时退回本人口径。
> - 创建时归属快照 `scope_kwargs(model, user)`：`org_id` 取本人组织（回退默认组织）、`department_id` 取本人部门；历史空归属行仅 `all` 档可见。
> - 管理面：组织树/部门管理/角色「数据范围 + 授权组织·部门」/用户「所属组织·部门」四块界面（菜单 `settings:org:*`、`settings:staff:*`）。
> - 测试：`roles/tests.py` 23 项（四档 × 组织维、无部门回退、无组织/无归属人维度、跨关系路径、归属快照、部门子树）；测试库全新迁移暴露并修复四处回填迁移缺 `users.0009_adminprofile_fix` 依赖（全新库 migrate 会因 `AdminProfile` 历史态无 `department_id` 崩溃）。

### 4.4 审计字段级 diff

- `audit/signals.py`：`pre_save` 取旧值，`changes` 记 `{field: {old, new}}`（替换现仅 `{'new': 全量}`）。
- 控制平面审计：取消 `/console/` 期间无条件暂停，改为独立 control 审计表。

> 实现口径（已落地）：
> - `pre_save` 按**保存所用库**取旧值快照（`snapshot_instance`：跳过 `auto_now`，Decimal/日期/bytes 统一 JSON 安全化），`post_save` 只记真正变化的字段 `{field: {old, new}}`；无变化写 `changes=null`；取不到旧值（raw 写入等）退回 `{'new': 全量快照}`；`DELETE` 仍记 `{'deleted': 全量快照}`。
> - 平面感知落点：`audit_on_control_plane()` 标记后写控制库 `console.ControlOperationLog`（表 `console_controloperationlog`，复用 `CONTROL_APP_LABELS` 路由；`console.0003_control_operation_log`，租户库记录迁移但跳过建表），默认写租户库 `audit.OperationLog`；用户按**主键**写入，避免 `/console/` 期间 `request.user` 来自 default 连接、日志行在 control 别名时被 `allow_relation` 拒绝；`ContentType` 在目标库解析，保证同库外键。
> - `TenantRoutingMiddleware` 的 `/console/` 分支由 `suspend_audit()` 改为 `audit_on_control_plane()`，平台操作不再丢审计；`suspend_audit()` 仅保留给迁移/开通等目标库可能无审计表的系统写入。
> - admin 操作日志详情按原样渲染 `changes` JSON，天然兼容新 diff 形状，前端零改动。
> - 测试：`audit/tests.py` 15 项（创建/更新 diff/FK 变更/无变化/删除快照/暂停/无请求/JSON 安全化/控制平面写入与 diff/平面恢复）；真实中间件探针（`/console/` 新增域名绑定）验证控制库审计 1 条（动作/归属账号/IP/UA/描述）、租户库零新增。

### 4.5 UOM 计量单位（common_doc）

- `UOM`（对标 C_UOM：名称/符号/精度/是否基础单位）、`UOMConversion`（C_UOM_Conversion：源/目标/乘率/除率）。
- 物料 `Product` 加 `uom_id`；单据行支持 `uom_id + qty_entered + qty_converted`（基本单位）。

> 实现口径（已落地）：
> - 模型（`common_doc/models.py`）：`UOM`（`symbol` 唯一、`precision` 默认 2、`is_base`、`is_active`）、`UOMConversion`（`from_uom`/`to_uom` + `multiply`/`divide`，`(from,to)` 唯一，`clean()` 禁自换算且率必须 > 0）。
> - 换算语义（`common_doc/uom.py`，对齐 Compiere）：`to = from * multiply / divide`；无正向行时用反向行按 `divide/multiply` 兜底；都缺抛 `UomError`。`quantize_quantity()` 按目标单位精度 `ROUND_HALF_UP`。
> - 基本单位口径：`product.uom` → `default_uom()`（优先 `pcs`，否则首个 `is_base`）；`integral_base_quantity()` 要求折算后的基本单位数量为**整数**（存量库存/过账数量均为整数），小数直接报错。
> - 单据行接线：`Product.uom`（PROTECT，可空）+ 采购行/商城订单行/生产领料行各加 `uom`/`qty_entered`/`qty_converted`；`quantity` 继续表示**基本单位数量**（库存/过账口径），四租户迁移回填存量行 `uom=SKU 物料单位`、`qty_entered=qty_converted=quantity`，历史空 `Product.uom` 回填 `pcs`。
> - 采购链：`PurchaseOrderItemWriteSerializer` 接受 `uom_id + qty_entered`（或旧 `quantity`）；服务层 `_validate_items` 统一折算，命中 UOM 时校验 `qty_entered > 0` 与整数基本数量，持久化 `uom`/`qty_entered`/`qty_converted`。商城下单与生产领料当前按物料基本单位快照写入。
> - 管理面：`/api/common/uoms*`、`/api/common/uom-conversions*`（`settings:uom:{view,create,update,delete}`），admin「系统设置 → 计量单位」页；产品表单新增「计量单位」下拉；采购单行可选单位与录入数量（SKU 切换默认带出物料单位）。
> - 种子（`common_doc.0002`，控制库跳过、可逆）：件/箱/千克/克（`kg`、`pcs` 为基础单位），`箱→件 12`、`千克→克 1000`。
> - 测试：`common_doc/tests/test_uom.py` 13 项 + `purchase/tests.py` 3 项（箱→件折算、旧整数口径兼容、小数基本数量拒绝）。

### 4.6 汇率（common_doc）

- `Currency`（C_Currency：ISO 码/精度/符号）、`ConversionRate`（C_ConversionRate：源/目标/日期/乘率/除率/类型）。
- 外币单据折算本位币（过账引擎用，§5.4）。

> 实现口径（已落地）：
> - 模型（`common_doc/models.py`）：`Currency`（`code` 三位 ISO 唯一、`precision`、`is_base`）、`ConversionRate`（源/目标 + `rate_date` + `rate_type`（即期/公司/平均）+ `multiply`/`divide`，四字段唯一）；`clean()` 禁同币种且率必须 > 0。
> - 取数语义（`common_doc/fx.py`）：取 `rate_date <= 业务日期` 的**最近一条**（默认业务日期 = 当天），无正向行时反向兜底；都缺抛 `FxError`。
> - 本位币解析顺序：`finance.AccountingProfile.currency` → `Currency.is_base` → `'CNY'`；`to_base_amount()` 供过账引擎（§5.4）调用，`quantize_amount()` 按目标币种精度 `ROUND_HALF_UP`。
> - **范围取舍**：本期只落地主数据 + 折算服务/查询 API，**不给业务单据加币种快照字段**——当前无 accounting app/过账引擎，单据级币种、汇率快照与汇兑差额属 §5.4 过账口径，留待 M1 一并设计（避免先加字段后改语义）。
> - 管理面：`/api/common/currencies*`、`/api/common/conversion-rates*`、`/api/common/fx/convert/`（`settings:currency:{view,create,update,delete}`），admin「系统设置 → 币种汇率」页（本位币不可删、已有汇率引用的币种不可删）。
> - 种子（`common_doc.0002`，控制库跳过、可逆）：CNY（本位币）/USD/EUR，2026-01-01 即期 USD→CNY 7.1、EUR→CNY 7.8。
> - 测试：`common_doc/tests/test_fx.py` 11 项（本位币解析、最近生效日、反向兜底、精度、汇率类型隔离、缺汇率报错）。

---

## 5. P0 财务会计层（accounting，M1）

> 设计参考：Compiere `serverRoot/src/main/server/org/compiere/acct/`（Doc/Fact/FactLine/Doc_*）、`base/.../report/`（FinReport/TrialBalance）、`ad/.../model/MAcctSchema/MAccount/MElementValue`。

**M1 定稿决策（2026-11-15 产品负责人拍板）**：

- **科目体系**：《企业会计准则》应用指南汇编 **2024**（现行有效；含合同资产/合同负债/使用权资产/租赁负债等新准则科目）。2026 修订征求意见稿（2027 生效）暂不采用。种子直接内置（`accounting/migrations/0002_seed_cn_accounts.py`，约 140 个科目，一级四位码 + 明细六/八位码），不落 JSON fixture。
- **发票范围**：M1 内补**最小进销发票**（采购发票/销售发票各一张单据模型），与收发货分离；发票是应付/应收与税额过账的依据。
- **过账触发**：**同步过账 + 异步补偿**——单据 action 事务内同步生成 Fact，失败不阻断业务但落补偿任务由 Celery 重试；不得出现业务成功而总账长期缺失。
- **商城 B2C 订单**：M1 即接入自动过账（下单/支付/退款按 §5.4 适配器生成分录），不只做 B2B。

### 5.1 数据模型映射

| Compiere 表 | 新模型 | 说明 |
|---|---|---|
| C_ElementValue | `Account` | 科目表：code/name/类型(资产/负债/权益/收入/费用)/方向/树形/是否汇总/是否启用 |
| C_AcctSchema(+Default/Element/GL) | `AcctSchema` | 会计方案：本位币/成本方法/科目结构/默认科目映射 |
| C_Period / C_PeriodControl | `Period` / `PeriodControl` | 会计期间：年/月起止/状态(开/关/永久关)/单据类型期间控制 |
| GL_Journal / GL_JournalLine / GL_JournalBatch | `Journal` / `JournalLine` / `JournalBatch` | 手工凭证：借贷平衡/期间/币种/过账 |
| Fact_Acct | `Fact` / `FactLine` | 自动分录：单据×方案×过账类型，源币/本位币双金额+段值 |
| C_Invoice(AP) / Payable | `Receivable` / 扩展 `Payable` | 应收/应付台账 |
| C_Payment / C_PaymentAllocate | `Payment` / `PaymentAllocate` | 收付款：收/付/预收/预付/在线支付 |
| C_AllocationHdr / C_AllocationLine | `Allocation` / `AllocationLine` | 核销：多单/折扣/汇差/预收冲应收 |
| C_Bank / C_BankAccount | `Bank` / `BankAccount` | 银行/账户主数据 |
| C_BankStatement(+Line/Loader/Matcher) | `BankStatement` / `BankStatementLine` | 银行对账单/导入/自动匹配 |
| C_CashBook / C_Cash / C_CashLine | `CashBook` / `Cash` / `CashLine` | 现金日记账/备用金 |
| C_Tax / C_TaxCategory / C_TaxDeclaration | `Tax` / `TaxCategory` / `TaxDeclaration` | 税/税组/税务申报 |
| C_OrderTax / C_InvoiceTax | `OrderTax` / `InvoiceTax` | 单据税额行 |
| GL_Budget / GL_BudgetControl | `Budget` / `BudgetControl` | 预算/预算控制 |
| GL_Distribution(+Line) | `Distribution` / `DistributionLine` | 费用分摊 |
| GL_Fund / GL_FundRestriction | `Fund` / `FundRestriction` | 专款基金/限制 |
| C_Dunning(+Level/Run/RunEntry/RunLine) | `Dunning` / `DunningLevel` / `DunningRun` | 催收 |
| C_PaymentTerm | `PaymentTerm` | 账期规则(到期日/折扣) |
| T_Aging | `Aging`（报表临时） | 账龄 |

### 5.2 科目表 / 会计方案 / 期间

- 预置**中国会计准则科目表**（Compiere 种子只有 US/DE/ES/FR/IT，需自备）：已落 `accounting/migrations/0002_seed_cn_accounts.py`（2024 应用指南汇编，一级四位 + 明细六/八位，含 合同资产 1124 / 合同负债 2203 / 使用权资产 1606 / 租赁负债 2702 等），并按控制库跳过、可逆；同一迁移种下「主账套」（CNY、移动加权平均）+ 20 项默认科目映射 + 当年 12 个期间。
- `AcctSchema` 每租户可多套（主账套+管理账套，`is_default` 唯一由 `save()` 保证），`AccountingProfile` 已加 `acct_schema` 外键（`finance.0006`）。
- 默认科目映射 `SchemaDefaultAccount` 只允许明细且启用的科目；`accounting.services.resolve_account()` 是过账引擎唯一取科目入口，缺失/汇总/停用均报错。
- 期间控制：单据过账前经 `period_is_open(business_date, doc_type)` 校验；`PeriodControl` 可按单据类型覆盖期间开闭；关闭/重开/永久关闭走服务层守卫。
- 年结结转损益到权益已在 M1-6 落地（月结/年结见 §5.10）。

### 5.3 凭证与总账

- `Journal` 手工凭证：行借贷必平（`sum(dr)==sum(cr)`），支持外币（源币+本位币），过账生成 `Fact`。
- 总账/明细账查询：按科目+期间+组织+段值聚合 `FactLine`，支持穿透到源单据。

已落地（M1-2，`accounting.0003`）：

- `Journal` 挂 `DocumentModel`（doc_type=journal，GL 取号）、`JournalLine` 行（借贷 18,2、行摘要、往来单位/产品/组织段值）、`JournalBatch` 批次（JB 取号）；仅草稿可改，`before_complete` 校验期间开放 + 借贷平衡 + 启用明细科目 + 外币折算率 > 0，失败抛 `DocActionError(code='journal_not_postable')`。
- `Fact` 表头唯一约束 `(doc_type, doc_id, schema, posting_type, kind)` 保证幂等；`FactLine` 同时存源币（`amount_source_dr/cr`）与本位币（`amount_acct_dr/cr`），带组织/往来单位/产品段值与 `source_line_id` 供穿透。凭证级 `conversion_rate` 折算，尾差由同侧金额最大行吸收，保证本位币严格平衡。
- 过账适配器 `accounting/posting.py` 经 `common_doc.register_posting_adapter('journal', JournalPostingAdapter())` 在 `AccountingAppConfig.ready()` 注册；重过账先删旧 original Fact 再重建（幂等），冲销生成当日 `kind='reversal'` Fact 并调换借贷，已冲销/已作废拒绝重过账。
- REST：`/api/accounting/journals*`（列表/新建/详情/动作/重过账）与 `/api/accounting/journal-batches*`；`ledger/summary` 返回期初/本期借贷/期末（按科目方向签名，期初由独立查询集计算），`ledger/lines` 返回含来源单据类型/单号/单据 id 的明细。
- admin：`/finance/journals` 凭证管理（行内借贷录入、实时合计与平衡提示、提交过账/重试/重过账/冲销/删除）与 `/finance/ledger` 总账查询（期间/科目/段值筛选 + 余额表下钻明细账）两页，菜单与权限键随 `roles.0021` 种下。

### 5.4 自动过账引擎（核心）

借鉴 Compiere `Doc.post()`：

```
accounting.post(doc):
  for schema in 租户 AcctSchema:
    adapter = registry.get(doc.doc_type)      # 各 app 注册的 Doc 适配器
    facts = adapter.create_facts(doc, schema) # 生成 FactLine(借/贷,源币,本位币,段值)
    校验: 期间开放 / 借贷平衡(允许 suspense 暂记) / 科目有效 / 可折算
    三级补平: 来源平衡 → 段值平衡 → 科目平衡
    单事务: Fact.save + doc.posted='p'
  失败: doc.posted='e' + PostingError note; 重过账先 DELETE 旧 Fact
```

- **适配器注册表**（对标 21 个 Doc_*）：

| 适配器 | 触发单据 | 典型分录 |
|---|---|---|
| `DocPurchaseReceipt` | 采购收货 | 借 库存/贷 应付暂估(GRIR) |
| `DocPurchaseInvoice` | 采购发票 | 借 库存/进项税/贷 应付 |
| `DocSalesInvoice` | 销售发票 | 借 应收/贷 收入/销项税 |
| `DocSalesOrder` | 销售订单(承诺) | 承诺/预算过账(可选 PostingType) |
| `DocPayment` | 收付款 | 借 银行/贷 应收(收) 或 借 应付/贷 银行(付) |
| `DocAllocation` | 核销 | 应收↔收款/预收冲销/汇差 |
| `DocInventory` | 盘点差异 | 借/贷 库存/盘盈盘亏 |
| `DocMovement` | 调拨 | 库存科目间转移 |
| `DocProduction` | 生产领料/产出 | 借 生产成本/贷 库存; 借 库存/贷 生产成本 |
| `DocCostDetail` | 成本调整 | 库存/成本差异 |
| `DocBankStatement` | 银行对账 | 银行/未达账项 |
| `DocCash` | 现金日记账 | 现金/费用 |
| `DocJournal` | 手工凭证 | 按行 |
| `DocProjectIssue` | 项目领料 | 借 项目成本/贷 库存 |
| `DocAsset` | 资产折旧/处置[增强] | 借 费用/贷 累计折旧 |
| `DocMatchInv` | 三单匹配差异 | 借/贷 库存/价差 |

- **PostingType**：Actual/Budget/Commitment/Reservation（对标 Compiere），默认 Actual。
- **段值**：组织/业务伙伴/产品/项目/作业(C_Activity)（对标 AcctSchemaElement），FactLine 携带，供多维报表与作业成本。
- 入口三：Celery 批量 `post_pending`、单据 complete 同步可选、admin 手动"立即过账"按钮（对标 postImmediate）。

已落地（M1-3，`accounting.0004` + `core.0011` + `roles.0022`）：

- **通用过账引擎 `accounting/engine.py`**：`Entry`（科目/借贷/摘要/往来单位/产品/组织/数量/源行 id）→ `validate_entries`（空行、汇总科目、停用科目、负数、双边、借贷不平、组织段不平衡）→ 折算（按行 `amount × rate` 四舍五入到分，每组组织内尾差由同侧最大行吸收，最终本位币严格平衡）→ 幂等重建 `Fact`/`FactLine`（先删旧 ORIGINAL 再建）；`reverse_document_fact` 生成当日 `kind='reversal'` 反向分录并禁止二次冲销。期间开放、会计方案、币种由引擎在行锁内重取，不信任调用方快照。
- **最小进销发票**：`Invoice`（`doc_type='invoice'`，`direction`=purchase/sales，PI/SI 取号）+ `InvoiceLine`（产品/数量/单价/税率，行不含税=`qty×price`、税额=行不含税×税率，均按分四舍五入）；`before_complete` 校验期间 + `validate_invoice`（行非空、产品必填、数量>0、单价>=0、0<=税率<1、外币汇率>0）。采购分录：借 库存商品（逐行）+ 借 进项税额 / 贷 应付账款（含税）；销售分录：贷 主营业务收入（逐行）+ 贷 销项税额 / 借 应收账款（含税）。
- **适配器**：`InvoicePostingAdapter` 注册为 `'invoice'`，与 `'journal'` 并列；`post()` 在 savepoint 内落 `Fact` 并回写 `posted='Y'`/`posting_note`/`period`，失败由 `apply_action` 统一置 `posted='e'` + 备注。
- **同步 + 异步补偿**：单据 `complete`（提交过账）走同步适配器；`accounting.tasks.post_pending`（`TenantTask`，幂等键=单据类型:主键+小时桶）扫描 `已完成/已关闭` 且 `未过账/过账错误/单据错误` 的 `Journal`/`Invoice` 重试，失败写 `posting_note` 留待下次；beat `accounting-post-pending` 每 10 分钟按租户派发。
- **REST / admin**：`/api/accounting/invoices*`（列表/新建/详情/动作/重过账，权限键 `accounting:invoice:view|create|update|delete|post`）；admin `/finance/invoices` 进销发票页（方向/状态/过账筛选、行内产品/数量/单价/税率录入与实时不含税/税额/合计、提交过账/重试/重过账/冲销/删除）。会计方案默认科目缺失时过账报错，需先在「会计方案」页补齐映射。
- **测试**：`accounting/tests/test_invoice.py` 24 项（引擎 5 校验 + 发票过账 9（采购/销售/免税多行/外币尾差/零数量/关期/幂等/冲销净额归零）+ 补偿任务 3 + API 7），`manage.py check`/`makemigrations --check` 干净；浏览器烟测 建单→过账→总账（1405 借 100、22210101 借 13、220201 贷 113、往来单位/产品段值正确）→冲销→余额归零。

### 5.5 应收应付 / 收付款 / 核销

- 销售发票 complete → 生成 `Receivable`（对标现有 `Payable` 对称）；商城订单交付确认亦可生成应收（B2C 已收款则直接核销）。
- `Payment` 统一收/付/预收/预付，支持在线支付（对接现有 `service_plugins` 微信/银盛）。
- `Allocation` 核销：一收款核多发票、一付款核多应付、预收冲应收、折扣、汇差；回写 `Receivable/Payable.open_amount` 与 `is_paid`。

已落地（M1-4，`finance.0007` / `core.0012` / `roles.0023`）：

- **应收**：销售发票 complete 自动生成 `Receivable`（AR 取号、到期日=业务日期+客户账期、组织随发票），发票冲销删除应收；应收已有核销（收付款核销行或手工核销行）时拒绝冲销发票（`DocActionError(code='invoice_receivable_allocated')`）。`open_amount`/`is_paid`/`refresh_status` 与应付对称。
- **收付款**：`Payment` 统一收/付/预收/预付（`DocumentModel`，doc_type=payment，PM 取号），含方向、币种+折算率、往来单位、结算方式（银行/现金/其他）、外部流水号；`PaymentAllocate` 为逐行核销明细（应收或应付、金额、折扣、汇差、`applied` 回写标记），未分配额即预收/预付。`after_complete` 回写余额、`after_reverse` 回退；已完成收付款可追加核销并重过账。
- **手工核销**：`Allocation`/`AllocationLine`（AL 取号）做应收↔应付对冲，过账借应付/贷应收，冲销回退。
- **过账**：`PaymentPostingAdapter`/`AllocationPostingAdapter` 在 `finance/apps.py` 注册——收款 借 银行/现金、贷 应收（已核销）+ 合同负债 2203（未分配）、借 折扣；付款 借 应付（已核销）+ 预付 1123（未分配）、贷 银行/现金、贷 折扣；核销 借 应付/贷 应收；冲销生成 `kind='reversal'` Fact。过账阶段以 `check_open=False` 校验（余额已在 `after_complete` 前回写）。
- **商城订单**：支付成功按收付实现制 `post_external_fact`（doc_type=mall_order）借 银行/现金、贷 主营收入 + 销项税（按商品税率从价税合计反算拆分），退款 `reverse_external_fact`；同步 best-effort + `finance.tasks.post_pending_orders` 每 10 分钟补偿，`accounting.tasks.post_pending` 同时扫描 Journal/Invoice/Payment/Allocation。
- **存量迁移**：历史 `PayablePayment` 转为 `Payment`（`LEGACY-PP-{pk}`，已完成/未过账/不回溯，对应已应用核销行），随后删表。
- **REST**：`/api/finance/receivables*`（列表/详情）、`/api/finance/payments*`（列表/登记/核销/冲销）、`/api/finance/allocations*`（列表/新建/详情）；权限键 `finance:receivable:view`、`finance:payment:view|create|allocate|reverse`、`finance:allocation:view|create`。
- **admin**：`/finance/receivables`（应收列表+收款）、`/finance/payments`（收付款登记/后续核销/冲销）、`/finance/allocations`（应收应付对冲）三页，菜单随 `roles.0023` 种下。
- **测试**：`finance/tests_ar_ap.py` 23 项（应收生成/冲销守卫、部分与全额收款、折扣、预收后核销、币种汇率不一致拦截、冲销回退、超付/超核销、手工核销与冲销、商城订单收入与价税拆分、退款冲销、API 401/403 与 CRUD）；`accounting`+`orders` 133 项回归全绿，`makemigrations --check` 干净，四租户+控制库迁移应用。

### 5.6 银行 / 现金 / 对账

- `BankAccount` 主数据 + 期初余额；`BankStatement` 导入（OFX/CSV，借鉴 `impexp/OFXFileBankStatementLoader`）+ 自动匹配（按金额/日期/对方）+ 手工勾对 + 生成未达账项调节表。
- `CashBook` 现金日记账，`Cash` 单据过账。

已落地（M1-5，`finance.0008–0012` / `core.0013` / `roles.0024`）：

- **银行主数据**：`Bank` + `BankAccount`（编码、开户行、账号（可空）、币种、记账科目、期初余额、组织），账面余额 = 期初 + 已过账收款 - 已过账付款。
- **对账单**：`BankStatement`（BS 取号，明细行 `BankStatementLine`）支持 CSV（列：日期/摘要/流水号/收入/支出，带表头别名）或结构化 rows 导入；状态 imported/partial/reconciled，`reconciliation()` 输出账面余额、未达收付、调整后账面、期末余额与差异。
- **匹配**：`auto_match_statement` 按方向/金额/银行结算方式/日期窗口（默认 ±7 天）/未匹配/账户一致匹配已完成 `Payment`；支持手工匹配、取消匹配、忽略；同一收付款不可重复匹配。匹配时若收付款未指定银行账户，则归属到对账单账户并回写 `Payment.bank_account`（先校验其过账的银行存款科目与账户记账科目一致，否则拒绝匹配），保证账面余额与调节表口径一致。
- **收付款银行账户**：`Payment.bank_account` 可选，银行结算时优先借记/贷记该账户的记账科目；admin 收付款下单在“银行结算”时提供账户选择。
- **现金**：`CashBook` 现金账户 + `Cash`/`CashLine` 现金单据（CS 取号），明细分收入/支出、对方科目、往来单位；过账 借/贷 现金科目与对方科目，冲销生成反向分录；支持 API 与 admin 登记/详情/冲销。
- **过账**：`CashPostingAdapter` 注册 `cash`；`CreateCash` 默认同步过账，`accounting.tasks.post_pending` 补偿扫描包含 Cash。

### 5.7 税务

- `Tax`（税率/类型/有效期/邮编范围 C_TaxPostal）、`TaxCategory` 税组；物料挂税组。
- 单据税额行 `OrderTax/InvoiceTax`：按行计税、价内/价外、汇总；`TaxDeclaration` 税务申报（销项-进项）。
- 现有 `TaxRate` 字典升级为 `Tax`，`Product.tax_rate` 迁移。

已落地（M1-5，`finance.0008–0012` / `core.0013` / `roles.0024`）：

- **税种主数据**：原 `TaxRate` 原地升级为 `Tax`（保留表 `finance_taxrate` 与 6 条存量数据），新增税种方向（销项/进项/两者）、税组 `TaxCategory`（增值税/其他税费）、生效/失效日期与排序；`Product.tax_rate` 指向 `Tax`。
- **发票税额行**：`InvoiceTax` 在发票过账时按行（商品税率 + 行税率）重建，记录计税金额与税额；发票冲销删除税额行。
- **申报**：`TaxDeclaration`/`TaxDeclarationLine`（按期间 + 销项/进项唯一），从已过账发票税额行汇总生成，支持草稿→已申报；`period_tax_summary` 返回销项/进项/应纳（销项-进项）。
- **REST**：`/api/finance/banks*`、`bank-accounts*`、`bank-statements*`（导入/自动匹配/行匹配/取消/忽略）、`cash-books*`、`cash*`（登记/动作）、`tax-categories*`、`taxes*`、`tax-declarations*`（生成/申报/汇总）；权限键 `finance:bank:view|manage|match`、`finance:bankstatement:view`、`finance:cash:view|create|reverse`、`finance:tax:view|manage|declare`。
- **admin**：`/finance/bank-accounts`（银行+账户）、`/finance/bank-statements`（导入/调节表/匹配）、`/finance/cash`（余额+现金单据）、`/finance/taxes`（税种+申报）四页，菜单随 `roles.0024` 种下。
- **测试**：`finance/tests_bank_tax.py` 24 项（CSV 解析/非法日期、自动/手工匹配与调节差 0、金额不一致拦截、未指定账户的收付款匹配合规回写与科目不一致拒绝、银行账户科目过账、现金过账/冲销/校验与 `finance:cash:reverse` 权限、发票税额行生成与冲销清理、销项/进项申报与申报后禁改、API 与 401/403）；`accounting`+`orders`+`finance` 180 项全绿。

### 5.8 汇率 / 预算 / 分摊 / 基金

- 外币单据按 `ConversionRate` 折算；期末调汇。
- `Budget` 预算编制+`BudgetControl` 控制（承诺/实际超预算预警/拦截）。
- `Distribution` 费用按驱动因子分摊到组织/产品；`Fund` 专款专用限制。
- **期末调汇**（`accounting/fx_revaluation.py`）：扫描未结清的外币应收/应付，按原始汇率与本位币对比、按期末日 `get_rate` 取期末汇率重估，差额走汇兑损益（`FX_GAIN_LOSS` 6604）；调汇凭证以 `[调汇]` 标记、可重建（重算先删本期旧 `[调汇]` 凭证与 Fact 再生成）；支持 `dry_run` 试算（返回逐单明细与收益/损失合计）；`close_period_with_checks` 与 `year_end_close`（12 月）自动先调汇再结转；API `POST /api/accounting/periods/<pk>/fx-revaluation/`（`accounting:fx:revalue`，`roles.0026` 菜单 334），admin 会计期间页「期末调汇」试算/执行弹窗；`accounting/tests/test_fx_revaluation.py` 9 项。
- **预算与预算控制**（`accounting/models.py` 的 `Budget`/`BudgetLine`/`BudgetAlert` + `accounting/budget.py`）：`Budget` 按会计方案 + 年度 + 可选组织编制，控制模式 `off/warn/block`，状态 `draft/active/closed`；`BudgetLine` 为科目 × 期间（0=全年）预算金额；执行情况按科目自然方向（借方科目 借−贷、贷方科目 贷−借）聚合 ACTUAL 实际发生与草稿凭证承诺（排除当前单据），输出预算/实际/承诺/可用/超支/使用率；过账时按预算明细匹配行合计，`warn` 记录 `BudgetAlert`（同单据去重）、`block` 直接拒绝（`预算超支，禁止过账：…`）；`[结转]/[年结]/[结转冲销]/[年结冲销]/[调汇]/[分摊]` 派生凭证跳过控制；Journal/Invoice/Payment 在 `before_complete` 预检、过账引擎与 `post_journal` 兜底；API `/api/accounting/budgets*`（CRUD/action/execution/alerts，`accounting:budget:view|manage`，`roles.0027` 菜单 46），admin `/finance/budgets`（预算编制、明细行、启用/关闭、执行情况与预警抽屉）；`accounting/tests/test_budget.py` 8 项。
- **费用分摊**（`accounting/models.py` 的 `Distribution`/`DistributionLine` + `accounting/distribution.py`）：来源科目 + 分摊总额，明细按目标科目/组织/产品与比例（合计 100%，尾差由末行吸收）；执行时在业务日期所属期间生成 `[分摊]` 凭证（贷来源、借各目标），重算/编辑先删旧凭证与 Fact 再重建，可重置回草稿；API `/api/accounting/distributions*`（`accounting:distribution:view|manage|run`，`roles.0028` 菜单 47），admin `/finance/distributions`（建单/编辑/执行/重置）；`accounting/tests/test_distribution.py` 7 项。
- **专款基金**（`finance/models.py` 的 `Fund`/`FundUsage` + `finance/fund_services.py`）：基金含总额/已用/币种/限定组织/限定往来单位/有效期/状态；付款可挂 `Payment.fund`，过账后占用基金（方向必须付款、币种一致、日期在有效期内、往来单位/组织匹配、金额不超过剩余），写 `FundUsage` 占用流水并累计 `used_amount`；付款冲销自动释放占用、回退余额；基金有付款/占用时禁止删除；API `/api/finance/funds*`（CRUD/action/usages，`finance:fund:view|manage|use`，`roles.0029` 菜单 48），admin `/finance/funds`（基金编制/关闭/占用流水），收付款表单付款方向可选基金；`finance/tests_fund.py` 12 项。
- **E2E**：`m1_accounting_e2e.sh` 扩展至 29 组（M1-8a 调汇试算/执行/幂等、M1-8b 预算内过账与超支拦截、M1-8c 分摊执行/重置、M1-8d 基金占用与超限拒绝/冲销释放），隔离年度 2030 自建自清。

### 5.9 财务报表

| 报表 | 对标 | 说明 |
|---|---|---|
| 试算平衡表 | TrialBalance | 期初/本期/期末借贷 |
| 资产负债表 | FinBalance | 资产=负债+权益 |
| 利润表 | FinStatement | 收入-费用 |
| 总账/明细账 | AccountViewer | 穿透源单据 |
| 应收应付账龄 | T_Aging | 分桶(30/60/90/120+) |
| 现金流量表[增强] | — | 3.02 弱，按科目现金流标记生成 |

- 报表定义配置化（对标 PA_Report/ReportLine/ReportColumn），支持按组织/期间/段值过滤，导出 PDF/Excel。

已落地（M1-6，`finance.0013–0014` / `core.0014` / `roles.0025`）：

- **报表引擎 `accounting/reports.py`**：统一从 `FactLine` 本位币发生额聚合（仅 `posting_type=ACTUAL`），与总账同源；`exclude_closing=True` 时按 `fact.description` 前缀 `[结转]`/`[年结]`/`[结转冲销]`/`[年结冲销]` 排除结账派生分录，保证资产负债表/利润表在关期后仍反映真实损益。支持 `date_from/date_to/org` 过滤，金额统一输出两位小数字符串。
- **试算平衡表**：按期初（全量累计 − 本期）、本期发生额、期末净额（按科目方向拆分借方/贷方）列示，返回 `balanced`；**资产负债表**：资产含成本类科目，负债/权益按贷方取正，未结转损益以「本年利润（未结转）」列入权益，返回 `difference`/`balanced`；**利润表**：期间收入 − 费用 = 净利润。
- **账龄分析 `finance/aging.py`**：按到期日与截止日分桶（未到期/1-30/31-60/61-90/90 天以上），仅统计未结清应收/应付，输出分桶汇总、按往来单位矩阵与逐单明细（单号/到期日/逾期天数/未结金额）；组织过滤仅作用于应收。
- **REST**：`/api/accounting/reports/trial-balance/`、`balance-sheet/`、`income-statement/`（支持 `year`/`period_no`/`date_from`/`date_to`/`as_of`/`org`，权限键 `accounting:report:view`）；`/api/finance/reports/aging/?direction=receivable|payable&as_of=&org=`（权限键 `finance:dunning:view`）。
- **admin**：`/finance/reports` 财务报表页（试算平衡表/资产负债表/利润表/账龄分析四个 Tab，年/期间/截止日/方向筛选，汇总统计、平衡标记与 CSV 导出），菜单随 `roles.0025` 种下。
- **测试**：`accounting/tests/test_reports.py` 9 项（试算/明细账、利润表、资产负债表 213/113/100、关期拦截、重开重结利润不重复、年结 12 期 + 次年期间 + 利润净额 0、API 权限与结账端点）；`finance/tests_reports_dunning.py` 6 项（账龄桶 400/100/200/300、应付桶、催收级别/显式级别、无逾期不生成、API 含催收函与删除）。

### 5.10 期末结账 / 年结

- 期间关闭（禁过账）、试算校验、损益结转（收入/费用→本年利润→未分配利润）、年结生成下年期初。

已落地（M1-6，`accounting/closing.py`）：

- **月结 `close_period_with_checks`**：校验期间为开放、无未完成草稿凭证、试算平衡后，生成 `[结转]` 损益结转凭证（收入转出、费用转出，差额转入「本年利润」，经 `SchemaDefaultAccount.CURRENT_YEAR_PROFIT` 取科目）并同步过账，随后关闭期间。
- **重结幂等**：重开后再结时删除既有 `[结转]` 凭证及其 `Fact` 后重建，不做反向冲销，避免冲销分录落在当前日期期间而扭曲分期报表；结账凭证由报表按描述前缀排除。
- **年结 `year_end_close(year)`**：依次月结 1–11 月，12 月月结后生成 `[年结]` 凭证将本年利润转入「未分配利润」（`RETAINED_EARNINGS`），确保下一年 12 个期间存在，最后以全年试算平衡校验。
- **REST**：`POST /api/accounting/periods/<pk>/closing/`、`POST /api/accounting/year-end/`（权限键 `accounting:period:close`，菜单 333）；admin 期间页新增「结账（含校验）」（原「直接关闭」保留）与「年度结账」。

### 5.11 催收

- `Dunning` 催收级别（逾期天数/费用/利息）、`DunningRun` 批量生成催收函（打印引擎）、回写应收催收状态。

已落地（M1-6，`finance/dunning.py`）：

- **级别**：`Dunning`（唯一编码/级别序号、逾期起止天数、催收费用率、逾期利息率、启停），种子 D1 1–30、D2 31–60、D3 61–90（费用 0.50%/利息 0.05%）、D4 91+（1.00%/0.10%）。
- **执行批次**：`run_dunning(as_of, dunning=None, org=None)` 仅处理未结清且已逾期的应收；不指定级别时按逾期天数自动匹配启用级别，指定级别时跳过区间外单据；按未结金额计算费用/利息，生成 `DunningRun`（DR 取号）+ 明细快照（往来单位/单号/到期日/逾期天数/级别/未结/费用/利息/催收函正文），并回写应收 `dunning_level`/`last_dunned_at`。
- **催收函**：`letter_document(run, line=None)` 生成批次或单笔纯文本催收函，含到期日、逾期天数、未结金额、费率与利息。
- **REST / admin**：`/api/finance/dunnings*`（列表/新建/维护/删除，删除有批次引用时拒绝并提示停用）、`/api/finance/dunning-runs*`（列表/执行/详情）、`/api/finance/dunning-runs/<pk>/letter/?line=`（text/plain）；权限键 `finance:dunning:view|manage|run`；admin `/finance/dunnings` 催收管理页（催收级别 CRUD + 批次列表 + 执行催收 + 明细抽屉 + 催收函预览/复制），菜单 45/451/452 随 `roles.0025` 种下。

### 5.12 M1 验收标准

- [x] 采购收货→采购发票→付款→核销 全链自动过账，试算平衡。
- [x] 销售发票→收款→核销 全链过账，应收账龄正确。
- [x] 手工凭证借贷不平衡被拒；期间关闭后过账被拒。
- [x] 银行对账单导入+自动匹配率≥80%（测试数据），未达账项调节表平衡。
- [x] 资产负债表/利润表/试算平衡表数据与 FactLine 聚合一致。
- [x] 重过账幂等（先删旧分录），过账失败可重试。

已验收（M1-7 + M1-8，`back/docs/test/m1_accounting_e2e.sh`，29 组 212 断言双跑幂等）：

- 覆盖 0–29 组场景：预清理/登录/菜单/期间 → 采购收货计提应付 → 采购发票过账 → 重过账幂等 → 销售发票 A/B 与应收 → 试算/资产负债表/利润表 → 应收/应付账龄 → 催收级别 CRUD 与指定/自动催收 + 催收函 → 收付款核销（付款前试算 226、付款后 452）→ 银行对账单 CSV 导入与自动匹配 2/2、调节差异 0 → 不平凭证拒绝 → 期间结账（利润 100、[结转] 凭证）→ 关期拒过账/重开重试/重结幂等（[结转] 仅 1 张）→ 年结 2031（11 期 + [年结] + 2032 十二期）→ 未分配利润 100 → 匿名 401 → 期末调汇（USD 应收重估损失 11.30、试算不落凭证、重算仅 1 张 [调汇]）→ 预算控制（预算内过账、超支拒绝、执行可用 0）→ 费用分摊（执行生成凭证、重置回草稿）→ 专款基金（付款占用 300、余额 700、超额 400、冲销释放回 1000）→ 终清理残留 0 + 取号序列还原 11 项。
- 隔离口径：使用 2030–2032 年度与 `M1E2E-` 前缀，脚本首尾自清并还原 11 类取号序列；账龄断言按测试往来单位取数，不校验含历史数据的合计；验收跑在临时 8121 实例（`PYTEST_VERSION=1` + `/tmp` 库副本）上完成，不触碰本机 8020 开发库与用户进程。
- 已知数据态依赖：本地库存量应付（5135）使「应付账龄合计」不可断言固定值，脚本改为按供应商断言；CI 标签集补入 `accounting`（32 标签）。

---

## 6. P1 库存单据层（warehouse 扩展，M2）

> 设计参考：Compiere `base/.../model/MInOut/MInventory/MMovement/MCost/MStorage`、`ad/.../model/X_M_Locator/X_M_Lot/X_M_AttributeSetInstance`。

### 6.1 数据模型映射

| Compiere 表 | 新模型 | 说明 |
|---|---|---|
| M_Locator | `Locator` | 库位：仓×区×架×位/是否默认/容量 |
| M_InOut(+Line/LineMA/Confirm) | `InOut` / `InOutLine` | 收发货单：销售出库/采购入库/客户退货/供应商退货/其他出入库 |
| M_Inventory(+Line/LineMA) | `Inventory` / `InventoryLine` | 盘点单：计划→计数→差异→过账 |
| M_Movement(+Line/Confirm) | `Movement` / `MovementLine` | 调拨单：仓间/库位间 |
| M_Lot / M_LotCtl | `Lot` / `LotControl` | 批次/批次规则 |
| M_SerNoCtl | `SerialControl` | 序列号规则 |
| M_AttributeSet(+Instance/Exclude) | `AttributeSet` / `AttributeSetInstance` | 属性集(批次/序列/保质期/自定义属性) |
| M_Cost / M_CostDetail / M_CostQueue / M_CostElement / M_CostType | `Cost` / `CostDetail` / `CostQueue` / `CostElement` | 成本引擎 |
| M_Replenish | `Replenish` | 补货规则：最小/最大/安全库存/补货点 |
| M_Storage | 扩展 `WarehouseGoods` | 加 locator/批次/属性集维度 |
| M_Transaction | 现有 `StockMovement` | 保留为内核流水 |
| M_Warehouse_Acct | `WarehouseAcct` | 仓库科目映射(过账用) |

### 6.2 关键机制

- **库存维度升级**：`WarehouseGoods` 唯一键从 `仓×商品×SKU` 扩为 `仓×库位×SKU×批次×属性集`；`StockMovement` 同步加维度。兼容迁移：现有数据归入"默认库位/无批次"。
- **单据→流水**：`InOut/Inventory/Movement` complete 时逐行调 `record_movement`（保留行锁+三重校验），单据是流水的"因"，流水是单据的"果"。
- **成本引擎**（落地 `costing_method`）：
  - 移动平均：每次入库重算 `unit_cost = (现库存金额+入库金额)/(现数量+入库数量)`，出库按当前均价。
  - FIFO：`CostQueue` 分层，出库按层消耗。
  - 成本要素 `CostElement`（材料/工费/制造费用），与 `production/costing.py` 卷积打通，完工成本回填库存。
  - 每次成本变动写 `CostDetail`，过账生成库存/成本差异分录。
- **批次/序列号追溯**：入库赋批次/序列，出库指定，`AttributeSetInstance` 贯穿单据行→流水→成本，支持正反向追溯查询。
- **补货计算**：Celery `run_replenish` 按 `Replenish` 规则算净需求（现库存+在途-安全库存），生成采购建议/生产建议（联动 M3/M4）。
- **盘点**：盘点计划冻结库位→录入实盘→差异复盘→complete 生成盘盈盘亏流水+过账。
- **确认单**：`InOutConfirm/MovementConfirm` 支持分批确认（对标 Compiere）。

### 6.3 M2 验收标准

- [x] 采购入库/销售出库/退货/调拨/盘点 五类单据 complete 正确写流水，库存与锁定量一致。
      （已验收：`back/docs/test/m2_inventory_e2e.sh` 第 5–11 组，125 断言双跑幂等）
- [x] 移动平均与 FIFO 成本计算单测覆盖（含负库存拦截、零成本、多层 FIFO）。
      （已验收：`warehouse/tests_m2_docs.py` CostEngineTest；E2E 第 15–17 组）
- [x] 批次正反向追溯：给定批次查全部出入库；给定出库单查批次来源。
      （已验收：E2E 第 12–13 组，批次 8 条流水/单据反查/序列号追溯）
- [x] 补货计算生成正确净需求建议。
      （已验收：E2E 第 14 组，现库存 12/补货点 20/上限 50 → 建议 38）
- [x] 库存估值报表与 Cost 聚合一致；库存单据过账分录正确。
      （已验收：E2E 第 18 组，估值/Cost/Fact 1405 三方一致 325；分录借 1405 贷 220202、借 6301 贷 1405、借 1901 贷 1405 均断言）

---

## 7. P2 采购销售单据链（M3）

> 设计参考：Compiere `base/.../model/MOrder/MInvoice/MRequisition/MatchInv/MatchPO/MPriceList/MCommission`、`ad/.../model/X_C_RfQ/X_C_POS`。

### 7.1 采购（procurement）

| Compiere | 新模型 | 说明 |
|---|---|---|
| M_Requisition(+Line) | `Requisition` / `RequisitionLine` | 采购申请：需求部门→审批→转 PO |
| C_RfQ(+Line/LineQty/Response/ResponseLine) | `RfQ` / `RfQResponse` / `RfQResponseTier` | 询价：邀请供应商→报价（含数量阶梯）→比价→转 PO |
| C_Invoice(AP)(+Line/Tax/PaySchedule) | `PurchaseInvoice` / `PurchaseInvoiceLine` | 采购发票：税额行/付款计划 |
| MatchPO / MatchInv | `MatchPO` / `MatchInv` | 三单匹配：PO-收货-发票 数量金额匹配+差异 |
| C_InvoiceBatch(+Line) | `InvoiceBatch` | 批量发票 |
| C_PaymentTerm | `PaymentTerm`（accounting） | 账期 |

- 链路：`Requisition → RfQ → PurchaseOrder(现有) → InOut(收货,M2) → PurchaseInvoice → MatchInv → Payable → Payment → Allocation`。
- 三单匹配：按 PO 行/收货行/发票行匹配数量与金额，差异生成 `MatchInv` 调整+过账（价差/量差）。
- 采购退货：`InOut` 供应商退货子类型 + 红字采购发票。
- **RFQ 数量阶梯报价**（2026-11-19 补强，M3 遗留第 2 项）：`RfQResponseTier` 挂在报价行下，按起订量/截止量分档给价（区间左闭右闭、不重叠，无上限档仅一条且必须为最高档）；报价总额与比价均按询价需求数量取「适用阶梯价」，未命中区间回退报价行基础单价；授标转采购单按中标报价数量命中阶梯价落单；报价 API 支持 `items[].tiers`，admin 报价弹窗支持逐行多档录入，比价与详情展示阶梯明细。

### 7.2 销售（sales）

| Compiere | 新模型 | 说明 |
|---|---|---|
| C_Order(Quotation) | `Quotation` / `QuotationLine` | 报价单：报价→转销售订单 |
| M_PriceList(+Version)/M_ProductPrice | `PriceList` / `PriceListVersion` / `ProductPrice` | 价目表：采购/销售/版本/有效期 |
| M_DiscountSchema(+Break/Line) | `DiscountSchema` | 折扣表：阶梯/按品类/按伙伴 |
| C_Invoice(AR)(+Line/Tax/PaySchedule/Schedule) | `accounting.Invoice`(sales) / `InvoiceLine` | 销售发票：复用统一发票；行/税/付款计划；`is_return` 红字 |
| C_POS(+Key/KeyLayout) | `PosTerminal` / `PosShift` / `PosOrder` / `PosKey` / `PosKeyLayout` | POS 收银[增强：3.02 结账空壳需自研]；键位布局与在线收款已补强 |
| C_Commission(+Amt/Detail/Line/Run) | `Commission` / `CommissionRun` | 销售员佣金：规则→计算→佣金单 |
| C_Subscription(+Type/Delivery) | `Subscription` / `SubscriptionType` / `ServiceLevelPlan` / `SubscriptionDelivery` | 订阅/服务级别：交付记录与 SLA 赔付抵扣 |
| C_Campaign / C_Channel | `Campaign` / `Channel` | 营销战役/渠道 |
| M_InOut(客户退货) | `InOut(customer_return)` + 红字 `Invoice` | 销售退货：回库 + 红字发票 + 应收冲减 |

- **B2B 销售链**：`Quotation → SalesOrder → InOut(出库) → SalesInvoice → Receivable → Payment → Allocation`。
- **与商城 orders 的关系**：`orders`（B2C）保留；`SalesOrder`（B2B）新增。两者共用 `InOut/SalesInvoice/Receivable`。商城已收款订单交付后生成应收并自动核销。
- **价格表**：物料挂销售/采购价目表，订单/发票取价按 `PriceListVersion` 有效期+伙伴折扣；`DiscountSchema` 阶梯折扣。
- **POS[增强]**：Compiere 3.02 `SubCheckout` 是空壳，需自研完整收银：班次开班/收银/支付方式(现金/卡/微信)/现金抽屉/班结/小票打印。复用 `orders` 支付网关。
- **POS 键位布局**（M4 补强，M3 遗留第 1 项）：`PosKeyLayout`（列数、全局默认部分唯一、启停用）+ `PosKey`（布局内 seq 唯一；商品/支付方式/折扣/数量/切换布局/结账/清屏七类动作，SKU、按下数量、按钮值、跳转布局、占列数、快捷键）；终端可绑定布局，未绑定时回退全局默认；收银台按布局渲染键位网格并支持快捷键与切布局。
- **POS 在线收款**（M4 补强，M3 遗留第 7 项）：`PosPayment` 增通道/商户交易号/唤起参数/收款状态；`sales/pos_gateway.py` 将微信映射 `wechat_pay`、支付宝/银行卡映射 `yspay`，统一 H5 下单/查单与金额校验；结账时在线行只落 `pending` 并取唤起参数，查单成功后才建财务收款并核销应收（幂等），撤单保留应收，班结前须确认或撤销全部待确认在线收款。
- **销售员佣金**：`Commission` 按销售员/品类/回款比例计算，`CommissionRun` 周期生成佣金单→应付。与 `settlement` 平台抽佣独立。
- **订阅**：周期性服务/订阅计费，`Subscription` 到期 Celery 提醒/续费。
- **订阅交付/SLA**（M4 补强，M3 遗留第 8 项）：`ServiceLevelPlan` 约定响应/解决时限、可用率与违约赔付比例，订阅类型可设默认、订阅可覆盖；`SubscriptionDelivery` 记录服务期、交付量、首次响应/解决时间与中断时长，`review` 判定达标/违约并计算赔付；计费依据支持「按周期」与「按交付数量」，未抵扣赔付在下期计费统一抵扣，净额为 0 时不生成发票但仍记台账。
- **销售退货**（M3 补强）：对已完成销售发票按行部分/全部退货，生成 `InOut(customer_return)` 回库与红字销售发票；红字分录借收入/销项税、贷应收，税额取负；应收按未收金额冲减，已收清差额转客户退款应付（AP）；冲销红字回补应收并删除未付款退款应付；原发票存在完成退货时禁止冲销。
- **报价/订单审批**（M3 补强）：`quotation`/`sales_order` 接入 `ApprovalPolicy`，条件支持金额/数量/折扣率/往来单位；命中时发出/确认返回 202 并保持草稿，审批通过后自动发出/确认，驳回留痕。
- **分期开票计划**（M4 补强，M3 遗留第 4 项）：`sales.InvoiceSchedule` 按销售订单约定多期开票——`percent`（按明细数量比例分摊）与 `milestone`（按行给定里程碑数量）两种依据，`planned/invoiced/blocked/skipped` 四态；到期由 Celery beat `sales-invoice-schedule-due` 或页面「到期批量开票」出票，交付数量不足只转「待交付」不判失败，补够后自动复活；已开票/已取消行作为历史保留，重建计划从剩余最大期次接续。
- **商城 B2C 交付转应收**（M4 补强，M3 遗留第 6 项）：`Receivable.mall_order` 一对一挂已收款商城订单，交付时按「实收-已退」生成应收并自动核销、整单退款删除，C 端买家按单条归集往来单位「商城买家」挂账（D18：不破坏 C 端不入主数据）。**业务台账口径**：不建 `Invoice`/`Payment`，GL 仍只有支付成功时那一张收款制凭证。

### 7.3 M3 验收标准

- [x] PR→RFQ→PO→收货→采购发票→三单匹配→付款 全链贯通，匹配差异正确过账。
- [x] RFQ 数量阶梯报价：区间校验（不重叠/无上限唯一且最高）、按需求数量取适用价参与比价、转采购单按阶梯价落单。
- [x] 报价→销售订单→出库→销售发票→收款→核销 全链贯通。
- [x] 价目表取价+阶梯折扣计算正确（含有效期/版本）。
- [x] 销售员佣金计算与平台抽佣互不干扰。
- [x] POS 开班→收银→班结 现金抽屉平衡，小票打印。
- [x] POS 键位布局：布局/按键 CRUD、终端默认与绑定布局回退、收银台键位网格动作正确；在线收款只在下单成功后可查单，查单成功才落财务收款并核销应收，重复轮询幂等、撤单保留应收、班结拦截待确认行。
- [x] 销售退货：红字销售发票 + 客户退货入库 + 应收冲减/已收清转退款应付，可退数量与冲销守卫正确。
- [x] 报价单/销售订单命中审批策略时挂起待审（202），通过后自动发出/确认。
- [x] 分期开票计划：按比例/按里程碑多期开票，到期出票、交付不足转待交付、补交付后复活，重复开票与超量计划被拒。
- [x] 商城已收款订单交付后生成应收并自动核销，且不重复过账（凭证仍只有一张、不生成销售发票）。
- [x] 订阅交付/SLA：交付记录状态机、响应/解决/中断判定、违约赔付在下期计费抵扣、净额 0 不生成发票、按交付数量计费与开票后回写交付状态。

> 已验收（2026-11-16，M3-9）：`back/docs/test/m3_b2b_e2e.sh` 20 组 199 断言双跑幂等全绿——PR/RFQ 两条入口各转 PO、收货 20、挂单发票 20×6.00+13% 税（GRIR 100 / 进项税 15.60 / 价差 20 / 应付 135.60）与三单匹配价差、应付净额 120 付款核销；报价取价 100→95 折扣转单、出库 6 开票 570、收款核销；POS 终端取价与九折含税 203.40、找零 46.60、小票三要素、班结短款 −3.40；佣金 5% 回款 28.50 生成员工应付且平台抽佣台账 3/2/5 不变；订阅 300+6% 计费 318/暂停拒计费/恢复。
>
> 补强验收（2026-11-16，M3 遗留第 3/5 项）：`back/docs/test/m3_sales_return_e2e.sh` 12 组 79 断言双跑幂等全绿——报价 950 命中审批 202→通过自动 sent、转单 950 折扣命中 202→通过 confirmed；出库 2 开票 190→应收→收款；退货 1 红字 95 + 回库 + 退款应付 95，再退 1 合计 190、库存回 10；超退/红字再退/原票冲销（`invoice_has_returns`）均 400；既有 `m3_b2b_e2e.sh` 199 断言回归全绿。
>
> 补强验收（2026-11-18，M3 遗留第 4/6 项）：`back/docs/test/m4_schedule_ar_e2e.sh` 16 组 120 断言双跑幂等全绿——三期 30/30/40 建计划、比例合计 120% 与里程碑超量均 400；2038-01-20 批量到期只出首期 600（应收 600），基准日推进到 2038-02-20 第二期转待交付并在备注写明缺口（带「待交付：」前缀，出票成功后自动清除且不误删用户自填备注），补出库后复活开票 600、重复开票 400、取消期不可开；replace 重建保留 2 张已开票历史行、新行 seq 接续为 4；里程碑单按行 3 件开票 300、6 件转待交付；台账与订单概览的里程碑行按 `schedule_line_display` 批量取商品名回显「商品名 ×数量」（不再退化成「行 3 ×3」）；商城 B2C 下单支付 176 后交付生成应收 176 并自动收清（归集单位「商城买家」、回写商城单号），交付前后 `mall_order` 凭证均 1 张、收款借方仅一次、无额外销售发票，整单退款后应收删除。
>
> 补强验收（2026-11-18，M3 遗留第 1/7/8 项）：`sales` 单测 **181 项全绿**（POS 43、订阅 39）覆盖键位布局 CRUD/默认回退/动作校验、在线下单/查单幂等/金额不符拒付/撤单/班结拦截、SLA 判定与赔付抵扣/零额不出票/按交付计费；API 走真实 URL 与三段式权限；全量 42 标签 **1149 项 OK**、pytest 69 passed，`check` 0 issues、`makemigrations --check` 干净、四租户与控制库迁移及 admin 构建通过。
>
> 补强验收（2026-11-19，M3 遗留第 2 项）：`procurement` **44 项全绿**（新增阶梯区间校验 6 种非法组合、总价按适用阶梯价 530 与有效价命中/回退、高基础价供应商凭需求数量档位胜出 7.5 转单 450、API 阶梯往返）；全量 42 标签 **1153 项 OK**、pytest 69 passed；`check` 0 issues、`makemigrations --check` 干净；四租户 `migrate_all_tenants` 全部应用 `procurement.0003`；admin `vite build` 通过；`m3_b2b_e2e.sh` **199 断言全绿**（RFQ 比价金额改为按需求数量取适用价后全链无回归）。

---

## 8. P3 生产增强 + 其他域（M4）

### 8.1 生产增强（production 扩展）—— ✅ 已完成（2026-11-16）

| Compiere | 新模型 | 说明 |
|---|---|---|
| M_Demand(+Line/Detail) | `Demand` / `DemandLine` | 需求：独立需求/预测消耗 |
| M_Forecast(+Line) | `Forecast` / `ForecastLine` | 销售预测 |
| S_Resource(+Type/Assignment/UnAvailable) | `Resource` / `ResourceAssignment` | 资源/产能/排程/不可用 |
| M_Replenish | `Replenish`（M2） | 补货联动 |
| — | `MRP`[增强] | 净需求：扣现库存/在途/安全库存→采购/生产建议（超 3.02） |
| — | `WorkCenter`/`Routing`[增强,可选] | 工作中心/工艺路线（超 3.02，Adempiere 才有，默认不做） |

- 现有 BOM/生产订单/成本卷积保留；成本与会计过账打通（`DocProduction`）。
- 资源排程：`Resource` 产能日历 + `ResourceAssignment` 生产订单占用，冲突检测。

已落地口径（M4-1）：`Demand/DemandLine`（DM 取号，草稿→生效→关闭/取消，独立需求按预测期间先消化预测、未消化部分计入毛需求）、`Forecast/ForecastLine`（FC 取号，期间交集入 MRP）、`Resource/ResourceAssignment`（RS 取号、日产能、按日累计冲突检测与负荷视图）；MRP 净需求 = 毛需求（生效需求 + 生效预测 + 在制未领料）+ 安全库存 − 在库 − 在途（采购未收 + 在制未产出），有启用 BOM 建议生产否则采购；`DocProduction` 完工自动过账（借 WIP 材料/贷库存、借 WIP 工费/贷应付职工薪酬、借库存/贷 WIP 产出），会计缺失留痕 `posted=E` 可手动重试；admin 四页签计划页（需求/预测/MRP/资源）。验收脚本 `back/docs/test/m4_planning_e2e.sh` 82 断言双跑幂等。

### 8.2 项目 + 工时费用（project）✅ 已完成

| Compiere | 新模型 |
|---|---|
| C_Project(+Type/Phase/Task/Line/Issue/Acct) | `Project` / `ProjectPhase` / `ProjectTask` / `ProjectLine` / `ProjectIssue` |
| S_TimeExpense(+Line)/S_ExpenseType/S_TimeType | `TimeExpense` / `TimeExpenseLine` / `ExpenseType` |

- 项目树（阶段/任务）、项目领料（`ProjectIssue`→库存+过账项目成本）、工时费用报销（`TimeExpense`→应付）。

已落地口径（M4-2）：`Project`（PJ 取号，草稿→进行中→完成/取消，工时材料/固定总价/内部三型，合同额与客户/负责人/起止日期）、`ProjectPhase`/`ProjectTask`/`ProjectLine`（阶段名项目内唯一、任务负责人与计划工时、预算/收入/成本计划行）；`ProjectIssue`/`ProjectIssueLine`（PJI 取号，`DocumentModel` 草稿→完成/冲销；完成时逐行 `record_movement` 出库并按成本引擎回填单位成本/金额，合计归集项目成本，借 1472 合同履约成本/贷库存；冲销回补库存并生成红字分录）、`ExpenseType`（编码唯一、小时/天/次、默认费率、可计费）与 `TimeExpense`/`TimeExpenseLine`（TE 取号；行金额缺省按工时×费率，完成生成员工 AP 应付并借 1472/贷应付，已发生付款的应付禁止冲销）；项目成本汇总（材料+工时/毛利/阶段明细）与守卫（存在未完成领料/工时不可完成、已有归集成本不可取消、非草稿不可删除、仅进行中项目可领料/登记工时）；`accounting.0016` 新增 1472 科目与 `project_cost` 映射，`core.0024` 三条取号规则，`roles.0041` 项目/领料/工时费用/费用类型四菜单与权限键；admin 四页（项目树详情/领料/工时费用/费用类型）。验收脚本 `back/docs/test/m4_project_e2e.sh` 87 断言双跑幂等。

### 8.3 资产（asset）

| Compiere | 新模型 |
|---|---|
| A_Asset(+Group/Delivery/Retirement) | `Asset` / `AssetGroup` / `AssetDelivery` / `AssetRetirement` |
| A_Registration(+Attribute/Product/Value) | `AssetRegistration` | 

- 资产卡片/分组/领用交付/处置；注册保修。
- **折旧[增强]**：3.02 折旧能力有限，自研直线法/工作量法折旧引擎，月度 Celery 计提→`DocAsset` 过账（借 费用/贷 累计折旧），处置损益。

### 8.4 知识库（knowledge）

| Compiere | 新模型 |
|---|---|
| K_Entry(+Category/Related/Comment)/K_Category/K_Topic/K_Type | `KnowledgeEntry` / `KnowledgeCategory` |
| K_Index(+Log/Stop)/K_Synonym/K_Source | `KnowledgeIndex`（全文检索）/ `Synonym` |

- 知识条目/分类/关联/评论；全文索引（PG `tsvector` 或 ES）+同义词+停用词。

### 8.5 绩效（performance）

| Compiere | 新模型 |
|---|---|
| PA_Goal(+Restriction)/PA_Measure(+Calc)/PA_Ratio(+Element) | `Goal` / `Measure` / `Ratio` |
| PA_Benchmark(+Data)/PA_Achievement/PA_ColorSchema | `Benchmark` / `Achievement` |
| PA_Report(+Column/ColumnSet/Line/LineSet/Source)/PA_Hierarchy | `PerfReport` / `PerfReportLine` |
| PA_SLA_Criteria/Goal/Measure | `SLACriteria` / `SLAGoal` / `SLAMeasure` |

- 目标/指标/比率定义→Celery 计算→绩效报表/仪表盘；SLA 服务级别度量（与 request 联动）。

### 8.6 请求工单 + SLA（request）

| Compiere | 新模型 |
|---|---|
| R_Request(+Type/Update/Updates/Action/Processor/Route) | `Request` / `RequestType` / `RequestUpdate` |
| R_RequestTypeUpdates | `RequestEscalation`（升级 ECR） |

- 工单：类型/优先级/状态/分配/处理记录/升级；邮件转工单（对标 RequestProcessor）；SLA 响应/解决时限度量+超时升级（Celery）。
- 与商城售后（`orders.OrderAftersale`）区分：售后是交易逆向，工单是服务请求；可互转。
- 已落地：`Request.source`（web/email/aftersale）+ `email_from`/`email_message_id`；邮件建单按 Message-ID 幂等
  （`POST /api/request/tickets/from-email/`）；售后→工单 `tickets/from-aftersale/`（售后单唯一）、
  工单→售后 `tickets/<pk>/to-aftersale/`（按订单校验金额/类型，工单已关联售后则幂等返回）。

### 8.7 竞价拍卖（auction）

| Compiere | 新模型 |
|---|---|
| B_Topic(+Category/Type)/B_Offer/B_Bid(+Comment)/B_Buyer(+Funds)/B_Seller(+Funds) | `AuctionTopic` / `AuctionOffer` / `Bid` / `Buyer` / `Seller` |

- 买方/卖方/资金/出价/结标。全量复刻含此域；若业务无拍卖场景可模块开关关闭。
- 已落地：`AuctionHold` 保证金台账（首次出价按场次 `deposit` 冻结，中标没收、其余释放，取消场次全释放）；
  买方余额拆分 `deposit_balance`/`held_amount`/`available_balance`，提现受冻结额约束；
  充值/冻结查询 `POST buyers/<pk>/deposit/`、`GET buyers/<pk>/holds/`；
  `AUCTION_ENABLED` 环境开关（默认 true）关闭后服务层/API 统一拒绝。

### 8.8 培训（并入 project 或独立）

- `S_Training/S_Training_Class` → `Training` / `TrainingClass`（培训课程/班级/报名）。

### 8.9 CRM（crm）

| Compiere | 新模型 |
|---|---|
| C_Lead / C_LeadQualification / CRM_LeadSource | `Lead` / `LeadQualification` |
| CRM_Opportunity / CRM_SalesStage | `Opportunity` / `SalesStage` |
| CRM_Activity | `CRMActivity` |
| CRM_Contract | `CRMContract` |
| C_Campaign / C_Channel | `Campaign` / `Channel`（与 sales 共用） |

- 线索→商机→销售阶段推进→报价/订单（接 sales）→合同；活动跟进记录；营销战役归因。
- 与 `partners` 业务伙伴联动（线索转伙伴），与 `request` 工单区分（CRM 售前 vs 售后服务）。

### 8.10 HR 薪资（hr）

| Compiere | 新模型 |
|---|---|
| C_Job / C_JobCategory / C_JobAssignment / C_JobRemuneration | `Job` / `JobCategory` / `JobAssignment` |
| HR_Payroll / HR_PayrollLine / HR_PayrollType | `Payroll` / `PayrollLine` / `PayrollType` |

- 职位/职类/任职/薪酬标准；薪资单（按员工×期间×薪资项）→应付→过账。
- 注：Compiere 3.02 HR 较基础，复刻其职位+薪资单结构；复杂考勤/个税专项扣除列为 `[增强,可选]`。
- 员工主数据复用 `users`/`partners`（内部员工），不另建。

### 8.11 告警（scheduling）

- `AD_Alert(+Rule/Recipient/Processor)` → `Alert` / `AlertRule` / `AlertRecipient`：SQL 规则→Celery 执行→通知（站内/短信/邮件）。

### 8.12 工作流增强（workflow 扩展）

- 会签（计数/比例）、并行分支、加签/转办/退回指定节点、超时催办（Celery）。
- 对标 Compiere `AD_WF_Node/NodeNext/NextCondition/Block/Responsible`。
- 新单据 doc_type 全部接入审批策略：`asset_depreciation`/`asset_retirement`/`payroll`/`project_issue`/
  `time_expense` 走 `DocumentModel.approval_doc_type` 通用门（complete 命中策略转 InProgress，
  审批通过回调 `apply_action(..., approval_granted=True)` 完成并过账，驳回转 NotApproved，
  `after_complete` 不会在审批前提前触发）；`crm_contract` 生效门（签署/改为生效时转审批，草稿等待）、
  `auction_topic` 开拍门（开始场次前审批）；取消/结束单据自动终止待审批任务。

### 8.13 单据打印引擎（print_engine）

> 设计参考：Compiere `print/`（LayoutEngine/PrintElement/ReportEngine），但用现代库重写。

| Compiere | 新方案 |
|---|---|
| AD_PrintFormat(+Item)/AD_PrintTableFormat/AD_PrintFont/AD_PrintPaper | `PrintFormat` / `PrintFormatItem`（配置化套打模板） |
| LayoutEngine/StringElement/TableElement/BarcodeElement | 渲染引擎：**WeasyPrint**(HTML→PDF) + **python-barcode**/qrcode |
| ReportEngine createPDF/HTML/CSV | 输出 PDF/HTML/Excel(openpyxl) |
| ArchiveEngine/AD_Archive | `PrintArchive`（单据 PDF 归档，对接 storage/OSS） |

- 预置套打模板：销售发票/采购订单/送货单/盘点单/收款凭证/催收函/POS 小票。
- 条码/二维码（批次/序列/单据号）。

### 8.14 数据导入导出

- 借鉴 `impexp/ImpFormat`：`ImportFormat` 配置化映射（CSV/Excel→任意单据），现有 `batch` 导入导出落地。
- 银行对账单 OFX/CSV 导入（§5.6）。

### 8.15 M4 验收标准

- [x] MRP[增强] 净需求计算正确（扣库存/在途/安全库存），生成采购/生产建议。（2026-11-16 验收：`m4_planning_e2e.sh` 需求 8 先消化预测 7（毛 8）−在库 2→生产 6、外购 7−3→采购 4，GET/POST 同口径）
- [x] 项目领料→项目成本归集→过账；工时费用→应付。（2026-11-17 验收：领料 3×5=15 出库 20→17 自动过账；工时 4h+2h 显式金额 50→450 生成 AP 应付；冲销回补库存并生成红字分录、未付应付删除；`m4_project_e2e.sh` 87 断言双跑幂等）
- [x] 资产月度折旧计提过账，处置损益正确。（2026-11-17 验收：成本 1200/12 月→月折旧 100，计提完成累计折旧 100/净值 1100，凭证借 `depreciation_expense` 贷 `accumulated_depreciation` 平衡；处置收入 1200→收益 100，资产状态 retired，处置凭证平衡；`asset-monthly-depreciation` beat 注册）
- [x] 工单 SLA 超时升级触发；绩效指标 Celery 计算正确。（2026-11-17 验收：首响/解决时限内正常解决；强制逾期后 `ticket-sla-scan` 升级 1 单并留升级记录；绩效手工度量 90→目标 90 达成率 100、报表评分 100；`request-process-escalation`/`performance-monthly` beat 注册）
- [x] 工作流会签/并行/超时催办可用。（2026-11-17 验收：3 并行节点 `all` 会签通过；加签变 2 项任务、退回待办、转办 200；回填 `updated_at` 后 `remind_timeouts()` 命中 1 单并写催办日志；`workflow-remind-timeouts` beat 注册）
- [x] 销售发票/送货单/凭证套打 PDF 输出正确，条码可扫。（2026-11-17 验收：7 套预置模板 PDF 头 `%PDF`/尾 `%%EOF`、HTML 含单号、Excel `PK`；条码/二维码 PNG magic 正确；归档 `PA…` 下载 SHA-256 一致）
- [x] CRM 线索→商机→报价转化链路贯通；薪资单→应付→过账正确。（2026-11-17 验收：线索资质→转化商机→报价 120.00→合同 CTR→赢单；薪资 2 人应发 18200/扣减 400/实发 17800，完成生成 2 笔应付合计 17800，凭证 6601 借 18200/2211 贷 400 平衡，作废红字并回收应付）
- [x] 工单邮件/售后互转、拍卖保证金与模块开关、新单据审批策略接入。（2026-11-18 验收：邮件 Message-ID 重复投递返回同一工单；售后↔工单双向幂等；保证金充值 1200→出价冻结 100→结标没收；`AUCTION_ENABLED=false` 建场 400；12 类 doc_type 入策略，合同签署命中审批保持草稿、通过后生效；`m4_acceptance_checks.py` 110 断言全绿）

---

## 9. 前端规划

### 9.1 admin（React 18 + Ant Design 5，延续）

按域新增页面（路由挂 `/erp/*` 与现有商城运营并列）：

| 域 | 页面 |
|---|---|
| 财务 | 科目表/会计方案/期间/凭证录入/总账明细账/应收应付/收付款/核销/银行对账/现金/税务/预算/报表(资产负债/利润/试算/账龄)/期末结账/催收 |
| 库存 | 库位/收发货单/盘点单/调拨单/批次序列追溯/成本查询/补货建议/库存估值/库存台账 |
| 采购 | 采购申请/询价比价/采购发票/三单匹配/付款计划 |
| 销售 | 报价单/价目表/折扣表/销售发票/POS 收银/销售员佣金/订阅/营销战役 |
| 生产 | 需求/预测/资源排程/MRP 建议 |
| 项目 | 项目树/工时费用 |
| 资产 | 资产卡片/折旧/处置/注册 |
| 知识 | 知识条目/分类/检索 |
| 绩效 | 目标/指标/绩效报表/SLA |
| 工单 | 工单看板/处理/升级 |
| CRM | 线索/商机/销售阶段/合同/活动/营销战役 |
| HR | 职位/任职/薪资单 |
| 系统 | 打印模板设计/告警规则/调度日志/数据权限/UOM/汇率 |

### 9.2 uniapp（Vue3，商城 + 移动 ERP）

- **商城补齐**：优惠券（领取/使用）、售后申请/进度、收藏、消息、评价、DIY 页渲染对齐 H5。
- **移动 ERP 新增**：
  - 移动审批：待办列表/审批详情/同意拒绝（接 workflow，按角色过滤）。
  - 库存查询：按仓/库位/批次查现库存/锁定量/可用量；扫码（批次/序列/物料）。
  - 经营报表：销售/库存/应收应付关键指标卡片（接 performance/data_visualization）。
  - 工单：我的工单/处理/升级。
  - 扫码出入库：扫物料/批次快捷收发货（接 InOut）。
- 平台：mp-weixin + H5（延续），按租户注入 AppID/域名（现有 `scripts/build-mp-weixin.mjs`）。
- 权限：移动端复用三段式权限键 + 数据权限。

### 9.3 front（H5 商城，维持）

- 保持现有商城能力，按需对齐 uniapp 新增的券/售后/评价（若 H5 已有则不动）。

---

## 10. API 与权限规范

### 10.1 DRF 约定

- ViewSet + Router；列表分页（默认 20）/过滤（django-filter）/排序；金额 `DecimalField(max_digits=12, decimal_places=2)`，数量 `DecimalField(12,4)`。
- 单据动作端点：`POST /api/{domain}/{doc}/{id}/{action}/`，返回单据+新状态+过账结果。
- 错误码统一（借鉴 Compiere `RaiseApplicationError`）：业务校验失败 400 + `{code, message, field}`。

### 10.2 权限键（三段式，追加到 roles 菜单种子）

`{domain}:{doc}:{action}`，action ∈ view/create/edit/delete/{docaction}。例：
`accounting:journal:complete`、`accounting:fact:view`、`warehouse:inout:complete`、`warehouse:cost:view`、`procurement:rfq:create`、`sales:quotation:complete`、`sales:pos:checkout`、`project:project:view`、`asset:asset:depreciate`、`request:request:assign`、`performance:report:view`。

### 10.3 编号规则（core.NumberRule 注册）

新 biz_type：`account`、`journal`、`payment`、`allocation`、`bank_statement`、`receivable`、`inout`、`inventory`、`movement`、`lot`、`requisition`、`rfq`、`purchase_invoice`、`sales_invoice`、`quotation`、`price_list`、`commission_run`、`pos`、`project`、`time_expense`、`asset`、`knowledge`、`request`、`auction`、`dunning_run`、`lead`、`opportunity`、`crm_contract`、`payroll`。

### 10.4 多租户路由

- 新 app 全部租户库；`scheduling` 任务日志可控制平面。
- 所有查询经 `DataScopeManager`（§4.3）+ 租户激活上下文。

---

## 11. 测试与验收

### 11.1 单元测试（pytest，延续 `back/tests` 风格）

- 过账引擎：借贷平衡/期间拦截/重过账幂等/外币折算/三级补平/各 Doc 适配器分录正确。
- 成本引擎：移动平均/FIFO/负库存/零成本/多层卷积/成本回填。
- 核销：多单/预收冲销/折扣/汇差/部分核销。
- 状态机：合法/非法迁移/审批回调/冲销红分录。
- 三单匹配：量差/价差/部分匹配。
- 库存：单据→流水一致性/锁定量/批次追溯。

### 11.2 集成 / E2E（延续 `docs/test` 脚本风格）

- 采购全链 / 销售全链 / 生产全链 / 期末结账 / 银行对账 各一条 E2E。
- 多租户隔离：跨租户数据不可见；Celery 任务租户上下文正确。

### 11.3 阶段验收门禁

- 每阶段（M1–M4）验收标准（§5.12/6.3/7.3/8.13）全过 + CI 全量回归绿 + 关键报表与流水聚合一致，方可进入下一阶段。

---

## 12. 里程碑与依赖

```
M0 基础设施(PG/Celery/单据框架/UOM/汇率/数据权限/审计diff)
  └─> M1 财务会计(accounting)
        └─> M2 库存单据(warehouse, 依赖 M1 过账+成本)
              └─> M3 采购销售链(procurement/sales, 依赖 M2 收发货+M1 发票应收应付)
                    └─> M4 生产增强+其他域(project/asset/knowledge/performance/request/auction/print/workflow增强)
                          └─> M5 前端收口(admin 全量页面 + uniapp 商城补齐&移动ERP) + 全链 E2E + 上线
```

| 里程碑 | 内容 | 相对规模 | 关键依赖 |
|---|---|---|---|
| M0 | 基础设施 | 中 | 无 |
| M1 | 财务会计 | **大**（最重） | M0 |
| M2 | 库存单据 | 大 | M1 |
| M3 | 采购销售链 | 大 | M1+M2 |
| M4 | 生产增强+其他域(project/asset/knowledge/performance/request/auction/crm/hr/print/workflow增强) | 中-大 | M1+M2+M3 |
| M5 | 前端收口+上线 | 中 | M1–M4 |

> 前端页面随各里程碑增量交付（每阶段 admin 页面同步），M5 做 uniapp 移动 ERP 与全链收口。
> 全量复刻工期长，建议按里程碑分批上线（M1 财务即可独立交付价值），不必等全量完成。

---

## 13. 风险与开放问题

| # | 风险/问题 | 应对 |
|---|---|---|
| 1 | 中国会计准则科目表需自备（Compiere 种子无 CN） | 已在 M1-1 内置 2024 应用指南汇编科目表与主账套默认映射；财务可在 admin 科目表页调整 |
| 2 | Compiere POS 结账/资产折旧是半成品 | 标 `[增强]` 自研，不照搬；POS 复用现有支付网关 |
| 3 | 双状态机兼容（旧 status + 新 doc_status） | 影子字段+信号同步，旧前端/E2E 不破 |
| 4 | SQLite→PG 迁移数据一致性 | 逐租户 dump/load + 行数/聚合校验，SQLite 归档 |
| 5 | 过账与现有库存流水一致性 | 库存单据 complete 单事务内 record_movement+post，失败回滚 |
| 6 | 全量范围工期长 | 分批上线，M1 财务先行交付价值 |
| 7 | 工作中心/工艺路线/M_RMA 非 3.02 功能 | 标 `[增强,可选]`，默认不做，避免范围蔓延 |
| 8 | Celery 任务租户上下文泄漏 | TenantTask 强制 activate/复位 + 测试覆盖 |
| 9 | 数据权限接线影响现有查询性能 | 组织+部门索引，灰度开启 |
| 10 | 竞价/培训/知识库等业务必要性 | 模块开关默认关闭，租户按需开通 |

**开放问题（评审时确认）**：
- 科目表用《企业会计准则》还是《小企业会计准则》？是否需多账套（税务/管理）？
- POS 是否本期必须（涉及硬件/收银台）？还是 M3 先做 B2B 销售、POS 延后？
- 竞价拍卖/培训域是否真有业务场景？无则模块开关关闭即可，不删代码。
- 折旧方法（直线/工作量/双倍余额）需求范围？
- 全文检索用 PG tsvector（轻）还是 Elasticsearch（重）？

---

## 附录 A：Compiere → erp-mall 全量映射表

| Compiere 域 | 代表表 | erp-mall 目标 | 阶段 |
|---|---|---|---|
| 总账/科目/期间 | C_ElementValue/C_AcctSchema/C_Period/GL_Journal/Fact_Acct | accounting | M1 |
| 应收应付/收付款/核销 | C_Invoice/C_Payment/C_AllocationHdr | accounting | M1 |
| 银行/现金/对账 | C_Bank/C_BankAccount/C_BankStatement/C_Cash | accounting | M1 |
| 税务/预算/分摊/基金/催收 | C_Tax/GL_Budget/GL_Distribution/GL_Fund/C_Dunning | accounting | M1 |
| 汇率/账期 | C_ConversionRate/C_PaymentTerm | common_doc/accounting | M0/M1 |
| 仓库/库位/库存 | M_Warehouse/M_Locator/M_Storage/M_Transaction | warehouse | M2 |
| 收发货/盘点/调拨/确认 | M_InOut/M_Inventory/M_Movement/*Confirm | warehouse | M2 |
| 批次/序列/属性集 | M_Lot/M_SerNoCtl/M_AttributeSetInstance | warehouse | M2 |
| 成本/补货 | M_Cost/M_CostDetail/M_CostQueue/M_Replenish | warehouse | M2 |
| 采购申请/询价/三单匹配 | M_Requisition/C_RfQ/MatchPO/MatchInv | procurement | M3 |
| 采购发票/批量 | C_Invoice(AP)/C_InvoiceBatch | procurement | M3 |
| 报价/价目表/折扣 | C_Order(Quotation)/M_PriceList/M_DiscountSchema | sales | M3 |
| 销售发票/开票计划 | C_Invoice(AR)/C_InvoiceSchedule | sales | M3 |
| POS/销售员佣金/订阅/营销 | C_POS/C_Commission/C_Subscription/C_Campaign | sales | M3 |
| 需求/预测/资源排程 | M_Demand/M_Forecast/S_Resource | production | M4 |
| 项目/工时费用 | C_Project/C_Phase/C_Task/S_TimeExpense | project | M4 |
| 资产/注册 | A_Asset/A_Asset_Group/A_Registration | asset | M4 |
| 知识库/全文 | K_Entry/K_Category/K_Index/K_Synonym | knowledge | M4 |
| 绩效/SLA | PA_Goal/PA_Measure/PA_Ratio/PA_Report/PA_SLA_* | performance | M4 |
| 请求工单/升级 | R_Request/R_RequestType/R_RequestUpdate | request | M4 |
| 竞价拍卖 | B_Topic/B_Offer/B_Bid/B_Buyer/B_Seller | auction | M4 |
| CRM 线索/商机/合同 | C_Lead/CRM_Opportunity/CRM_SalesStage/CRM_Contract/CRM_Activity | crm | M4 |
| HR 职位/薪资 | C_Job/C_JobAssignment/HR_Payroll/HR_PayrollLine | hr | M4 |
| 培训 | S_Training/S_Training_Class | project | M4 |
| 告警 | AD_Alert/AD_AlertRule | scheduling | M0/M4 |
| 工作流 | AD_WF_Node/NodeNext/NextCondition/Block | workflow | M4 |
| 打印/归档 | AD_PrintFormat/AD_Archive | print_engine | M4 |
| 导入导出 | ImpFormat/OFX | batch/accounting | M4 |
| UOM/组织/数据权限 | C_UOM/AD_Org/AD_Role | common_doc/roles | M0 |
| 物料/业务伙伴增强 | M_Product(UOM/批次)/C_BPartner(信用/联系人) | products/partners | M2/M3 |

## 附录 B：超出 3.02 的增强项与裁剪项

**增强项（3.02 无或半成品，需自研）**：
- 完整 MRP 净需求计算（3.02 仅简单 Replenish）
- 工作中心/工艺路线/工序（Adempiere Libero 才有，**默认可选不做**）
- 资产完整折旧引擎（3.02 折旧有限）
- POS 完整收银结账（3.02 SubCheckout 空壳）
- M_RMA 退货授权单（3.02 仅 M_RMACategory，退货走 InOut 负向）
- 现金流量表（3.02 弱）

**裁剪项（本期不做）**：
- Swing 客户端 / EJB / JBoss / SQLJ 存储过程
- webCM XML/XSLT 老 CMS（erp-mall 已有现代 CMS）
- 数据复制 Replication（运维级，待定）
- 完整 AD_Table/AD_Column 运行时字典（仅借鉴思想做轻量配置化 D31）

## 附录 C：与 Compiere 源码的设计参考索引

| 设计点 | Compiere 源码路径（相对 CompiereSource_302/） |
|---|---|
| 过账引擎 Doc/Fact | `serverRoot/src/main/server/org/compiere/acct/` |
| 单据状态机 | `ad/src/org/compiere/process/DocAction.java`、`StateEngine.java`、`doc/DocStatus.txt` |
| 凭证适配器样例 | `serverRoot/.../acct/Doc_Invoice.java`、`Doc_Payment.java`、`Doc_Allocation.java` |
| 库存/成本模型 | `base/src/org/compiere/model/MInOut/MInventory/MMovement/MCost.java` |
| 三单匹配 | `base/src/org/compiere/model/MatchInv.java`、`MatchPO.java` |
| 价格表/佣金 | `base/src/org/compiere/model/MPriceList/MCommission.java` |
| 财务报表 | `base/src/org/compiere/report/FinReport/TrialBalance/FinBalance.java` |
| 打印引擎 | `print/src/org/compiere/print/`（LayoutEngine/ReportEngine） |
| 工作流 | `base/src/org/compiere/wf/MWFActivity/MWFNode.java` |
| PO 持久框架 | `ad/src/org/compiere/framework/PO.java` |
| 银行对账导入 | `base/src/org/compiere/impexp/OFXFileBankStatementLoader.java` |

---

*本 spec 为路线 A 全量复刻的工程蓝图。评审通过后按 M0→M5 推进，每里程碑独立验收、分批上线。*