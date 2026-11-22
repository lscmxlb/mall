import { message } from 'antd';
import { getCSRFToken } from '../utils/csrf';
import { handleAuthError } from '../utils/auth';

export const API_BASE_URL = '/api';

export interface ApiResponse {
  data: any;
  status: number;
  // 兼容 DRF 分页响应直接透传（部分历史页面直接读 results/count）
  results?: any;
  count?: number;
  [key: string]: any;
}

const request = (url: string, method: string, body?: any): Promise<ApiResponse> => {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const fullUrl = `${API_BASE_URL}${url}`;
    xhr.open(method, fullUrl, true);
    xhr.withCredentials = true;
    const isFormData = typeof FormData !== 'undefined' && body instanceof FormData;
    if (!isFormData) {
      xhr.setRequestHeader('Content-Type', 'application/json');
    }

    if (method !== 'GET' && method !== 'HEAD' && method !== 'OPTIONS') {
      const csrfToken = getCSRFToken();
      if (csrfToken) {
        xhr.setRequestHeader('X-CSRFToken', csrfToken);
      }
    }

    xhr.onreadystatechange = () => {
      if (xhr.readyState !== 4) return;

      const status = xhr.status;
      let data: any;
      try {
        data = JSON.parse(xhr.responseText);
      } catch {
        data = {};
      }

      if (status === 401) {
        handleAuthError(new Error('Unauthorized'));
        reject(new Error('Unauthorized'));
        return;
      }
      if (status === 403) {
        if (data.detail?.includes('CSRF')) {
          message.error('CSRF验证失败，请刷新页面后重试');
        }
        reject(new Error(data.detail || data.message || 'Forbidden'));
        return;
      }
      if (status >= 500) {
        reject(new Error('Internal Server Error'));
        return;
      }
      if (status >= 400) {
        reject(new Error(data.message || data.error || data.detail || `${status} ${xhr.statusText}`));
        return;
      }

      resolve({ data, status });
    };

    xhr.onerror = () => {
      console.error(`[apiClient] XHR error: ${method} ${fullUrl}`);
      reject(new Error('Network error'));
    };

    xhr.ontimeout = () => {
      console.error(`[apiClient] XHR timeout: ${method} ${fullUrl}`);
      reject(new Error('Request timeout'));
    };

    if (body) {
      xhr.send(isFormData ? body : JSON.stringify(body));
    } else {
      xhr.send();
    }
  });
};

export const apiClient = {
  get: (url: string, params?: Record<string, any>) => {
    const query = new URLSearchParams();
    Object.entries(params || {}).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') {
        query.append(key, String(value));
      }
    });
    const qs = query.toString() ? `?${query.toString()}` : '';
    return request(`${url}${qs}`, 'GET');
  },

  post: (url: string, body?: any) => {
    return request(url, 'POST', body);
  },

  put: (url: string, body?: any) => {
    return request(url, 'PUT', body);
  },

  patch: (url: string, body?: any) => {
    return request(url, 'PATCH', body);
  },

  delete: (url: string) => {
    return request(url, 'DELETE');
  },
};

export const authApi = {
  login: async (username: string, password: string) => {
    return request('/auth/login/', 'POST', { username, password });
  },
  logout: () => request('/auth/logout/', 'POST'),
  getCurrentUser: async () => {
    return request('/auth/user/', 'GET');
  },
  checkSession: async () => {
    try {
      await request('/auth/check-session/', 'GET');
      return true;
    } catch {
      return false;
    }
  },
};
