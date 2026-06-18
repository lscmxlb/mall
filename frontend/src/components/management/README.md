# 管理组件说明

## 目录结构
```
src/components/management/
├── ArticleList.tsx       # 文章列表
├── ArticleForm.tsx       # 文章表单（创建/编辑）
├── ArticleDetail.tsx     # 文章详情
├── ProductList.tsx       # 产品列表
├── ProductForm.tsx       # 产品表单（创建/编辑）
├── ProductDetail.tsx     # 产品详情
├── OrderList.tsx         # 订单列表
├── OrderForm.tsx         # 订单表单（创建/编辑）
└── OrderDetail.tsx       # 订单详情
```

## 功能特性

### 文章管理
- 列表展示：标题、分类、状态、发布时间等
- 搜索过滤：按标题、状态、时间范围搜索
- CRUD操作：创建、编辑、删除文章
- 详细查看：文章内容、摘要、图片等

### 产品管理
- 列表展示：标题、SKU、价格、库存、状态等
- 搜索过滤：按标题、SKU、状态、价格范围搜索
- CRUD操作：创建、编辑、删除产品
- 详细查看：产品详情、图片、规格等

### 订单管理
- 列表展示：订单号、用户、状态、金额等
- 搜索过滤：按订单号、用户、状态、金额范围搜索
- 查看操作：查看订单详情、订单项、操作日志
- 编辑功能：修改订单信息

## 技术栈
- React + TypeScript
- Ant Design 组件库
- React Router v6
- Axios HTTP客户端
- Vite 构建工具

## API集成
所有组件通过 `src/services/api.ts` 中的 `articleApi`, `productApi`, `orderApi` 进行数据交互。