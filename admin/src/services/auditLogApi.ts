import { api } from './api';

// 审计日志相关API
export const auditLogApi = {
  list: (params?: Record<string, any>) => api.get('/audit/logs/', params),
  detail: (id: number) => api.get(`/audit/logs/${id}/`),
  clean: () => api.post('/audit/logs/clean/'),
  export: (params?: Record<string, any>) => api.get('/audit/logs/export/', params),
};