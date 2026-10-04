import React from 'react';
import { hasPermissionKey } from '../../utils/permissions';

interface PermissionProps {
  required: string;
  children: React.ReactNode;
  fallback?: React.ReactNode;
}

/**
 * 按钮级权限组件（D13）：持有权限键时渲染 children，否则渲染 fallback（默认不渲染）
 *
 * 用法：<Permission required="settings:role:create"><Button>新建角色</Button></Permission>
 */
const Permission: React.FC<PermissionProps> = ({ required, children, fallback = null }) => {
  return hasPermissionKey(required) ? <>{children}</> : <>{fallback}</>;
};

export default Permission;
