/** 移动 ERP 请求层：独立会话（erp_token），与商城 Token 隔离。 */
import { API_BASE_URL, extractErrorMessage } from '../client';

const ERP_TOKEN_KEY = 'erp_token';
const ERP_USER_KEY = 'erp_user';

export interface ErpStoredUser {
  id: number;
  username: string;
  email?: string;
  first_name?: string;
  last_name?: string;
  is_superuser?: boolean;
  is_staff?: boolean;
}

export function getErpToken(): string {
  return uni.getStorageSync(ERP_TOKEN_KEY) || '';
}

export function getErpUser(): ErpStoredUser | null {
  const raw = uni.getStorageSync(ERP_USER_KEY);
  if (!raw) return null;
  try {
    return typeof raw === 'string' ? JSON.parse(raw) : raw;
  } catch {
    return null;
  }
}

export function saveErpSession(token: string, user: ErpStoredUser | null) {
  uni.setStorageSync(ERP_TOKEN_KEY, token);
  if (user) uni.setStorageSync(ERP_USER_KEY, JSON.stringify(user));
  else uni.removeStorageSync(ERP_USER_KEY);
}

export function clearErpSession() {
  uni.removeStorageSync(ERP_TOKEN_KEY);
  uni.removeStorageSync(ERP_USER_KEY);
}

let redirecting = false;

/** 401：清理 ERP 会话并回到 ERP 登录页（不影响商城登录态）。 */
function handleErpUnauthorized() {
  clearErpSession();
  if (redirecting) return;
  const pages = getCurrentPages();
  const current = pages.length ? (pages[pages.length - 1] as any).route || '' : '';
  if (current === 'pages/erp/login') return;
  redirecting = true;
  uni.redirectTo({
    url: '/pages/erp/login',
    complete: () => {
      redirecting = false;
    },
  });
}

export interface ErpRequestOptions {
  url: string;
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE';
  data?: Record<string, any>;
  auth?: boolean;
}

export function erpRequest<T = any>(options: ErpRequestOptions): Promise<T> {
  const { url, method = 'GET', data, auth = true } = options;
  const token = getErpToken();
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
          handleErpUnauthorized();
        }
        reject(new Error(extractErrorMessage(res.data, statusCode)));
      },
      fail: (err) => {
        reject(new Error(err.errMsg || '网络异常，请稍后再试'));
      },
    });
  });
}

export const erpHttp = {
  get: <T = any>(url: string, options: Partial<ErpRequestOptions> = {}) =>
    erpRequest<T>({ url, method: 'GET', ...options }),
  post: <T = any>(url: string, data?: Record<string, any>, options: Partial<ErpRequestOptions> = {}) =>
    erpRequest<T>({ url, method: 'POST', data, ...options }),
  put: <T = any>(url: string, data?: Record<string, any>, options: Partial<ErpRequestOptions> = {}) =>
    erpRequest<T>({ url, method: 'PUT', data, ...options }),
  del: <T = any>(url: string, data?: Record<string, any>, options: Partial<ErpRequestOptions> = {}) =>
    erpRequest<T>({ url, method: 'DELETE', data, ...options }),
};