/**
 * 认证工具函数 - 使用Django Session认证
 */
import { message } from 'antd';
import { withBase } from './basePath';

// 检查用户是否已登录（通过检查是否存在sessionid cookie）
export const isUserLoggedIn = (): boolean => {
  const cookies = document.cookie.split(';');
  return cookies.some(cookie => cookie.trim().startsWith('sessionid='));
};

// 清除认证数据（登出）
export const clearAuthData = (): void => {
  // 清除localStorage中的用户数据
  localStorage.removeItem('user_info');
  localStorage.removeItem('user_role');
  localStorage.removeItem('user_permissions');
  
  // 注意：sessionid cookie由后端设置HttpOnly，前端无法直接清除
  // 登出操作应该通过调用后端的登出API来完成
};

// 获取当前用户信息
export const getCurrentUser = (): any | null => {
  const userInfo = localStorage.getItem('user_info');
  return userInfo ? JSON.parse(userInfo) : null;
};

// 设置当前用户信息
export const setCurrentUser = (user: any): void => {
  localStorage.setItem('user_info', JSON.stringify(user));
  localStorage.setItem('user_role', user.role || '');
  localStorage.setItem('user_permissions', JSON.stringify(user.permissions || []));
};

// 检查用户是否有特定权限
export const hasPermission = (permission: string): boolean => {
  const permissions = localStorage.getItem('user_permissions');
  if (!permissions) return false;
  
  try {
    const perms = JSON.parse(permissions);
    return Array.isArray(perms) && perms.includes(permission);
  } catch (error) {
    console.error('Error parsing permissions:', error);
    return false;
  }
};

// 检查用户角色
export const getUserRole = (): string | null => {
  return localStorage.getItem('user_role');
};

// 处理认证错误
export const handleAuthError = (error: any): void => {
  if (error?.message?.includes('Unauthorized') || error?.status === 401) {
    message.error('登录已过期，请重新登录');
    clearAuthData();
    window.location.href = withBase('/login');
  } else if (error?.status === 403) {
    message.error('您没有执行此操作的权限');
  }
};

// 初始化认证会话
export const initAuthSession = (user: any): void => {
  setCurrentUser(user);
};

// 检查认证状态
export const isAuthenticated = (): boolean => {
  return isUserLoggedIn();
};