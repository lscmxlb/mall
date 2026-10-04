/**
 * 认证服务 - 处理用户登录、登出和状态检查
 */
import { apiClient } from './apiClient';

// 用户登录
export const login = async (username: string, password: string): Promise<void> => {
  await apiClient.post('/auth/login/', { username, password });
};

// 用户登出
export const logout = async (): Promise<void> => {
  await apiClient.post('/auth/logout/');
};

// 获取当前用户信息
export const getCurrentUser = async (): Promise<any> => {
  const response = await apiClient.get('/auth/user/');
  return response;
};

// 检查认证状态
export const checkAuthStatus = async (): Promise<boolean> => {
  try {
    const response = await apiClient.get('/auth/status/');
    return response.isAuthenticated === true;
  } catch (error) {
    return false;
  }
};