# mall — 多租户 SaaS 商城 + ERP

一套「商城 + 进销存 + 财务」合一的多租户 SaaS：租户平面跑业务（商品、订单、采购、生产、库存、总账、结算），控制平面跑平台（租户、域名、模块开关、订阅、插件）。业务口径按 Compiere 3.02 逐项复刻，架构决策以 `back/docs/SAAS_ARCHITECTURE_BASELINE.md` 为准（D1–D31，当前 v11）。

线上测试环境：<https://dev-mall.top66.net>（`push dev` 即自动部署，见下文「部署」）。

## 一、目录结构

```
mall/
├── back/      Django 后端（47 个一方 app + django_project/ + docs/ + tests/）
│   ├── docs/       全部项目文档（架构基线、Compiere 复刻口径、各阶段报告）
│   │   └── test/   测试文档与测试案例；demo/ 子目录是演示数据包与缺陷台账
│   └── .venv/      本地虚拟环境（Python 3.14，不入库）
├── front/     H5 商城前端（买家侧，Vite + React，dev 端口 3301，路由前缀 /h5）
├── admin/     管理后台（租户侧 + 平台控制台，Vite + React + antd，dev 端口 3300）
├── uniapp/    微信小程序（uni-app Vue3 + TS，H5 dev 端口 3302）
├── scripts/   本地一键启动 dev.sh、dev 机部署 deploy_dev.sh、数据搬迁脚本
├── docker-compose.yml            本地全套编排（postgres/redis/backend/worker/beat/三端）
└── docker-compose.dev-server.yml dev 测试服务器编排（端口全绑 127.0.0.1）
```

分册说明见 [back/README.md](back/README.md)、[admin/README.md](admin/README.md)、[front/README.md](front/README.md)、[uniapp/README.md](uniapp/README.md)。

## 二、技术栈

后端 Django 6.1.1 + DRF 3.18 + Celery 5.7，数据库 PostgreSQL 16（本地开发可退回 SQLite 双文件库），缓存/队列 Redis 7，部署 gunicorn + nginx。前端三端统一 Vite 5 + TypeScript；`admin`/`front` 为 React 18 + antd（`front` 另用 antd-mobile），`uniapp` 为 Vue 3 + uni-app。外部依赖（微信支付、微信小程序登录、阿里云短信）通过 `service_plugins` 插件层接入，并可用 `MOCK_EXTERNAL_SERVICES` 一键切到确定性 mock。

## 三、本地跑起来

```bash
cd mall/back
python3.14 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # 本地没有 PG/Redis 时，按注释保留 DB_ENGINE=sqlite3
python manage.py migrate
python manage.py migrate --database=control
python manage.py migrate_all_tenants
python manage.py create_platform_admin   # 平台超管（控制平面）
python manage.py runserver 8020
```

另开三个终端分别起三端：

```bash
cd admin  && npm install && npm run dev   # http://127.0.0.1:3300
cd front  && npm install && npm run dev   # http://127.0.0.1:3301/h5
cd uniapp && npm install && npm run dev:h5  # http://127.0.0.1:3302
```

或者一把梭：`bash scripts/dev.sh`（迁移双库 + 拉起后端 8020 / 后台 3300 / H5 3301）；需要容器版就 `docker compose up -d`（业务容器在 `apps` profile 里，需 `docker compose --profile apps up -d`）。

本地测试账号与口令只放在本机 `~/Documents/mall-本地测试账号与端口用途.md`，**任何口令都不写进仓库**。

## 四、测试

```bash
cd back
# CI 用的显式标签集（不含 workflow 遗留陈旧用例）
python manage.py test products cart orders tools settlement express brand articles \
  content roles api_management data_visualization merchants social batch users \
  marketing reviews authentication audit warehouse core finance console tenants \
  partners purchase production listings accounting common_doc scheduling pricing \
  procurement sales project
python -m pytest            # 冒烟
```

`manage.py test --parallel` 在 Python 3.14 上会撞 `TypeError: cannot pickle 'traceback' object`，请串行跑或按标签分批。

线上侧的测试资产在 [back/docs/test/](back/docs/test/)：本轮 dev 全量走查的缺陷台账、演示链路、接口快照、页面截图和重放脚本集中在 [back/docs/test/demo/](back/docs/test/demo/)，测试报告、63 条测试用例与测试账号速查（不含口令）见 [back/docs/test/dev_mall_202611/](back/docs/test/dev_mall_202611/)。

## 五、部署（dev 测试服务器）

长期约定：**push 到 `dev` 分支 = 自动部署到 47.89.177.195 的 <https://dev-mall.top66.net>**。链路是 `.github/workflows/deploy-dev.yml` SSH 到服务器执行 `scripts/deploy_dev.sh`（拉代码并按本次提交重跑新脚本 → 同步 `.env` 关键开关 → 构建后端镜像 → **后端运行态先行**：`compose up -d` + 双平面迁移 + `migrate_all_tenants` + collectstatic + 重启 worker/beat → 串行构建三端前端并限内存 → 装 nginx vhost → 三端探活 → **断言线上 admin 入口 JS 就是本次产物**）。后端运行态刻意排在三次前端构建之前，前端一旦没构建成也不会把迁移和静态一起拖回旧版。

> ⚠️ `deploy_dev.sh` 内部会 `git reset --hard`，而 bash 是边读边执行、git 换文件走 unlink+create，所以**当次跑的仍是上一次部署留下的旧脚本**，部署侧改动会晚一个 commit 生效。脚本里已加「按本次提交重新 exec 一次」的自愈逻辑来消除这个滞后（日志首行会打印「本轮执行的是 \<SHA\> 版部署脚本」）。
> ⚠️ 更大的坑：**HTTP 200 只说明站点活着，不说明跑的是本次提交**——nginx 直出的就是 `$BASE/admin` 里遗留的上一版 dist，探活永远是绿的（实测 2026-11-17 的 `1903287` 那一轮，asset 哈希连续 7 轮 12 分钟不变）。脚本末尾的产物一致性断言就是这条的防线：取本次 `index.html` 里的入口 JS 与实际请求到的线上入口 JS 比对，不一致直接 `exit 1`，宁可乐天也不静默喂旧包。
> ⚠️ 该链路的单点不在脚本而在 **SSH 本身**：`4c5ffef` 那轮两次 deploy job 都停在「执行部署脚本」这一步、exit **255**（`kex_exchange_identification: read: Connection reset by peer`），远端命令从未执行过——共享机被公网爆破把 sshd 未认证连接槽打满，把我们的 runner 一起挤掉了。已在 workflow 里改成**只对 255 退避重试**（其他退出码是脚本自身失败，不重试）。详见 [BUG_LOG 的 BUG-015](back/docs/test/demo/BUG_LOG.md)。

该机器是**共享生产机**，红线：只动 `mall-dev-*` 容器与自己的 nginx vhost，端口全绑 127.0.0.1；不碰其他站点、不重启整机；演示与走查期间**不做租户生命周期操作（停用/归档）、不切模块开关**，平台控制台只做只读展示；**不要用 `curl -H "Host: xxx.localhost"` 这类伪造 Host 头去打 `dev-mall.top66.net` 切租户**——那些 host 不在本机的 nginx vhost 里，请求会落到同一台机器上的别人的站点（实测拿到对方应用的 500 错误页）。

## 六、文档索引

架构与口径：[SAAS_ARCHITECTURE_BASELINE.md](back/docs/SAAS_ARCHITECTURE_BASELINE.md)（决策 D1–D31）、[COMPIERE_PARITY_SPEC.md](back/docs/COMPIERE_PARITY_SPEC.md)（Compiere 复刻清单）、[progress.md](back/docs/progress.md)（多人协作进度，含目录规范）。

测试与演示：[TEST_REPORT.md](back/docs/test/dev_mall_202611/TEST_REPORT.md)（本轮整站测试报告）、[TEST_CASES.md](back/docs/test/dev_mall_202611/TEST_CASES.md)（63 条用例，含逐缺陷回归集）、[TEST_ACCOUNTS.md](back/docs/test/dev_mall_202611/TEST_ACCOUNTS.md)（账号速查，不含口令）、[BUG_LOG.md](back/docs/test/demo/BUG_LOG.md)（缺陷台账）、[DEMO.md](back/docs/test/demo/DEMO.md)（八条演示链路 + 重放命令）、[接口快照](back/docs/test/demo/api/)、[页面截图](back/docs/test/demo/screenshots/)。

## 七、协作约定

目录规范固定：`back/` 后端、`front/` H5 商城、`admin/` 管理后台、`uniapp/` 小程序；**文档一律进 `back/docs/`，测试文档与用例进 `back/docs/test/`**。每完成一个工作项在 `back/docs/progress.md` 补日期、内容、commit 哈希。口令、密钥、Deploy Key 只进 `.env` 与 GitHub Secrets，不入库。提交前逐文件核对 `git status`，只提交自己的改动，不把他人未完成的 WIP 混进同一个 commit。
