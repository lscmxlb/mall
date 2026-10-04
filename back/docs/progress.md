# 开发进度（progress.md）

> 多人协作文档：所有开发内容与进度记录于此，每完成一个工作项请补充日期、内容、commit 哈希。
> 产品与架构决策以 `back/docs/SAAS_ARCHITECTURE_BASELINE.md`（当前 v2，决策 D1–D11）为准，本文档不重复决策内容，只引用编号。
> 目录规范：`back/`=后端、`front/`=H5 商城前端、`admin/`=管理后台；文档一律放 `back/docs/`，测试文档与测试案例放 `back/docs/test/`。

---

## 1. 项目结构与本地运行

```
mall/
├── back/    Django 后端（manage.py、django_project/、35 个 app、测试脚本）
│   ├── docs/      全部文档（含 frontend/ 子目录存前端历史文档）
│   │   └── test/  测试文档与测试案例
│   └── tests/     集成测试代码
├── front/   H5 商城前端（独立 Vite 工程，dev 端口 3301，路由前缀 /h5）
└── admin/   管理后台（独立 Vite 工程，dev 端口 3300）
```

本地运行（macOS 已验证）：

```bash
cd back && .venv/bin/python manage.py migrate && .venv/bin/python manage.py runserver 8020
cd admin && npm install && npm run dev   # http://127.0.0.1:3300
cd front && npm install && npm run dev   # http://127.0.0.1:3301/h5
```

- 后端依赖：`back/requirements.txt`（已补全，pip install 后 `manage.py check` 通过）
- 本地超级管理员：admin / admin123456（仅本地 db.sqlite3，不入库）
- Redis 可选：不启动仅缓存降级，不影响运行
- 前端 /api 请求代理到 127.0.0.1:8020

## 2. 已完成工作

### 2026-10-04
- **仓库结构整理**（777 个文件 git mv，保留历史）：
  - Django 后端与测试脚本移入 `back/`；
  - 文档归集：`back/docs/` 54 个、`back/docs/test/` 24 个（原根目录 66 个 .md、frontend/*.md、docs/、tests/ 内测试文档）；
  - 原 `frontend/` 拆分：管理后台独立为 `admin/` Vite 工程（端口 3300），H5 客户端独立为 `front/`（端口 3301），两者零互相引用；
  - `.gitignore` 补充 `.venv/`。
  - commit：`fe56a93`、`b45faab`
- **构建验证**：Django check 0 issues；admin/front `vite build` 均通过。
  - 遗留：`tsc` 类型错误 admin 约 800 行、front 45 行（未使用变量、ApiResponse 类型不全等历史问题），与整理无关，未修。

### 2026-10-05
- **依赖补全**：`back/requirements.txt` 增加 Django==6.1.1、djangorestframework、django-cors-headers、redis、psutil（运行时）、pytest、selenium（测试）。commit：`66cc371`
- **本地全链路验证**：migrate 成功；三服务启动；浏览器实测 H5 首页渲染、管理后台登录（admin）与仪表盘加载正常。
- **产品架构决策 D1–D11 拍板**（详见基线文档）：SaaS 双平面、每租户独立库、物料主数据+渠道 listing、外部服务插件层、主域名年费、模块默认全开、会计初始化、渠道多表等。
- **架构基线文档**：v1 commit `2f4a292`；v2（+D10 会计初始化、+D11 渠道多表）commit `1652c75`；v3（+D12–D16：超管后台位置/菜单后端驱动/数据权限/自媒体三平台/门店订单）见本次 commit。
- **协作机制**：创建 progress.md；git 凭证迁入 macOS 钥匙串，remote 改纯 https（移除明文 token）。
- **A/C/D 组取向拍板**：平台超管后台=admin 内独立路由组；菜单后端驱动；数据权限=部门树+三档；自媒体=抖音/视频号/小红书全做；线下=门店订单无 POS；工程约定见 §5。

## 3. 当前状态（2026-10-05）

- 代码库：结构整理完毕，本地可运行，远程 main 同步。
- 架构：基线 v2 生效，Phase 0 开工无悬空前提。
- 已知遗留：
  - admin/front 的 tsc 历史类型错误（不阻塞 vite build，建议专项清理）；
  - `back/setup-django.sh` 为旧结构遗留脚本（引用 django-env/mysite），待重写或删除；
  - 商城侧 merchants/抽佣代码冻结（D8：自营跑通后重定义为租户内可选入驻模式）。
- 挂起决策：多品牌独立主域名计费（归入后期模块租赁）；税率商品级覆盖粒度（Phase 2 财务开工时定）。

## 4. 阶段计划与进度

| Phase | 内容 | 状态 |
|-------|------|------|
| 0 | 控制平面：tenants/domains/subscriptions/模块注册表 + 域名路由中间件 + 租户迁移编排器 + 会计初始化向导骨架；现有库转为租户 #1 | 未开始 |
| 1 | SKU 粒度落地（物料主数据 material_type）+ 库存流水账 StockMovement + 订单 channel 化 | 未开始 |
| 2 | 采购模块：供应商往来单位、采购单、应付；税率商品级覆盖粒度在此定 | 未开始 |
| 3 | 生产模块：BOM、生产单、成本归集（计价方法读租户会计配置） | 未开始 |
| 4 | 渠道扩展：租户内入驻模式（D8）、自媒体渠道、多渠道库存分配 | 未开始 |
| 并行 | 外部服务插件层：阿里云短信/OSS、微信支付（服务商子商户）、银盛支付、大鸿签电子签 | 未开始 |

## 5. 协作约定

- **进度记录**：完成工作项后在 §2 追加（日期+内容+commit），并更新 §3/§4 状态；progress.md 与代码同一 commit 提交。
- **文档位置**：新文档进 `back/docs/`，测试文档进 `back/docs/test/`；架构决策变更需升基线文档版本号并在 §2 记录。
- **平面归属**：新增模型先判断属于控制平面还是租户平面（基线 §9 映射表），租户平面模型禁止写跨租户查询。
- **前端**：admin 与 front 为独立工程，禁止跨工程 import；公共能力各自实现或后续抽包。
- **分支**：多人加入后 feature 分支 + PR（已定）；CI 用 GitHub Actions：push/PR 跑 back 的 `manage.py check` + pytest 冒烟、admin/front 的 `vite build`（tsc 历史错误暂只警告不阻塞，专项清理另立任务）。
- **部署**：生产部署拓扑（多库托管、泛域名 DNS、SSL 自动化、迁移编排器运维）上线前讨论；凭证一律环境变量/.env（gitignore），租户级密钥入库加密。

## 6. 变更记录

- 2026-10-05：创建 progress.md，回填 2026-10-04/05 全部已完成内容与 Phase 计划。
- 2026-10-05：更新 A/C/D 组拍板（D12–D16）、基线 v3、CI/分支/部署约定、凭证钥匙串化。
