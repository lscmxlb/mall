# 商品详情页（商品介绍）改造 SPEC

| 项目 | 内容 |
| --- | --- |
| 文档编号 | PRODUCT-DETAIL-SPEC-001 |
| 版本 | v1.0 |
| 日期 | 2026-11-24 |
| 状态 | 已定稿（按 2026-11-24 用户「按推荐来」确认） |
| 涉及端 | 管理后台（admin）、H5 商城（front）、微信小程序（uniapp）、后端（back） |
| 参考 | 用户提供的旧后台「编辑商品」截图：基础信息 / 规格库存 / 商品详情 / 物流设置 / 会员价·佣金 / 营销设置 / 其他设置，右侧为手机实时预览 |

---

## 1. 背景与目标

### 1.1 背景

现有商品体系的数据字段（标题、摘要、详情 HTML、图片、SKU、视频、产地等）基本齐全，但缺少「商品介绍」这一层的编辑和展示能力：

- 管理后台的详情内容只能用一个 6 行文本域录入，无法插入图片、无法预览；
- 买家端详情页只有一段原始 HTML，缺少商品参数、服务保障等结构化信息；
- 三端展示口径不一致（小程序有评价摘要，H5 没有）。

### 1.2 目标

1. 管理后台提供「商品详情」编辑区：富文本 + 图片上传 + 手机实时预览，沿用现有页面骨架，不硬套旧系统 7 个 Tab。
2. 买家端（H5 + 小程序）详情页结构统一，信息完整：图集/视频、价格与摘要、服务保障、规格、商品参数、图文详情、评价摘要。
3. 后端补齐详情字段输出、商品参数与服务保障的存储、富文本安全清洗与媒体地址处理。
4. 控制改动边界：不动订单、库存、价格、结算链路。

### 1.3 非目标（本期不做）

| 项目 | 原因 |
| --- | --- |
| 物流设置 Tab | 物流是全局/门店口径，商品上无对应字段 |
| 会员价 / 佣金 Tab | 会员价在 `pricing` 价目表、佣金在 `settlement` 分账，均不挂商品 |
| 营销设置 Tab | 营销由优惠券等独立模块承担 |
| 旧系统图文详情补导 | 旧库 `eb_store_description` 未导入，需单独做只读普查后再定 |
| 推荐商品模块 | 详情页 P2 增强，另立需求 |
| H5 评价列表页 | 本期只做评价摘要展示 |
| H5 收藏按钮修复 | 现状为无事件按钮，属独立缺陷，另立工单 |

---

## 2. 现状与差距

### 2.1 管理后台

| 位置 | 现状 | 差距 |
| --- | --- | --- |
| `admin/src/router/index.tsx:241-244` | 列表 / 新建 / 详情 / 编辑路由均已存在 | 列表页无「详情」入口，只读页只能靠手输 URL 访问 |
| `admin/src/components/management/ProductForm.tsx:300` | 「详细描述」为 6 行 `TextArea` | 无富文本、无上传、无预览 |
| `ProductForm.tsx:310` | 特色图需手填素材库 `MediaFile` ID | 不可用，需改为上传 |
| `admin/src/components/management/ProductDetail.tsx:128` | 3 个 Tab：产品信息 / SKU / 图片管理 | 无商品详情预览、无商品参数 |
| `admin/package.json:14-15` | 已安装 `@wangeditor/editor` 与 `editor-for-react` | 全站尚未使用，可直接复用 |
| `back/content/views.py:177` | `POST /api/content/media/` 已支持上传（10MB） | 上传结果当前只返回相对 `url` |

### 2.2 买家端

| 位置 | 现状 | 差距 |
| --- | --- | --- |
| `front/src/pages/ProductDetail.tsx:201` | 轮播、价格、标题、摘要、SKU、数量、详情 HTML、底部栏 | 无服务保障、商品参数、评价摘要、视频 |
| `uniapp/src/pages/product/detail.vue:99` | 有评价摘要/优惠券/收藏，详情用 `rich-text` | 无服务保障、商品参数、视频 |
| `front/src/api/product.ts` | `Product` 类型无视频、产地、参数等字段 | 需补类型 |
| `uniapp/src/api/product.ts` | 同上 | 需补类型 |

### 2.3 后端与数据

| 位置 | 现状 | 差距 |
| --- | --- | --- |
| `back/products/models.py:7-73` | `Product` 有 `video_url`、`origin`、`manufacturer`、`approval_number`、`batch_number` 等字段 | 无商品参数、服务保障字段 |
| `back/products/serializers.py:58-68` | `ProductSerializer` 未输出上述扩展字段 | 前端拿不到 |
| `back/products/models.py:194` | 有 `ParamsTemplate`（参数模板）但商品无参数落点 | 模板无法使用 |
| `back/products/views.py:83` | 列表接口返回完整 `ProductSerializer`，包含 `content` | 详情 HTML 变大后列表payload膨胀 |
| `back/legacy_migration/full_services.py:541-542` | 旧数据把 `store_info`（简介）同时写入摘要与详情 | 多数商品详情为纯文字，图片详情未导入 |
| `back/products/serializers.py:59` | `content` 原样输出，前端 `dangerouslySetInnerHTML` | 存在 XSS 风险，需白名单清洗 |

---

## 3. 范围

### 3.1 本期范围

1. 后端：新增商品参数、服务保障字段与迁移；详情序列化补字段；富文本清洗与媒体地址处理；列表接口瘦身；参数/保障写入校验。
2. 管理后台：编辑页重组为「基础信息 / 商品详情 / 规格库存」三个页内 Tab；商品详情使用 wangEditor + 上传 + 手机预览；商品参数编辑器（支持模板带入）；服务保障选择；特色图/视频上传；列表页补「详情」入口；只读详情页补「商品详情」预览 Tab。
3. H5：详情页按新结构重排，补服务保障、商品参数、评价摘要、视频。
4. 小程序：同结构补齐服务保障、商品参数、视频。
5. 测试：后端单测 + 三端手工验收用例。

### 3.2 关键决策（已拍板）

| # | 决策 | 结论 |
| --- | --- | --- |
| D1 | 是否保留旧系统 7 Tab | 不保留。按现有页面骨架做 3 个页内 Tab，只吸收「基础信息 / 规格库存 / 商品详情」 |
| D2 | 商品参数存储 | 新增 `Product.params` JSON 字段，与系统字段合并展示 |
| D3 | 服务保障 | 商品级 `service_tags`，默认「正品保证 / 快速配送 / 售后无忧」 |
| D4 | 物流/会员价/佣金/营销 | 本版不做 |
| D5 | 旧系统图文详情 | 本版不补导，先支持管理员新录入 |
| D6 | 富文本视频 | 富文本内不插视频；视频走商品字段 `video_url`，在详情页图集区展示 |
| D7 | 小程序渲染 | 继续用 `rich-text`，后台限制输出标签，不引入新组件 |

---

## 4. 页面设计

### 4.1 管理端编辑页（`/products/:id/edit`、`/products/create`）

保留现有单页框架，改为「页头操作条 + 页内 Tab」。编辑模式 3 个 Tab，新建模式 2 个 Tab（规格库存需先保存商品）。

```
┌────────────────────────────────────────────────────────────────┐
│ ← 返回列表   编辑商品：17L 桶装水            [保存修改]        │  页头 sticky
├────────────────────────────────────────────────────────────────┤
│ 基础信息 │ 商品详情 │ 规格库存                                  │  Tab
├────────────────────────────────────────────────────────────────┤
│                                                                │
│  基础信息 Tab                                                  │
│  ┌──────────────────────┬──────────────────────┐               │
│  │ 标题                 │ 状态                 │               │
│  ├──────────────────────┼──────────────────────┤               │
│  │ 物料类型             │ 计量单位             │               │
│  ├──────────────────────┼──────────────────────┤               │
│  │ 分类                 │ 标签                 │               │
│  ├────────┬────────┬────┴─────┬───────────────┤               │
│  │ 重量   │ 尺寸   │ 起购数量 │ 限购数量      │               │
│  ├────────┴────────┴──────────┴───────────────┤               │
│  │ 特色图（上传）        │ 商品视频（上传/URL）│               │
│  ├───────────────────────┴─────────────────────┤               │
│  │ [√] 推荐到首页  [ ] 启用多规格              │               │
│  └─────────────────────────────────────────────┘               │
│                                                                │
│  商品详情 Tab                                                  │
│  ┌───────────────────────────────┬──────────────────────┐      │
│  │ 摘要 [______________________] │   手机预览（375px）  │      │
│  │ ┌───────────────────────────┐ │  ┌────────────────┐  │      │
│  │ │ 富文本工具栏              │ │  │ 标题 / 价格    │  │      │
│  │ │ H B I U S 颜色 对齐 列表   │ │  │ 服务保障徽标   │  │      │
│  │ │ 链接 图片 分割线 撤销 重做│ │  │ 商品参数表     │  │      │
│  │ ├───────────────────────────┤ │  │ 图文详情…      │  │      │
│  │ │                           │ │  └────────────────┘  │      │
│  │ │        编辑区域           │ │                      │      │
│  │ │                           │ │  （随编辑实时更新）  │      │
│  │ └───────────────────────────┘ │                      │      │
│  ├───────────────────────────────┴──────────────────────┤      │
│  │ 商品参数：[从模板带入 ▾] [+ 添加参数]                │      │
│  │ 系统参数：产地/生产厂家/批准文号/批号                 │      │
│  │ 自定义参数：名称 | 值 | 上移 | 下移 | 删除           │      │
│  ├──────────────────────────────────────────────────────┤      │
│  │ 服务保障：[正品保证 ×] [快速配送 ×] [售后无忧 ×] [+ ] │      │
│  └──────────────────────────────────────────────────────┘      │
│                                                                │
│  规格库存 Tab                                                  │
│  └── 现有 SkuManagement 组件原样嵌入 ──────────────────────┘    │
└────────────────────────────────────────────────────────────────┘
```

页面实现要点：

1. **页头 sticky**：返回 / 标题 / 保存按钮，长表单无需滚动到底。
2. **表单唯一**：整个页面共用一个 antd `Form`；Tab 使用 `items` 且每项 `forceRender: true`，避免未激活 Tab 的字段未注册导致校验漏项。
3. **保存失败定位**：`onFinishFailed` 根据 `errorFields[0].name` 映射到所属 Tab 并自动切换，避免错误提示藏在其他 Tab。
4. **新建模式**：只显示「基础信息」「商品详情」；创建成功后跳转编辑页再配置 SKU（沿用现有逻辑）。
5. **现有校验保留**：标题必填、无规格商品创建时必填价格、详细描述必填。详细描述从纯文本改为富文本后，空内容判定为「去除标签后无文本且无图片」。

### 4.2 管理端只读详情页（`/products/:id`）

现有页面保留并扩展为 4 个 Tab：

| Tab | 内容 |
| --- | --- |
| 产品信息 | 现有字段（价格区间、库存、分类、标签、上下架状态等） |
| 商品详情 | 复用编辑页的手机预览组件：标题/价格/服务保障/商品参数/图文详情 |
| SKU | 现有 SKU 表格 |
| 图片管理 | 现有 `ProductImageList` |

同时在 `admin/src/components/management/ProductList.tsx` 操作列补「详情」按钮，跳转 `/products/:id`（当前只读页无入口）。

### 4.3 H5 商品详情页（`/h5/products/:id`）

区块顺序：

1. **图集**：现有轮播；有 `video_url` 时在图集下方增加视频块（`<video controls preload="metadata" poster={首图}>`）。
2. **价格与标题**：现有价格、划线原价、标题、摘要。
3. **服务保障**：横向徽标列表（如 ✅ 正品保证 / 🚚 快速配送 / 🔄 售后无忧），数据来自 `service_tags`；为空不渲染。
4. **领券入口**：保留现有。
5. **规格选择**：保留现有。
6. **购买数量**：从详情区下方前移到规格之后。
7. **商品参数**：两列表格，斑马纹；数据规则见 §5.5；为空不渲染。
8. **图文详情**：现有 `content` 渲染；为空不渲染。
9. **评价摘要**：均分 + 评价数 + 最新 2 条；纯展示，不做跳转（H5 无评价列表页）；接口失败静默。
10. **底部操作栏**：保留现有（首页 / 购物车 / 收藏 / 加入购物车 / 立即购买）。

### 4.4 小程序详情页（`uniapp/src/pages/product/detail.vue`）

在现有结构上增量修改：

1. 图集下方增加视频块（`<video :src="product.video_url" controls>`）。
2. 价格卡下方增加服务保障徽标行。
3. SKU、数量之后增加商品参数卡（与 H5 同数据源、同顺序）。
4. 保留评价摘要卡、优惠券、收藏。
5. 图文详情保持在最后，使用 `rich-text`；标签限制见 §5.1。

---

## 5. 交互与展示规则

### 5.1 富文本编辑器（管理端）

- 组件：`@wangeditor/editor` + `@wangeditor/editor-for-react`（已在依赖中），封装为 `RichTextEditor`，通过 `value` / `onChange` 接入 antd `Form.Item name="content"`。
- 工具栏能力（按截图精简，不配视频）：

| 分组 | 能力 |
| --- | --- |
| 文本 | 标题级别、加粗、斜体、下划线、删除线、文字颜色、背景色、字号、清除格式 |
| 段落 | 左/中/右对齐、无序列表、有序列表、引用、分割线 |
| 插入 | 链接、上传图片 |
| 历史 | 撤销、重做 |

- 编辑器高度 480–600px，`placeholder` 为「请输入商品详情，可插入图片」。
- **粘贴约束**：
  - 粘贴外部富文本时使用编辑器默认纯文本/简化粘贴策略，避免带入外部 CSS。
  - 不允许保存 base64 图片：保存前检测 `src="data:image/..."`，命中则提示「请使用工具栏上传图片后保存」，阻止提交。
- **小程序兼容**：输出标签限制为 `p / br / div / span / strong / b / em / i / u / s / h1-h4 / ul / ol / li / blockquote / a / img / hr`；不使用表格、视频、iframe（后端清洗层兜底，见 §6.5）。

### 5.2 图片 / 视频上传

| 场景 | 交互 | 写入值 |
| --- | --- | --- |
| 特色图 | antd `Upload`，选择后立即上传 | 表单存 `MediaFile.id`；展示用返回的 `absolute_url` |
| 富文本图片 | 编辑器工具栏「上传图片」，`MENU_CONF.uploadImage.customUpload` 调 `POST /api/content/media/` | 插入 `absolute_url` |
| 商品视频 | 上传按钮或手填 URL；上传走同一接口，`file_type=video` | 表单存 `absolute_url`（`video_url` 为 URLField，必须是绝对地址） |
| 商品图册 | 现有 `ProductImageList` 逻辑不变 | 不变 |

- 上传接口限制 10MB；超过提示改用「视频 URL」方式。
- 后端 `MediaFile` 本地存储时 `url` 为相对路径（`/media/...`），因此 `MediaFileSerializer` 增加只读字段 `absolute_url`（基于当前请求 host 生成），上传响应与管理端富文本均使用该字段。
- 视频字段 `video_url` 仍为 `URLField`，不做类型变更。

### 5.3 商品参数编辑

- 数据形态：`[{ "name": "保质期", "value": "12 个月" }]`。
- 编辑器：antd `Form.List` 表格，列：参数名 / 参数值 / 上移 / 下移 / 删除；底部「添加参数」。
- 从模板带入：下拉列出 `GET /api/products/params-templates/`；选择后把模板中的 `{name, required}` 转为 `{name, value: ""}` 追加，同名参数跳过，不覆盖已填值。
- 系统参数（只读来源，不进入 `params`，展示时自动合并）：
  - 产地 `origin`、生产厂家 `manufacturer`、批准文号 `approval_number`、批号 `batch_number`：在参数区内提供输入框（当前后台无入口）。
  - 重量 `weight`、尺寸 `dimensions`、计量单位 `uom_name`、起购数量 `min_order_quantity`：取基础信息已有字段。
- 限制：最多 30 条；参数名 ≤ 50 字且不能为空；参数值 ≤ 500 字。前端实时提示，后端强校验。

### 5.4 服务保障

- 控件：antd `Select mode="tags"`，提供预设项，允许自定义。
- 预设项：正品保证、快速配送、售后无忧、本地极速达、7 天无理由退换、支持货到付款、免费配送。
- 默认值（新建商品）：正品保证、快速配送、售后无忧。
- 限制：最多 8 个；单个 ≤ 20 字；去重、去首尾空格。
- 存量商品由数据迁移回填默认三项（见 §6.2）。

### 5.5 买家端商品参数表生成规则

按固定顺序合并，空值跳过：

1. 产地
2. 生产厂家
3. 批准文号
4. 批号
5. 重量（有值才显示，单位 kg）
6. 尺寸
7. 计量单位
8. 起购数量（> 1 才显示）
9. 自定义参数（按后台排序）

结果为空则整个「商品参数」区块不渲染。

### 5.6 空态与降级

| 场景 | 表现 |
| --- | --- |
| 无 `service_tags` | 隐藏服务保障行 |
| 无参数（系统 + 自定义均为空） | 隐藏商品参数区块 |
| 无 `content` 或清洗后为空 | 隐藏图文详情区块 |
| 无评价 | 显示「暂无评价」卡片（仅小程序/H5 已有入口时） |
| 无视频 | 不渲染视频块 |
| 接口新增字段缺失（旧缓存/旧接口） | 前端按可选字段处理，不报错 |

---

## 6. 后端设计

### 6.1 数据模型

`back/products/models.py` 的 `Product` 新增：

```python
params = models.JSONField('商品参数', default=list, blank=True,
                          help_text='[{name, value}]，最多 30 条')
service_tags = models.JSONField('服务保障', default=list, blank=True,
                                help_text='标签文本列表，最多 8 个')
```

### 6.2 迁移

新增 `back/products/migrations/0014_product_params_service_tags.py`：

1. `AddField` × 2。
2. `RunPython` 数据回填：将所有存量 `Product.service_tags` 为空列表的记录写为
   `["正品保证", "快速配送", "售后无忧"]`；反向迁移置空。
3. 迁移需在租户库执行（部署脚本已包含 `migrate_all_tenants`）。

### 6.3 序列化

`back/products/serializers.py`：

- `ProductSerializer` 增加字段：
  `video_url`、`share_image_url`、`origin`、`manufacturer`、`approval_number`、`batch_number`、`params`、`service_tags`。
- `content` 改为 `SerializerMethodField`，输出前执行「清洗 + 媒体地址绝对化」（见 §6.5）；无 request 上下文时只清洗不绝对化。
- 新增 `ProductListSerializer(ProductSerializer)`：`Meta.fields` 去掉 `content`、`params`，供列表接口使用。
- `ProductCreateSerializer` 的 `fields` 增加 `params`、`service_tags`，并在 `validate_*` 中做 §6.4 校验；`content` 在 `validate_content` 中清洗后再入库。

### 6.4 写入校验

| 字段 | 规则 | 失败响应 |
| --- | --- | --- |
| `params` | 必须是 list；每项为 `{name, value}`；`name` 去空格后非空、≤ 50 字；`value` ≤ 500 字；最多 30 条 | 400，错误信息指明第几条 |
| `service_tags` | 必须是字符串 list；去空格、去重；单项 ≤ 20 字；最多 8 个 | 400 |
| `content` | 清洗后长度 ≤ 200,000 字符（与旧数据截断口径一致）；拒绝含 base64 图片 | 400 |

### 6.5 HTML 清洗与媒体地址

新增 `back/products/content_safety.py`：

```python
sanitize_product_html(html: str, request=None) -> str
```

流程：

1. **白名单清洗（bleach）**
   - 允许标签：`p br div span strong b em i u s h1 h2 h3 h4 ul ol li blockquote a img hr`
   - 允许属性：全局 `style`；`a` 额外 `href title target rel`；`img` 额外 `src alt`
   - 允许协议：`http https mailto`（相对 `/media/...` 保留）
   - CSS 属性白名单：`text-align color background-color font-size font-weight line-height text-decoration margin margin-top margin-bottom padding max-width width`
   - 其余标签（`script iframe video table style` 等）剥离，保留其文本内容。
2. **链接加固**：`a[target="_blank"]` 自动补 `rel="noopener noreferrer"`。
3. **图片归一化**：移除 `img` 的 `width`/`height` 属性；确保样式含 `max-width:100%;height:auto`（缺失则追加）。
4. **媒体地址绝对化**（仅当传入 request）：
   把 `src="/media/..."`、`href="/media/..."` 改写为 `request.build_absolute_uri(...)`，兼容本地存储与旧数据；外链与 OSS 绝对地址不动。
5. 返回清洗后的 HTML。

说明：

- 在 **写入**（创建/更新）时清洗后入库；在 **读取** 详情时再次清洗（兜底旧数据），列表接口不返回 `content`。
- 上线后需验证 HTTPS 环境下绝对地址为 `https://`（nginx 已透传 `Host` 与 `X-Forwarded-Proto`，gunicorn 默认信任 127.0.0.1 的转发头）；若出现 `http://` 混用，再补 `SECURE_PROXY_SSL_HEADER`。
- 依赖：`back/requirements.txt` 新增 `bleach`（实现时锁定当前稳定版本）。

### 6.6 接口契约

#### GET `/api/products/{id}/`（公开，staff 可见未上架）

新增返回示例（只列增量）：

```json
{
  "video_url": "https://cdn.example.com/xx.mp4",
  "share_image_url": "",
  "origin": "广东",
  "manufacturer": "示例水厂",
  "approval_number": "",
  "batch_number": "",
  "params": [
    {"name": "保质期", "value": "12 个月"}
  ],
  "service_tags": ["正品保证", "快速配送", "售后无忧"],
  "content": "<p><img src=\"https://mall.example.com/media/...\" /></p>"
}
```

#### GET `/api/products/`（列表）

- 改用 `ProductListSerializer`，不再返回 `content`、`params`；其余字段不变。
- 影响核对：三端列表页均未使用 `content`；订单明细仍使用 `ProductSerializer`，行为不变。

#### POST `/api/products/create/`、PUT `/api/products/{id}/update/`

- 新增可写字段 `params`、`service_tags`；其余不变。
- 写入前按 §6.4 校验、按 §6.5 清洗。

#### GET `/api/products/params-templates/`（已有）

- 无改动；管理端「从模板带入」直接复用。

#### POST `/api/content/media/`

- 响应增加只读字段 `absolute_url`（`MediaFileSerializer` 增强）；原有 `id`、`url` 不变，兼容旧调用。

### 6.7 列表接口瘦身（随本功能一起做）

`back/products/views.py:83` 将 `ProductSerializer(products, many=True)` 改为
`ProductListSerializer(products, many=True)`。

理由：富文本详情会让单商品 `content` 显著变大，列表页返回全部详情会造成不必要的传输与渲染开销；已确认三端列表都不消费 `content`。

### 6.8 关联安全发现（不在本期范围，建议紧随其后立项）

`back/products/views.py` 的 `product_create` / `product_update` / `product_delete` / listing 写接口 / 商品图片写接口均未声明权限类，落到了全局默认 `IsAuthenticated`，即任意登录用户可调用。已确认这些写接口目前只被管理后台使用（`admin/src/services/api.ts:29-43`），Merchant 控制台走 `/merchant/*`。

建议另立工单为上述写接口补 `IsAdminUser`，并补越权测试。本期不改动，避免与功能改动混在一起。

---

## 7. 数据与兼容

1. **存量商品**：迁移回填默认 `service_tags`；`params` 为空。
2. **旧详情内容**：读取时经白名单清洗。旧内容中的表格/内联样式可能被简化，属预期降级；旧内容里的旧域名图片（`http/https`）保留可显示。
3. **旧系统详情未导入**：管理员需在新编辑器中重新录入；后续如补导旧库，另行评估。
4. **缓存**：本期不加缓存；读取时清洗带来的开销可接受，后续如出现热点再对 `content` 结果做租户级缓存。
5. **多租户**：字段随标准迁移下发到每个租户库。

---

## 8. 影响面分析

### 8.1 改动文件清单

| 端 | 文件 | 改动 |
| --- | --- | --- |
| 后端 | `back/products/models.py` | 新增 `params`、`service_tags` |
| 后端 | `back/products/migrations/0014_*.py` | 字段 + 回填 |
| 后端 | `back/products/content_safety.py`（新增） | 清洗、URL 绝对化、图片归一化 |
| 后端 | `back/products/serializers.py` | 字段、`ProductListSerializer`、校验、清洗接入 |
| 后端 | `back/products/views.py` | 列表换序列化器；详情传 request context |
| 后端 | `back/content/serializers.py` | `MediaFileSerializer` 增加 `absolute_url` |
| 后端 | `back/content/views.py` | 上传响应传 request context |
| 后端 | `back/requirements.txt` | 新增 `bleach` |
| 后端 | `back/products/tests_detail_content.py`（新增） | 单测 |
| 管理端 | `admin/src/components/management/ProductForm.tsx` | Tab 化、上传、参数、保障、保存条 |
| 管理端 | `admin/src/components/management/ProductDetail.tsx` | 增加商品详情预览 Tab |
| 管理端 | `admin/src/components/management/ProductList.tsx` | 增加「详情」入口 |
| 管理端 | `admin/src/components/management/product/RichTextEditor.tsx`（新增） | 编辑器封装 |
| 管理端 | `admin/src/components/management/product/ProductPreview.tsx`（新增） | 手机预览 |
| 管理端 | `admin/src/components/management/product/ParamsEditor.tsx`（新增） | 参数编辑 |
| 管理端 | `admin/src/services/api.ts` | 参数模板列表 API |
| H5 | `front/src/pages/ProductDetail.tsx` | 结构重排、保障/参数/评价/视频 |
| H5 | `front/src/api/product.ts` | 类型补字段 |
| H5 | `front/src/index.css` | 新样式 |
| 小程序 | `uniapp/src/pages/product/detail.vue` | 保障/参数/视频 |
| 小程序 | `uniapp/src/api/product.ts` | 类型补字段 |
| 小程序 | `uniapp/src/i18n/index.ts` | 新增文案键（走动态翻译，补默认中文） |

### 8.2 兼容性

- 接口只增字段，旧客户端不受影响。
- 列表接口移除 `content`/`params`：已核对 `front`、`uniapp`、`admin` 列表均不读取；如需保留兼容，可先灰度一个版本再加，但按现状可一次切换。
- 订单明细嵌套的 `ProductSerializer` 仍含 `content`，行为不变（无 request 时不做绝对化）。
- 数据库迁移为新增字段，可回滚（先删字段需回滚数据回填）。

### 8.3 风险

| 风险 | 等级 | 应对 |
| --- | --- | --- |
| 富文本 XSS | 高 | 写入/读取双清洗；禁止 script/iframe/事件属性 |
| 小程序 `rich-text` 标签/样式兼容 | 中 | 限制输出标签；图片宽度归一化；不输出表格/视频 |
| 旧内容清洗后样式丢失 | 低 | 预期降级，保留文本与图片 |
| 绝对地址在 HTTPS 下变 http | 中 | 上线后实测详情图片协议；必要时补代理 SSL 头配置 |
| 列表接口字段移除引发隐藏依赖 | 低 | 已核对三端；发布后回归列表与订单 |
| 编辑器上传被 10MB 限制 | 低 | 提示改用视频 URL；后续可调大或走 OSS 直传 |

---

## 9. 验收标准

### 9.1 管理端

1. 编辑页有「基础信息 / 商品详情 / 规格库存」三个 Tab，切换后已填内容不丢失。
2. 商品详情 Tab 可分屏编辑与预览，预览随编辑实时更新。
3. 工具栏上传图片成功插入正文，保存后刷新仍可显示。
4. 特色图可上传并回显，不再需要手填素材 ID。
5. 商品视频可上传或填 URL，详情页可播放。
6. 商品参数可增删、上移下移、从模板带入；超过 30 条或名称为空时保存被拦截并提示。
7. 服务保障可勾选预设项、可自定义，默认三项。
8. 保存失败（如标题为空）会自动切到对应 Tab。
9. 列表页有「详情」入口，只读页可看到商品详情预览。
10. 只读详情页展示服务保障与商品参数。

### 9.2 买家端

1. H5 与小程序详情页均展示：图集/视频、价格/标题/摘要、服务保障、规格、商品参数、图文详情、评价摘要。
2. 参数表顺序与 §5.5 一致，空值不显示空行。
3. 无服务保障/无参数/无详情时对应区块不出现，页面无空白占位。
4. 富文本图片在 H5 与小程序内不超出屏幕宽度。
5. 详情 HTML 含 `<script>`、`onerror`、`iframe` 时，页面不执行、不渲染危险元素。
6. 旧商品（迁移回填保障）打开详情页正常展示默认三项保障。

### 9.3 接口与安全

1. 详情接口返回 §6.6 中全部新增字段。
2. 列表接口不再返回 `content`、`params`。
3. 含 XSS payload 的 `content` 入库后，读取返回已清洗。
4. `/media/...` 图片在详情响应中为绝对地址，且协议与站点一致。
5. 上传接口响应包含 `absolute_url`。

---

## 10. 测试计划

### 10.1 后端自动化（`back/products/tests_detail_content.py`）

| 用例 | 断言 |
| --- | --- |
| `test_params_service_tags_roundtrip` | 创建/更新后详情接口原样返回（顺序保持） |
| `test_params_validation` | 缺 name、超 30 条、超长值 → 400 |
| `test_service_tags_validation` | 超 8 个、单条超 20 字 → 400；重复项去重 |
| `test_content_sanitize_on_write` | `script/iframe/onerror` 被移除，`p/img` 保留 |
| `test_content_sanitize_on_read_legacy` | 直接写库的脏 HTML 读取时被清洗 |
| `test_media_url_absolutized` | `src="/media/x.png"` 读取后为 `http(s)://host/media/x.png` |
| `test_img_style_normalized` | `img` 无 width/height，含 `max-width:100%` |
| `test_list_excludes_content_params` | 列表项无 `content`、`params`，详情有 |
| `test_detail_new_fields` | 视频/产地/厂家/批文/批号正常返回 |
| `test_base64_image_rejected` | `content` 含 `data:image` → 400 |
| `test_service_tags_backfilled` | 迁移后存量商品含默认三项（迁移测试或数据校验） |

运行方式：

```bash
cd back
python manage.py test products
```

### 10.2 三端手工验收

- 管理端：按 §9.1 逐项操作，覆盖新建、编辑、多规格、无规格。
- H5：正常商品、无内容商品、含视频商品、含 XSS payload 商品、超长图片商品。
- 小程序：真机/开发者工具验证 `rich-text` 图片宽度、视频播放、参数表换行。
- 回归：订单列表/详情（嵌套 ProductSerializer）、商品列表分页/筛选、优惠券入口。

---

## 11. 实施步骤

| 阶段 | 内容 | 产出 |
| --- | --- | --- |
| 1 | 后端模型、迁移、清洗模块、序列化与单测 | 接口可用，测试通过 |
| 2 | 管理端编辑器/预览/参数/保障/上传、Tab 重组 | 后台可录入富文本详情 |
| 3 | 管理端只读页与列表入口 | 详情可访问 |
| 4 | H5 详情页重排 | H5 验收通过 |
| 5 | 小程序详情页增量 | 小程序验收通过 |
| 6 | 回归测试、文档与 `progress.md` 记录 | 可发布 |

提交拆分建议：阶段 1 一个 commit；阶段 2–3 一个 commit；阶段 4 一个；阶段 5 一个；回归修复单独提交。

---

## 12. 风险与回滚

- 后端迁移只增字段，回滚删除字段即可；回填数据在回滚时置空。
- 前端改动均为页面级，可通过回滚对应端产物恢复。
- 富文本清洗策略若误伤旧内容，可先放宽 CSS 白名单而不改数据结构。
- 列表接口瘦身如遇未知消费方，可恢复 `content` 并另加 `?fields=full` 参数（本期不预留）。

---

## 13. 待确认与后续

### 13.1 已定稿

- 三 Tab 结构、商品参数新字段、服务保障默认三项、四个业务 Tab 不吸收、富文本不放视频、小程序不引新组件。

### 13.2 后续观察项

1. 旧系统图文详情是否补导（需旧库只读普查后定）。
2. 详情页「推荐商品」模块是否立项。
3. H5 评价列表页与收藏按钮修复是否并入下一批。
4. `product_*` 写接口权限加固（§6.8）单独立项。
5. 若详情内容成为热点，增加租户级缓存或清洗结果落库。