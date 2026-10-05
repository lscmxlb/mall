import { reactive } from 'vue';
import { authApi, type UserInfo } from '@/api/auth';
import { clearSession, getStoredUser, getToken, saveStoredUser, saveToken } from '@/api/client';

export const authState = reactive({
  token: '',
  user: null as UserInfo | null,
  initialized: false,
});

export function isLoggedIn(): boolean {
  return !!authState.token;
}

export function setAuth(token: string, user: UserInfo | null) {
  authState.token = token;
  authState.user = user;
  saveToken(token);
  saveStoredUser(user);
}

export function clearAuth() {
  authState.token = '';
  authState.user = null;
  clearSession();
}

/** 启动时从本地恢复登录态，并静默校验 Token（失效则登出） */
export function initAuth() {
  if (authState.initialized) return;
  authState.token = getToken();
  authState.user = getStoredUser() as UserInfo | null;
  authState.initialized = true;
  if (authState.token) {
    authApi
      .me()
      .then((user) => {
        setAuth(authState.token, user);
      })
      .catch(() => {
        // Token 失效（401 已由请求层处理）或网络异常时，保持本地态不阻塞启动
      });
  }
}

/** 需要登录的操作入口：未登录跳登录页并返回 false */
export function requireLogin(): boolean {
  if (isLoggedIn()) return true;
  uni.navigateTo({ url: '/pages/auth/login' });
  return false;
}
