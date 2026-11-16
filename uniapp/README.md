# uniapp/ — 微信小程序（uni-app，同时出 H5）

Vue 3 + TypeScript + Vite 的 uni-app 独立工程，一份代码出两个端：`mp-weixin`（微信小程序）和 H5。dev 测试服务器上的 H5 版落在 <https://dev-mall.top66.net/uni/>。

## 一、脚本

```bash
npm install
npm run dev:h5              # http://127.0.0.1:3302，本机开发用 manifest 默认 base "/"
npm run dev:mp-weixin       # 产物 dist/dev/mp-weixin，微信开发者工具导入
npm run build:h5            # H5 生产构建（manifest 默认 base）
npm run build:h5:base       # 子路径构建：VITE_BASE=/uni/ VITE_API_BASE_URL=https://<域名> npm run build:h5:base
npm run build:mp-weixin     # 小程序默认构建
npm run build:mp-weixin:tenant  # 租户小程序：WX_APPID=<租户AppID> VITE_API_BASE_URL=https://<租户域名> npm run build:mp-weixin:tenant
npm run type-check          # vue-tsc --noEmit
```

两个 `:base` / `:tenant` 脚本（`scripts/build-*.mjs`）会**临时改写 `src/manifest.json`** 注入 `h5.router.base` 或 `mp-weixin.appid`，构建结束后还原；所以构建中途别并发跑另一份、也别在构建期间提交 manifest。dev 部署脚本用的就是 `npm run build:h5:base` 配 `VITE_BASE=/uni/`。

## 二、接口基址

`src/api/client.ts` 读 `import.meta.env.VITE_API_BASE_URL`（去掉尾斜杠后拼在调用路径前）。本机开发留空走同源，由 `vite.config.ts` 的 dev server 提供；小程序端必须填 https 域名（微信要求合法域名），多租户各自填自己的租户域名。和 `admin/` 一样，调用点本身已带 `/api/`，`API_BASE_URL` 只放域名。

## 三、目录

`src/pages/` 9 个页面（首页、分类、商品列表/详情、购物车、下单、订单、个人中心、地址），路由清单在 `src/pages.json`；`src/api/` 按域封装（auth/product/cart/order/address/appnav）；`src/store/` 状态；`src/i18n/` 多语言；`src/manifest.json` 是 appid、权限、H5 base 的唯一配置入口。

## 四、验证

dev 环境的 uniapp H5 冒烟截图（`12-uni_*.png`）与取图命令见 [../back/docs/test/demo/](../back/docs/test/demo/)：`shoot_pages.py --no-login --basename "" --window 390,844 /uni/pages/index/index ...`。
