import { message } from 'antd';

// ===== RBAC 三段式权限键（D14/D13）：module:resource:action =====
const RBAC_KEYS_STORAGE = 'rbac_permission_keys';
export const RBAC_MENU_CACHE = 'rbac_menu_tree';

export const setPermissionKeys = (keys: string[]): void => {
  localStorage.setItem(RBAC_KEYS_STORAGE, JSON.stringify(keys));
};

// 返回 null 表示尚未从后端初始化（区别于「已初始化但为空」）
export const getPermissionKeys = (): string[] | null => {
  const stored = localStorage.getItem(RBAC_KEYS_STORAGE);
  if (stored === null) return null;
  try {
    const keys = JSON.parse(stored);
    return Array.isArray(keys) ? keys : null;
  } catch {
    return null;
  }
};

export const clearPermissionKeys = (): void => {
  localStorage.removeItem(RBAC_KEYS_STORAGE);
  localStorage.removeItem(RBAC_MENU_CACHE);
};

// 按钮级权限判断：未初始化时返回 false（安全默认）
export const hasPermissionKey = (permissionKey: string): boolean => {
  const keys = getPermissionKeys();
  if (keys === null) return false;
  return keys.includes(permissionKey);
};

// 权限检查工具函数（旧版字符串权限，逐步淘汰）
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