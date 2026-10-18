import { apiClient } from './apiClient';

export const fetchSystemConfigs = async (): Promise<any[]> => {
  const res = await apiClient.get('/batch/system-configs/');
  return res.data?.results || res.data || [];
};

export const fetchSystemConfig = async (key: string): Promise<any> => {
  const res = await apiClient.get(`/batch/system-configs/${key}/`);
  return res.data;
};

export const createSystemConfig = async (config: any): Promise<void> => {
  await apiClient.post('/batch/system-configs/create/', config);
};

export const updateSystemConfig = async (key: string, config: any): Promise<void> => {
  await apiClient.put(`/batch/system-configs/${key}/update/`, config);
};

export const deleteSystemConfig = async (key: string): Promise<void> => {
  await apiClient.delete(`/batch/system-configs/${key}/delete/`);
};

// ========== Config (全局配置) ==========

export const fetchConfigs = async (group?: string): Promise<any[]> => {
  const params = group ? { group } : undefined;
  const res = await apiClient.get('/batch/configs/', params);
  return res.data?.results || res.data || [];
};

export const fetchConfig = async (id: number): Promise<any> => {
  const res = await apiClient.get(`/batch/configs/${id}/`);
  return res.data;
};

export const createConfig = async (config: any): Promise<any> => {
  const res = await apiClient.post('/batch/configs/create/', config);
  return res.data;
};

export const updateConfig = async (id: number, config: any): Promise<any> => {
  const res = await apiClient.put(`/batch/configs/${id}/update/`, config);
  return res.data;
};

export const deleteConfig = async (id: number): Promise<void> => {
  await apiClient.delete(`/batch/configs/${id}/delete/`);
};
