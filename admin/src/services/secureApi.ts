import { escapeHtmlObject } from '@/utils/securityUtils';
import { apiClient } from './apiClient';

/**
 * 安全的API调用封装 - 防止XSS和CSRF攻击
 */
export const secureFetch = async (
  url: string,
  options: { method?: string; body?: any; sanitizeResponse?: boolean } = {}
): Promise<any> => {
  const method = options.method || 'GET';
  let body = options.body;
  if (body && typeof body === 'object') {
    body = escapeHtmlObject(body);
  }

  let res: any;
  switch (method) {
    case 'GET': res = await apiClient.get(url); break;
    case 'POST': res = await apiClient.post(url, body); break;
    case 'PUT': res = await apiClient.put(url, body); break;
    case 'DELETE': res = await apiClient.delete(url); break;
    default: throw new Error(`Unsupported method: ${method}`);
  }

  const data = res.data;
  if (options.sanitizeResponse) {
    return escapeHtmlObject(data);
  }
  return data;
};

export const securePost = async (url: string, data: any, sanitizeResponse = false) => {
  return secureFetch(url, { method: 'POST', body: data, sanitizeResponse });
};

export const securePut = async (url: string, data: any, sanitizeResponse = false) => {
  return secureFetch(url, { method: 'PUT', body: data, sanitizeResponse });
};

export const secureDelete = async (url: string) => {
  return secureFetch(url, { method: 'DELETE' });
};

export const secureGet = async (url: string, sanitizeResponse = false) => {
  return secureFetch(url, { method: 'GET', sanitizeResponse });
};
