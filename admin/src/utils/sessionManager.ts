/**
 * 会话管理工具
 * 处理会话超时、自动登出等功能
 */

import { message } from 'antd';
import { isUserLoggedIn as isAuthenticated, clearAuthData } from './auth';
import { withBase } from './basePath';

// 会话超时时间（秒），与后端 SESSION_COOKIE_AGE 保持一致
const SESSION_TIMEOUT_SECONDS = 3600; // 1 hour
// 警告时间（秒）
const WARNING_TIME_SECONDS = 300; // 5 minutes

let warningTimer: number | null = null;
let logoutTimer: number | null = null;

// 重置活动计时器
export const resetActivityTimer = (): void => {
  // 清除现有的定时器
  if (warningTimer) clearTimeout(warningTimer);
  if (logoutTimer) clearTimeout(logoutTimer);

  // 设置警告定时器
  warningTimer = window.setTimeout(() => {
    message.warning(`会话将在 5 分钟后过期，请继续操作以保持登录状态`);
  }, (SESSION_TIMEOUT_SECONDS - WARNING_TIME_SECONDS) * 1000);

  // 设置登出定时器
  logoutTimer = window.setTimeout(() => {
    handleSessionTimeout();
  }, SESSION_TIMEOUT_SECONDS * 1000);
};

// 处理会话超时
const handleSessionTimeout = (): void => {
  message.error('会话已过期，请重新登录');
  clearAuthData();
  window.location.href = withBase('/login');
};

// 初始化会话监控
export const initSessionMonitoring = (): void => {
  // 监听用户活动事件
  const events = ['mousedown', 'mousemove', 'keypress', 'scroll', 'touchstart'];
  
  events.forEach(event => {
    document.addEventListener(event, () => {
      if (isAuthenticated()) {
        resetActivityTimer();
      }
    }, true);
  });
  
  // 初始启动
  if (isAuthenticated()) {
    resetActivityTimer();
  }
};

// 手动登出
export const logout = (): void => {
  if (warningTimer) clearTimeout(warningTimer);
  if (logoutTimer) clearTimeout(logoutTimer);
  
  clearAuthData();
  window.location.href = withBase('/login');
};

// 检查会话是否有效（通过API调用验证）
export const isSessionValid = async (): Promise<boolean> => {
  try {
    const response = await fetch('/api/auth/check-session/', {
      method: 'GET',
      credentials: 'include',
    });
    return response.ok;
  } catch (error) {
    console.error('Session validation failed:', error);
    return false;
  }
};

// 检查会话是否过期（用于 Sidebar 挂载时快速校验）
export const checkSessionExpiry = (): boolean => {
  // 简单检查：如果 localStorage/sessionStorage 中没有认证标记则认为过期
  // 这里返回 false 表示"未过期"（实际验证由后端 Session 处理）
  return false;
};

// 初始化会话管理器（Layout 调用）
export const initSessionManager = (): void => {
  initSessionMonitoring();
  setupSecurity();
};

// 设置安全配置
export const setupSecurity = (): void => {
  // 初始化会话监控
  initSessionMonitoring();
  
  // 添加全局错误处理
  window.addEventListener('error', (event) => {
    console.error('Global error:', event.error);
  });
  
  // 添加未处理的Promise拒绝处理
  window.addEventListener('unhandledrejection', (event) => {
    console.error('Unhandled promise rejection:', event.reason);
  });
};