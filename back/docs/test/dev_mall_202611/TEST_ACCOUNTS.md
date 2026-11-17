# mall 测试账号速查（dev 线上 + 本机）

> 用途：自己上手测或演示时先照这张表找账号，不用翻台账和手册。
> **本文件不含任何口令。** 口令只放本机仓库外文件 `~/Documents/mall-dev线上测试账号口令-20261117.md`（同名文档，含逐条实测记录；上一版：`~/Documents/mall-本地测试账号与端口用途.md`，以本地 sqlite 为主）。
> 关联：缺陷台账 [`../demo/BUG_LOG.md`](../demo/BUG_LOG.md) ｜ 测试报告 [TEST_REPORT.md](./TEST_REPORT.md) ｜ 用例 [TEST_CASES.md](./TEST_CASES.md) ｜ 演示手册 [`../demo/DEMO.md`](../demo/DEMO.md)

## 一、dev 线上（https://dev-mall.top66.net）

| 端 / 入口 | 账号 | 身份 | 口令 |
| --- | --- | --- | --- |
| 管理后台（租户侧）`/admin/` | `admin` | 本地开发租户（tenant #1）超管，全模块 | 见本机文件 |
| 平台控制台 `/admin/platform/login` | `platform_admin` | 平台超管（租户 / 域名 / 模块 / 插件 / 订阅） | 见本机文件 |
| H5 商城 `/h5/`、小程序端 `/uni/` | `buyer_test` | 买家，名下有种子订单 | 见本机文件 |
| 管理后台 → 入驻商工作台 | `star_boss` | 星耀优选主理人，登录后自动进驻商视图 | 见本机文件 |
| 管理后台 → 入驻商工作台 | `cloud_boss` | 云集食品主理人 | 见本机文件 |
| 权限回归 | `rbac_probe` / `rbac_boss` / `p1_4_tester` | 遗留测试账号（已重置） | 见本机文件 |

2026-11-17 复测这 7 个账号逐个跑过登录并拿到 token，全部可用。`GET /api/users/?page_size=50`（`admin` Token）返回 7 条、全部 `is_active=True`，即 dev 租户 #1 的账号全集，没有隐藏账号。

注意平台控制台的登录端点是 `/console/api/auth/login/`，与租户侧 `/api/auth/login/` 不是同一个。

## 二、跨租户账号：dev 公网域名上不可用

`demo_probe`（`demo.localhost`）、`acme_admin`（`acme.localhost`）、`globex_admin`（`globex.localhost`）这三个账号属于另外三个租户。dev 的 DomainBinding 只有 5 条：`localhost`、`127.0.0.1`、`demo.localhost`、`acme.localhost`、`globex.localhost`（控制台只读查得），而 **`dev-mall.top66.net` 本身不在绑定表内**，走「本地开发租户」兜底。所以这三个账号只能在**本机**（hosts 解析 + `http://demo.localhost:3300` 这类地址）测。

⚠️ **红线：不要对 `dev-mall.top66.net` 伪造 `Host` 头来切租户。** 实测 `curl -H "Host: demo.localhost" .../api/auth/login/` 进不了 mall 应用，而是落到同一台共享生产机（47.89.177.195）上的另一个站点，返回它的 PHP 错误页（`系统发生错误` / `[0] No route to host`，HTTP 500、69 KB）。三个域名都如此。这既拿不到 mall 的数据，又在戳别人的应用，属共享机不可触碰清单；2026-11-17 试过一轮即停手。多租户路由要在本机或用 DomainBinding 里真实存在的 host 验证；`TenantRoutingMiddleware` 的 host→DomainBinding 逻辑见 [`../../../README.md`](../../../README.md)。

## 三、本机环境（sqlite）

| 端口 | 服务 | 地址 |
| --- | --- | --- |
| 8020 | Django 后端 API（租户库 `db.sqlite3` + 控制库 `db_control.sqlite3`，`--noreload`，改后端代码要重启） | `http://127.0.0.1:8020` |
| 3300 | 管理后台（全模块）+ 平台控制台 | `http://127.0.0.1:3300` ／ `/platform/login` |
| 3301 | H5 商城（front） | `http://127.0.0.1:3301/h5` |
| 3302 | 小程序 H5 端（uniapp，不在 `dev.sh` 内，需单独 `cd uniapp && npm run dev:h5`） | `http://127.0.0.1:3302` |

账号名与第一节完全一致；第二节的三个跨租户账号在本机可用。启停与改密方式见本机账号文件第四、五节。

## 四、脚本取 Token（口令从本机文件代入）

```bash
BASE=https://dev-mall.top66.net
export SMOKE_PASS='<从本机账号文件取，勿写进仓库/命令历史>'
TOKEN=$(curl -s -X POST $BASE/api/auth/login/ -H 'Content-Type: application/json' \
  -d "{\"username\":\"admin\",\"password\":\"$SMOKE_PASS\"}" \
  | sed -n 's/.*"token": "\([^"]*\)".*/\1/p')
curl -s "$BASE/api/accounting/ledger/lines/?limit=1000" -H "Authorization: Token $TOKEN" | head -c 300
```

- 浏览器内靠 `sessionid` cookie 认证，SPA 自己不带 `Authorization` 头；curl / 回归脚本用 `Authorization: Token` 即可。中间件 `api_permissions.py:_authenticate_request` 支持 `Authorization: Token` / `sessionid` / `X-Session-Key` 三路。
- 唯一例外：`/api/auth/status/` 只认 session cookie，带 Token 返回 401，属预期不是缺陷。

## 五、一条容易判反的口径

**判断 dev 的 `DEBUG` 有没有关，必须带认证。** 未登录请求任意 `/api/xxx/`（包括不存在的路径）会被权限中间件先拦成 61 字节的 `{"error":"Authentication required","code":"auth_required"}`，永远走不到 Django 调试页；本轮就差点因此把「BUG-007 已闭合」记错。正确的判据是带 Token 请求一个不存在的路径——2026-11-17 实测返回 24,601 字节的 Django 技术 404 页、正文含 `DEBUG = True`，即仍未闭合（详见台账 BUG-007 / BUG-014）。
