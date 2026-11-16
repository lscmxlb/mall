# admin/ — 管理后台（租户侧 + 平台控制台）

Vite + React 18 + TypeScript + antd 单页应用，同一份代码挂两套路由：`/admin/**` 是租户后台，`/admin/platform/**` 是平台控制台（走控制平面接口）。

## 一、运行与构建

```bash
npm install
npm run dev        # http://127.0.0.1:3300
npm run build      # tsc && vite build
npx vite build     # 只打包，跳过类型检查（CI 与 dev 部署用的就是这条）
npm run preview
```

`npm run build` 里的 `tsc` 会撞仓库既有的约 610 项历史类型错误；部署脚本 `scripts/deploy_dev.sh` 因此只跑 `npx vite build`，类型检查另案处理，改前端时不要新增 tsc 错误数。

子路径部署靠环境变量：`VITE_BASE=/admin/ npx vite build`（dev 测试服务器就落在 `/admin/`），路由的 basename 由 `withBase()` 同步补上，别写死。后端地址不需要配：`server.proxy` 把 `/api`、`/console`、`/media` 反代到 `API_PROXY_TARGET`（默认 `http://127.0.0.1:8020`，docker compose 里是 `back`）。

## 二、接口调用约定（踩坑点）

`src/services/apiClient.ts` 里 `API_BASE_URL = '/api'`，`request()` 会拼成 `/api${url}`。所以 **`src/services/api.ts` 的 567 个调用点一律写不带 `/api` 的路径**，例如 `apiClient.get('/display/admin/navigation/')`；写成 `'/api/display/...'` 就会请求 `/api/api/...` 得到 404（本轮 BUG-005 清掉了 49 处这种写法）。

只有直接用 `fetch`/`XMLHttpRequest` 绕过 apiClient 的地方才写全路径，例如 `src/utils/sessionManager.ts` 的 `/api/auth/check-session/`、`src/components/ImageUpload.tsx` 的 `/api/content/media/`、`PosCheckout.tsx` 的小票下载。看到 `/api/` 开头的字面量先确认它走的是哪条通道。

第二个坑：`apiClient.request()` resolve 的是 `{ data, status }` 包装体，**不是 payload**。所以视图里取数要写 `res.data?.results` / `res.data?.count`，直接 `res.results` 恒为 `undefined` → 表格整页 No data（本轮 BUG-010 修掉 16 个这样的离群视图）。全站正确约定是 291 处 `res.data.*`，新增视图请照它写。

## 三、认证

登录 `POST /api/auth/login/` 会下发 HttpOnly `sessionid`（3600 s）与 `csrftoken`，响应体另给 `session_key` 和 DRF `token`。后台 SPA 只靠 `withCredentials` 的 session cookie 认证，不手动带头。平台控制台走 `/console/api/**`，登录页是 `/platform/login`，账号是控制平面的 `platform_admin`（与租户 `admin` 是两套身份，platform_admin 的会话进不了租户页面）。

菜单与权限来自 `/api/roles/menus/mine/`，路由守卫按权限键渲染；只有 `merchant:*` 权限的主理人会被重定向到入驻商工作台，不进平台看板。

## 四、目录

`src/views/` 39 个业务目录（订单、采购、生产、库存、财务、结算、渠道、平台控制台等），`src/router/index.tsx` 是唯一路由表（租户布局与 `/platform` 布局各自挂了 `{ path: '*' }` 兜底页 `views/NotFound.tsx`，未注册路径不再吐 React Router 原始报错），`src/services/api.ts` 是接口清单，`src/platform/` 是控制台子应用，`src/i18n/` 走 react-i18next。

## 五、测试

`src/services/__tests__/` 有 vitest 用例，`npm run test` 系列见 `package.json`；页面级验证目前主要靠 dev 环境实跑，工具与截图见 [../back/docs/test/demo/](../back/docs/test/demo/)。
