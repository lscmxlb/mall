/** 统一请求层：Token 认证、租户域名注入、401 统一处理 */

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '');

const TOKEN_KEY = 'mall_token';
const USER_KEY = 'mall_user';

export function getToken(): string {
  return uni.getStorageSync(TOKEN_KEY) || '';
}

export function saveToken(token: string) {
  uni.setStorageSync(TOKEN_KEY, token);
}

export function getStoredUser(): Record<string, any> | null {
  const raw = uni.getStorageSync(USER_KEY);
  if (!raw) return null;
  try {
    return typeof raw === 'string' ? JSON.parse(raw) : raw;
  } catch {
    return null;
  }
}

export function saveStoredUser(user: Record<string, any> | null) {
  if (user) uni.setStorageSync(USER_KEY, JSON.stringify(user));
  else uni.removeStorageSync(USER_KEY);
}

export function clearSession() {
  uni.removeStorageSync(TOKEN_KEY);
  uni.removeStorageSync(USER_KEY);
}

let redirecting = false;

function handleUnauthorized() {
  clearSession();
  if (redirecting) return;
  const pages = getCurrentPages();
  const current = pages.length ? (pages[pages.length - 1] as any).route || '' : '';
  if (current === 'pages/auth/login') return;
  redirecting = true;
  uni.navigateTo({
    url: '/pages/auth/login',
    complete: () => {
      redirecting = false;
    },
  });
}

export interface RequestOptions {
  url: string;
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE';
  data?: Record<string, any>;
  auth?: boolean;
}

export function extractErrorMessage(data: any, statusCode: number): string {
  if (data && typeof data === 'object') {
    if (data.message || data.detail || data.error) {
      return data.message || data.detail || data.error;
    }
    if (Array.isArray(data.errors) && data.errors.length) {
      return data.errors.join('；');
    }
    // DRF 序列化器字段错误（如 {'items': ['库存不足...']}）取第一条
    for (const value of Object.values(data)) {
      if (Array.isArray(value) && value.length && typeof value[0] === 'string') {
        return value[0];
      }
    }
    return `请求失败（${statusCode}）`;
  }
  return `请求失败（${statusCode}）`;
}

export function request<T = any>(options: RequestOptions): Promise<T> {
  const { url, method = 'GET', data, auth = true } = options;
  const token = getToken();
  return new Promise<T>((resolve, reject) => {
    uni.request({
      url: `${API_BASE_URL}${url}`,
      method,
      data,
      header: {
        'Content-Type': 'application/json',
        ...(auth && token ? { Authorization: `Token ${token}` } : {}),
      },
      success: (res) => {
        const statusCode = res.statusCode || 0;
        if (statusCode >= 200 && statusCode < 300) {
          resolve(res.data as T);
          return;
        }
        if (statusCode === 401 && auth) {
          handleUnauthorized();
        }
        reject(new Error(extractErrorMessage(res.data, statusCode)));
      },
      fail: (err) => {
        reject(new Error(err.errMsg || '网络异常，请稍后再试'));
      },
    });
  });
}

export const http = {
  get: <T = any>(url: string, options: Partial<RequestOptions> = {}) =>
    request<T>({ url, method: 'GET', ...options }),
  post: <T = any>(url: string, data?: Record<string, any>, options: Partial<RequestOptions> = {}) =>
    request<T>({ url, method: 'POST', data, ...options }),
  put: <T = any>(url: string, data?: Record<string, any>, options: Partial<RequestOptions> = {}) =>
    request<T>({ url, method: 'PUT', data, ...options }),
  del: <T = any>(url: string, data?: Record<string, any>, options: Partial<RequestOptions> = {}) =>
    request<T>({ url, method: 'DELETE', data, ...options }),
};
