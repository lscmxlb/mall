import { apiClient } from './apiClient';

export const settlementApi = {
  // Settlements
  settlements: (params?: Record<string, any>) => apiClient.get('/settlement/settlements/', params),
  settlementDetail: (id: number) => apiClient.get(`/settlement/settlements/${id}/`),
  generateSettlement: (data: any) => apiClient.post('/settlement/settlements/generate/', data),
  confirmSettlement: (id: number) => apiClient.put(`/settlement/settlements/${id}/confirm/`),
  paySettlement: (id: number) => apiClient.put(`/settlement/settlements/${id}/pay/`),

  // Transactions
  transactions: (params?: Record<string, any>) => apiClient.get('/settlement/transactions/', params),

  // Commission Rules
  commissionRules: (params?: Record<string, any>) => apiClient.get('/settlement/commission-rules/', params),
  commissionRuleDetail: (id: number) => apiClient.get(`/settlement/commission-rules/${id}/`),
  createCommissionRule: (data: any) => apiClient.post('/settlement/commission-rules/create/', data),
  updateCommissionRule: (id: number, data: any) => apiClient.put(`/settlement/commission-rules/${id}/update/`, data),
  deleteCommissionRule: (id: number) => apiClient.delete(`/settlement/commission-rules/${id}/delete/`),
};
