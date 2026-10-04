import axios from 'axios';
import { api } from './api';

// 批量操作相关API
export const batchApi = {
  list: () => api.get('/batch/batch-operations/'),
  create: (data: any) => api.post('/batch/batch-operations/create/', data),
  detail: (id: string) => api.get(`/batch/batch-operations/${id}/`),
  update: (id: string, data: any) => api.put(`/batch/batch-operations/${id}/update/`, data),
  delete: (id: string) => api.delete(`/batch/batch-operations/${id}/delete/`),
  items: (operationId: string) => api.get(`/batch/batch-operations/${operationId}/items/`),
};

// 系统配置相关API
export const systemConfigApi = {
  list: () => api.get('/batch/system-configs/'),
  detail: (key: string) => api.get(`/batch/system-configs/${key}/`),
  create: (data: any) => api.post('/batch/system-configs/create/', data),
  update: (key: string, data: any) => api.put(`/batch/system-configs/${key}/update/`, data),
  delete: (key: string) => api.delete(`/batch/system-configs/${key}/delete/`),
};

// 缓存管理相关API
export const cacheApi = {
  list: () => api.get('/batch/cache-entries/'),
  create: (data: any) => api.post('/batch/cache-entries/create/', data),
  detail: (key: string) => api.get(`/batch/cache-entries/${key}/`),
  delete: (key: string) => api.delete(`/batch/cache-entries/${key}/delete/`),
};