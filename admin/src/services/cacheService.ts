import { apiClient } from './apiClient';

export const fetchCacheEntries = async (): Promise<any[]> => {
  const res = await apiClient.get('/batch/cache-entries/');
  return res.data?.results || res.data || [];
};

export const fetchCacheEntry = async (key: string): Promise<any> => {
  const res = await apiClient.get(`/batch/cache-entries/${key}/`);
  return res.data;
};

export const createCacheEntry = async (entry: any): Promise<void> => {
  await apiClient.post('/batch/cache-entries/', entry);
};

export const deleteCacheEntry = async (key: string): Promise<void> => {
  await apiClient.delete(`/batch/cache-entries/${key}/delete/`);
};
