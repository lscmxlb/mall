import { apiClient } from './apiClient';

export const fetchBatchOperations = async (): Promise<any[]> => {
  const res = await apiClient.get('/batch/batch-operations/');
  const data = res.data?.results || res.results || res.data || [];
  return Array.isArray(data) ? data : [];
};

export const fetchBatchOperation = async (id: string): Promise<any> => {
  const res = await apiClient.get(`/batch/batch-operations/${id}/`);
  return res.data || res.results || {};
};

export const fetchBatchOperationItems = async (operationId: string): Promise<any[]> => {
  const res = await apiClient.get(`/batch/batch-operations/${operationId}/items/`);
  const data = res.data?.results || res.results || res.data || [];
  return Array.isArray(data) ? data : [];
};

export const deleteBatchOperation = async (id: string): Promise<void> => {
  await apiClient.delete(`/batch/batch-operations/${id}/delete/`);
};
