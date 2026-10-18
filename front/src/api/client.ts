import { message } from 'antd';
import { getSessionKey } from './auth';

const API_BASE = '';

function getCsrfToken(): string {
  const match = document.cookie.match(/csrftoken=([^;]+)/);
  return match ? match[1] : '';
}

/** XHR-based request to avoid Firefox fetch() cookie issues */
function csrfFetch(
  url: string,
  options: RequestInit = {},
): Promise<Response> {
  return new Promise((resolve, reject) => {
    const method = (options.method || 'GET').toUpperCase();
    const isMutating = !['GET', 'HEAD', 'OPTIONS'].includes(method);

    const xhr = new XMLHttpRequest();
    xhr.open(method, `${API_BASE}${url}`, true);
    xhr.withCredentials = true;
    xhr.setRequestHeader('Content-Type', 'application/json');

    // Send session key as header fallback (more reliable than cookie through proxy)
    const sessionKey = getSessionKey();
    console.log('[XHR] sessionKey from localStorage:', sessionKey ? sessionKey.substring(0, 50) + '...' : 'NONE', 'url:', url);
    if (sessionKey) xhr.setRequestHeader('X-Session-Key', sessionKey);

    if (isMutating) {
      const csrf = getCsrfToken();
      if (csrf) xhr.setRequestHeader('X-CSRFToken', csrf);
    }

    // DEBUG
    console.log('[XHR]', method, url, 'cookie:', document.cookie ? 'has' : 'NONE');

    xhr.onload = function () {
      // Build a minimal Response-like object
      const status = xhr.status;
      const headers = new Map<string, string>();
      xhr.getAllResponseHeaders().split('\r\n').forEach((line) => {
        const idx = line.indexOf(': ');
        if (idx > 0) {
          headers.set(line.substring(0, idx).toLowerCase(), line.substring(idx + 2));
        }
      });

      const resp: Response = {
        status,
        statusText: xhr.statusText,
        ok: status >= 200 && status < 300,
        headers: {
          get: (name: string) => headers.get(name.toLowerCase()) || null,
        } as any,
        json: () => Promise.resolve(JSON.parse(xhr.responseText)),
        text: () => Promise.resolve(xhr.responseText),
      } as any;

      // DEBUG: Log 401s
      if (status === 401) {
        console.warn('[401]', url, 'method:', method, 'cookies:', document.cookie);
      }

      if (status === 401) {
        if ((options as any).skipRedirect) {
          resolve(resp);
          return;
        }
        localStorage.removeItem('h5_user');
        window.location.href = '/h5/login';
        reject(new Error('Unauthorized'));
        return;
      }

      if (status === 403) {
        const data = JSON.parse(xhr.responseText || '{}');
        if (data.detail?.includes('CSRF')) {
          message.error('CSRF验证失败，请刷新页面后重试');
        }
        const error = new Error(data.detail || data.message || 'Forbidden');
        (error as any).status = status;
        (error as any).data = data;
        reject(error);
        return;
      }

      if (!resp.ok) {
        const data = JSON.parse(xhr.responseText || '{}');
        const error = new Error(
          data.message || data.detail || data.error || `${status} ${xhr.statusText}`,
        );
        (error as any).status = status;
        (error as any).data = data;
        reject(error);
        return;
      }

      resolve(resp);
    };

    xhr.onerror = function () {
      console.error('[XHR error]', url, method);
      reject(new Error('Network error'));
    };

    xhr.send(options.body ? options.body as string : undefined);
  });
}

async function request<T = any>(
  url: string,
  method: string,
  body?: any,
  params?: Record<string, any>,
  opts?: Record<string, any>,
): Promise<T> {
  const qs = params ? `?${new URLSearchParams(params).toString()}` : '';
  const requestOpts: RequestInit = { method, ...opts };
  if (body) requestOpts.body = JSON.stringify(body);

  const resp = await csrfFetch(`${url}${qs}`, requestOpts);

  if (resp.status === 204) return undefined as T;

  const contentType = resp.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    return resp.json();
  }
  return resp.text() as Promise<T>;
}

export const h5Api = {
  get: <T = any>(url: string, params?: Record<string, any>, opts?: Record<string, any>) =>
    request<T>(url, 'GET', undefined, params, { skipRedirect: true, ...opts }),

  post: <T = any>(url: string, body?: any, opts?: Record<string, any>) =>
    request<T>(url, 'POST', body, undefined, { skipRedirect: true, ...opts }),

  put: <T = any>(url: string, body?: any, opts?: Record<string, any>) =>
    request<T>(url, 'PUT', body, undefined, { skipRedirect: true, ...opts }),

  patch: <T = any>(url: string, body?: any, opts?: Record<string, any>) =>
    request<T>(url, 'PATCH', body, undefined, { skipRedirect: true, ...opts }),

  del: <T = any>(url: string, body?: any, opts?: Record<string, any>) =>
    request<T>(url, 'DELETE', body, undefined, { skipRedirect: true, ...opts }),
};

/** Normalize media URL: if relative, prepend origin */
export function mediaUrl(url: string): string {
  if (!url) return '';
  if (url.startsWith('http')) return url;
  return `${window.location.origin}${url}`;
}
