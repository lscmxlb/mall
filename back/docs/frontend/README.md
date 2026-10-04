# Django Admin Frontend

> **项目名称**: Django Admin Frontend  
> **技术栈**: React + Ant Design + Axios + TypeScript + Vite  
> **目标**: 为Django后端提供现代化管理界面

## 🚀 快速开始

### 1. 安装依赖
```bash
cd code/django/frontend
npm install
```

### 2. 启动开发服务器
```bash
npm run dev
```
默认访问: http://localhost:3000

### 3. 配置Django后端
确保Django项目已配置：
- `audit` app已添加到 `INSTALLED_APPS`
- `LoggingMiddleware` 已添加到 `MIDDLEWARE`
- URL路由已包含 `/api/audit/` 路径

## 📁 目录结构

```
frontend/
├── public/
│   └── index.html
├── src/
│   ├── assets/
│   │   └── logo.svg
│   ├── components/
│   │   ├── layout/
│   │   │   ├── Sidebar.tsx
│   │   │   ├── Header.tsx
│   │   │   └── Content.tsx
│   │   ├── auth/
│   │   │   └── LoginForm.tsx
│   │   └── management/
│   │       ├── UserList.tsx
│   │       ├── UserForm.tsx
│   │       ├── RoleList.tsx
│   │       └── RoleForm.tsx
│   ├── views/
│   │   ├── Login.tsx
│   │   ├── Dashboard.tsx
│   │   ├── Users.tsx
│   │   ├── Roles.tsx
│   │   └── AuditLogs.tsx
│   ├── services/
│   │   └── api.ts
│   ├── utils/
│   │   └── auth.ts
│   ├── router/
│   │   └── index.tsx
│   ├── store/
│   │   └── index.ts
│   ├── App.tsx
│   └── main.tsx
├── package.json
├── tsconfig.json
└── vite.config.ts
```

## 🎯 功能模块

### 1. 用户管理
- 用户列表（搜索、筛选、分页）
- 新建/编辑/删除用户
- 状态管理（启用/禁用）

### 2. 角色管理
- 角色列表（搜索、分页）
- 新建/编辑/删除角色
- 权限分配

### 3. 操作日志审计
- 日志列表（时间范围、用户、操作类型筛选）
- 日志详情查看
- CSV导出功能
- 过期日志清理

## 🔧 API 配置

API endpoints are configured in `src/services/api.ts`:
- Users: `/api/users/`
- Roles: `/api/roles/`
- Audit Logs: `/api/audit/logs/`

## 🛠️ 开发指南

### 添加新功能
1. 创建新的组件在 `src/components/management/`
2. 创建对应的视图在 `src/views/`
3. 更新路由配置 `src/router/index.tsx`
4. 添加API调用到 `src/services/api.ts`

### 环境变量
Vite支持环境变量，可在 `.env` 文件中配置：
```
VITE_API_BASE_URL=http://localhost:8000/api
```

## 📝 版本历史
- v1.0 (2026-03-10): 初始版本，包含用户管理、角色管理和操作日志审计基础功能