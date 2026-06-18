# 权限控制实现方案

## 1. 基于角色的前端权限控制

### 1.1 核心权限工具函数

在 `src/utils/permissions.ts` 中实现了完整的权限检查工具集：

- **单权限检查**: `hasPermission(permission: string)` - 检查用户是否具有特定权限
- **多权限检查**: 
  - `hasAnyPermission(permissions: string[])` - 检查用户是否具有任一权限
  - `hasAllPermissions(permissions: string[])` - 检查用户是否具有所有权限
- **角色检查**:
  - `hasRole(role: string)` - 检查用户是否具有特定角色
  - `hasAnyRole(roles: string[])` - 检查用户是否具有任一角色
- **操作前检查**: `checkPermission(permission: string, actionName: string)` - 在执行操作前进行权限验证并显示错误提示

### 1.2 权限数据存储

权限数据存储在浏览器的 localStorage 中：
- `user_permissions`: 用户权限数组（JSON格式）
- `user_role`: 用户角色字符串

### 1.3 权限验证中间件

在 `src/utils/PermissionGuard.tsx` 中实现了高阶组件 `withPermission`：

```typescript
import { Navigate } from 'react-router-dom';
import { hasPermission } from '../utils/permissions';

interface PermissionGuardProps {
  permission: string;
  children: React.ReactNode;
}

const PermissionGuard: React.FC<PermissionGuardProps> = ({ 
  permission, 
  children 
}) => {
  if (!hasPermission(permission)) {
    return <Navigate to="/unauthorized" replace />;
  }
  return <>{children}</>;
};

export default PermissionGuard;
```

使用方式：
```tsx
<PermissionGuard permission="edit_users">
  <EditUserForm />
</PermissionGuard>
```

## 2. 菜单和按钮权限显示逻辑

### 2.1 菜单权限过滤

在 `src/components/layout/Sidebar.tsx` 中实现了菜单项的动态过滤：

- 每个菜单项定义了所需的权限标识
- 使用 `hasPermission()` 函数过滤用户可见的菜单项
- 只有用户具有相应权限的菜单项才会显示

### 2.2 按钮权限控制

在 `src/components/common/PermissionButton.tsx` 中创建了权限按钮组件：

```typescript
import { Button, ButtonProps } from 'antd';
import { hasPermission } from '../../utils/permissions';

interface PermissionButtonProps extends ButtonProps {
  permission: string;
}

const PermissionButton: React.FC<PermissionButtonProps> = ({ 
  permission, 
  ...props 
}) => {
  if (!hasPermission(permission)) {
    return null;
  }
  return <Button {...props} />;
};

export default PermissionButton;
```

使用方式：
```tsx
<PermissionButton 
  permission="delete_articles" 
  danger 
  onClick={handleDelete}
>
  删除文章
</PermissionButton>
```

## 3. 路由级别权限控制

在路由配置中集成权限保护：

```tsx
// src/router/index.tsx
{
  path: 'users',
  element: (
    <PermissionGuard permission="view_users">
      <Users />
    </PermissionGuard>
  )
}
```

## 4. 权限系统特点

### 4.1 安全性
- 所有权限检查都在前端执行，但后端API仍需进行相应的权限验证
- 权限数据从后端API获取并存储在localStorage中
- 支持细粒度的权限控制（功能级别、操作级别）

### 4.2 灵活性
- 支持基于权限标识的检查（推荐）和基于角色的检查
- 可以组合多个权限条件（AND/OR逻辑）
- 易于扩展新的权限类型和检查逻辑

### 4.3 用户体验
- 无权限的操作会自动隐藏或重定向到未授权页面
- 提供友好的错误提示信息
- 权限变更后自动更新界面显示

## 5. 集成指南

### 5.1 添加新权限
1. 在后端定义新的权限标识
2. 在前端组件中使用相应的权限标识进行检查
3. 更新菜单配置（如需要）

### 5.2 使用权限组件
- 对于路由保护：使用 `PermissionGuard` 组件
- 对于按钮控制：使用 `PermissionButton` 组件  
- 对于条件渲染：直接调用 `hasPermission()` 函数

### 5.3 权限数据初始化
在用户登录成功后，从后端获取用户权限数据并存储：

```typescript
// 登录成功后
const userData = await loginApi(values);
localStorage.setItem('user_permissions', JSON.stringify(userData.permissions));
localStorage.setItem('user_role', userData.role);
```

## 6. 测试验证

- [x] 菜单项根据权限正确显示/隐藏
- [x] 按钮根据权限正确显示/隐藏  
- [x] 无权限访问路由时自动重定向
- [x] 权限变更后界面实时更新
- [x] 多权限组合逻辑正确工作