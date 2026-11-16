# front/ — H5 商城（买家侧）

Vite + React 18 + antd / antd-mobile 的买家端单页应用，路由前缀 `/h5`（DIY 活动页另挂 `/diy`）。dev 测试服务器上落在 <https://dev-mall.top66.net/h5/>。

## 一、运行与构建

```bash
npm install
npm run dev        # http://127.0.0.1:3301/h5
npm run build      # tsc && vite build
npm run preview
```

`vite.config.ts` 里 `h5FallbackPlugin` 把 `/h5/*`、`/diy/*` 这些不含 `.` 的请求重写回 `index.html`，否则子路径 SPA 刷新即 404。后端反代同 admin：`/api`、`/media` → `API_PROXY_TARGET`（默认 `http://127.0.0.1:8020`，compose 里是 `back`）。

## 二、接口调用约定

`src/api/client.ts` 的 `API_BASE = ''`，也就是**不自动加前缀**：调用点要写全路径 `/api/...`。这一点和 `admin/` 正好相反（admin 的 apiClient 会自动拼 `/api`），两端代码互相抄的时候最容易踩。

买家端认证走 session cookie（`withCredentials`），登录账号是租户平面的用户；微信 H5 内还依赖 `authentication` 的公众号 / 小程序登录通道，本地联调可用 `MOCK_EXTERNAL_SERVICES=true` 拿确定性 mock openid。

## 三、目录

`src/pages/` 首页、分类、商品详情、购物车、下单、订单、售后、优惠券、个人中心；`src/api/` 按域拆分的接口封装；`src/components/` 复用组件；`src/i18n/` 多语言；`src/hooks/` 通用 hooks。

## 四、验证

dev 环境的买家端冒烟截图（`11-*.png`、`12-*.png`）与整页导航脚本见 [../back/docs/test/demo/](../back/docs/test/demo/)，`shoot_pages.py --basename /h5 --no-login` 可以直接取公开页。
