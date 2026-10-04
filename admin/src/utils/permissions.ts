import { message } from 'antd';

// 权限检查工具函数
export const hasPermission = (permission: string): boolean => {
  try {
    const stored = localStorage.getItem('user_permissions');
    if (stored === null) return true; // 未设置时默认允许（管理员模式）
    const userPermissions = JSON.parse(stored);
    if (!Array.isArray(userPermissions) || userPermissions.length === 0) return true; // 空数组也表示无限制
    return userPermissions.includes(permission);
  } catch (error) {
    console.error('权限检查失败:', error);
    return false;
  }
};

export const hasAnyPermission = (permissions: string[]): boolean => {
  return permissions.some(permission => hasPermission(permission));
};

export const hasAllPermissions = (permissions: string[]): boolean => {
  return permissions.every(permission => hasPermission(permission));
};

// 操作前的权限检查
export const checkPermission = (permission: string, actionName: string = '操作'): boolean => {
  if (!hasPermission(permission)) {
    message.error(`您没有${actionName}的权限`);
    return false;
  }
  return true;
};

// 批量权限检查
export const checkPermissions = (permissions: string[], actionName: string = '操作'): boolean => {
  if (!hasAnyPermission(permissions)) {
    message.error(`您没有${actionName}的权限`);
    return false;
  }
  return true;
};

// 获取用户角色
export const getUserRole = (): string => {
  return localStorage.getItem('user_role') || 'guest';
};

// 检查用户角色
export const hasRole = (role: string): boolean => {
  return getUserRole() === role;
};

// 检查多个角色之一
export const hasAnyRole = (roles: string[]): boolean => {
  const userRole = getUserRole();
  return roles.includes(userRole);
};