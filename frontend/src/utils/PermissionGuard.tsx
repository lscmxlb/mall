import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { hasPermission } from './permissions';
import { message } from 'antd';

interface PermissionGuardProps {
  permission: string;
  children: React.ReactNode;
}

/**
 * 权限路由守卫组件
 * 用于保护需要特定权限的路由
 */
export const PermissionGuard: React.FC<PermissionGuardProps> = ({ 
  permission, 
  children 
}) => {
  const location = useLocation();
  
  if (!hasPermission(permission)) {
    message.error('您没有访问此页面的权限');
    return <Navigate to="/unauthorized" replace state={{ from: location }} />;
  }
  
  return <>{children}</>;
};

/**
 * 批量权限路由守卫组件
 */
interface MultiPermissionGuardProps {
  permissions: string[];
  matchAny?: boolean; // true: 满足任一权限即可, false: 需要满足所有权限
  children: React.ReactNode;
}

export const MultiPermissionGuard: React.FC<MultiPermissionGuardProps> = ({ 
  permissions, 
  matchAny = true,
  children 
}) => {
  const location = useLocation();
  const hasAccess = matchAny 
    ? permissions.some(p => hasPermission(p))
    : permissions.every(p => hasPermission(p));
  
  if (!hasAccess) {
    message.error('您没有访问此页面的权限');
    return <Navigate to="/unauthorized" replace state={{ from: location }} />;
  }
  
  return <>{children}</>;
};