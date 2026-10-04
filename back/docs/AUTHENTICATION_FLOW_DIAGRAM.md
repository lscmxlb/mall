# Django REST Framework 认证流程图解

## 当前问题流程（修复前）

```mermaid
graph TD
    A[客户端请求 /api/xxx] --> B[Django SecurityMiddleware]
    B --> C[SessionMiddleware - 加载会话]
    C --> D[CommonMiddleware]
    D --> E[CsrfViewMiddleware]
    E --> F[AuthenticationMiddleware - 设置request.user]
    F --> G[MessageMiddleware]
    G --> H[XFrameOptionsMiddleware]
    H --> I[LoggingMiddleware]
    I --> J[APIPermissionMiddleware - 检查request.user.is_authenticated]
    J -->|未认证| K[返回403 Forbidden]
    J -->|已认证| L[继续处理请求]
    L --> M[views_api.py - @permission_classes([IsAuthenticated])]
    M -->|重复检查| N[返回403 Forbidden 或 继续]
```

## 修复后流程

```mermaid
graph TD
    A[客户端请求 /api/xxx] --> B[Django SecurityMiddleware]
    B --> C[SessionMiddleware - 加载会话]
    C --> D[CommonMiddleware]
    D --> E[CsrfViewMiddleware]
    E --> F[AuthenticationMiddleware - 设置request.user]
    F --> G[MessageMiddleware]
    G --> H[XFrameOptionsMiddleware]
    H --> I[LoggingMiddleware]
    I --> J[统一权限检查 - REST_FRAMEWORK.DEFAULT_PERMISSION_CLASSES]
    J -->|未认证| K[返回401 Unauthorized]
    J -->|已认证| L[检查具体权限]
    L -->|权限不足| M[返回403 Forbidden]
    L -->|权限足够| N[执行业务逻辑]
```

## 关键改进点

### 1. 中间件顺序优化
- 移除自定义的 `APIPermissionMiddleware`
- 依赖 Django REST Framework 的内置权限系统
- 确保 `AuthenticationMiddleware` 在所有需要 `request.user` 的中间件之前

### 2. 权限配置统一
- 全局设置 `REST_FRAMEWORK.DEFAULT_PERMISSION_CLASSES = ['rest_framework.permissions.IsAuthenticated']`
- 移除视图中的重复 `@permission_classes([IsAuthenticated])` 装饰器
- 仅在需要特殊权限时使用装饰器覆盖全局设置

### 3. 认证状态传递
- 确保 `SessionAuthentication` 和 `BasicAuthentication` 正确工作
- `request.user` 在 `AuthenticationMiddleware` 中正确设置
- 所有后续中间件和视图都能访问到正确的用户信息

### 4. 错误响应标准化
- 未认证：返回 `401 Unauthorized`
- 权限不足：返回 `403 Forbidden`
- 资源不存在：返回 `404 Not Found`

## 认证流程详细步骤

1. **请求到达**：客户端发送 HTTP 请求到 `/api/` 路径
2. **会话加载**：`SessionMiddleware` 从 cookies 或 headers 中加载会话数据
3. **用户认证**：`AuthenticationMiddleware` 根据会话数据设置 `request.user`
4. **DRF 认证**：Django REST Framework 使用配置的认证类验证用户
5. **权限检查**：DRF 使用配置的权限类检查用户是否有访问权限
6. **业务处理**：如果通过所有检查，执行实际的视图逻辑
7. **响应返回**：返回相应的 JSON 响应或错误信息

## 调试日志记录点

- 会话加载状态
- 用户认证结果
- DRF 认证类执行情况
- 权限检查结果
- 最终响应状态