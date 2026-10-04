# 开发日志

## 2026-05-21

### 1. 修复 Sidebar.tsx 图标缺失
- `@ant-design/icons` 没有 `StoreOutlined`，替换为 `AppstoreOutlined`
- 文件：`frontend/src/components/layout/Sidebar.tsx`

### 2. 修复 SecurityContext 空引用
- `SECURITY_CONFIG` 缺少 `csp` 和 `xssProtection` 属性
- 使用可选链 `?.` 做了安全访问
- 文件：`frontend/src/contexts/SecurityContext.tsx`

### 3. 修复 Dashboard 数据格式不匹配
- API 返回对象而非数组，`orderTrend.map` 报错
- 使用 `Array.isArray` 做了严格校验
- 文件：`frontend/src/views/Dashboard.tsx`

### 4. 添加前端路由守卫（PrivateRoute）
- 创建 `frontend/src/components/routes/PrivateRoute.tsx`
- 通过 `/api/auth/status/` 验证登录态，未登录跳转 `/login`

### 5. 创建后端认证 API（authentication app）
- 新建 `authentication/` Django 应用，提供 `/api/auth/login/`、`/api/auth/logout/`、`/api/auth/user/`、`/api/auth/status/` 等端点
- 注册到 `INSTALLED_APPS` 和 `urls.py`
- 登录端点使用 `@csrf_exempt`（API 登录无 CSRF cookie）

### 6. 修复全局认证中间件拦截登录请求
- `GlobalAPIPermissionMiddleware` 拦截了所有 `/api/` 请求包括未登录时的登录请求
- 添加 `_is_public_endpoint()` 白名单，放行登录和状态检查端点
- 文件：`django_project/middleware/api_permissions.py`

### 7. 修复 venv 崩溃
- 旧 venv 链接 `libcrypto.so.1.1` 但系统只有 `libcrypto.so.3`
- 重新创建 venv，安装 Django、DRF、redis、celery

### 8. 统一 API 客户端响应格式
- `apiClient` 返回 `{ data, status }` 格式，兼容各组件期望
- 移除拦截器中的 `window.location.href` 跳转，改为只抛异常
- 文件：`frontend/src/services/apiClient.ts`

### 9. 修复登录页跳转冲突
- 登录成功后用 `useRef` 防止重复跳转
- 移除登录页自动检测已登录状态的逻辑（由 PrivateRoute 单方面负责）
- 文件：`frontend/src/views/Login.tsx`

### 10. 修复空权限数组导致菜单消失
- `hasPermission()` 对空数组返回 `false`，所有菜单被过滤
- 空数组表示无限制，放行所有菜单
- 文件：`frontend/src/utils/permissions.ts`

### 11. 修复多个页面 user.username 空引用
- 订单数据 `user` 字段为 null
- 文件：`OrderList.tsx`、`OrderForm.tsx`、`OrderDetail.tsx`、`BatchOperationDetail.tsx`、`AuditLogs.tsx` 等

### 12. 修复所有页面 API 响应解析
- `apiClient` 改为 `{ data, status }` 格式后，批量更新各页面解析逻辑
- 使用 `res?.data?.results ?? res?.results ?? res?.data ?? []` 兼容多种格式
- 涉及文件：`CommissionRuleList.tsx`、`SettlementList.tsx`、`TransactionList.tsx`、`ReviewList.tsx`、`MerchantList.tsx`、`ApplicationList.tsx`、`MerchantDetail.tsx`、`MerchantForm.tsx`、`MerchantOverview.tsx`、`SettlementDetail.tsx`、`ReviewDetail.tsx`

### 13. 修复 AuditLogs 缺少 Table 导入
- 文件：`frontend/src/views/AuditLogs.tsx`

### 14. 修复 auditLogApi 路径错误
- 后端路径是 `/api/audit/logs/`，前端用了 `/api/audit-logs/`
- 文件：`frontend/src/services/auditLogApi.ts`

### 15. 修复 batchService 路径和认证方式
- 路径改为 `/api/batch/batch-operations/`
- 认证从失效的 Bearer token 改为 session cookie（`credentials: 'include'`
- 文件：`frontend/src/services/batchService.ts`

### 16. 修复 systemService 和 cacheService
- 路径加上 `/batch/` 前缀，认证改为 session cookie
- 文件：`frontend/src/services/systemService.ts`、`cacheService.ts`

### 17. 修复 toolsService 路径重复
- 之前用了 `api.get('/api/tools/tasks/')` 导致路径变成 `/api/api/tools/tasks/`
- 改为 `apiClient.get('/tools/tasks/')`
- 文件：`frontend/src/services/toolsService.ts`

### 18. 定时任务页面占位
- 后端 API 未实现，前端改为提示"功能开发中"
- 文件：`frontend/src/components/tools/ScheduledTaskManagement.tsx`

### 19. 修复产品列表数据不显示
- 产品 API 返回直接数组而非分页格式
- 文件：`frontend/src/components/management/ProductList.tsx`

### 20. 创建管理员账号
- 用户名：`admin`，密码：`admin123`

### 已知问题
- 后端 `/api/tools/tasks/` 端点未实现（注释状态）
- Redis 未运行，缓存功能不可用
