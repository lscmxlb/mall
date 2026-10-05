import { apiClient } from './apiClient';

export const settlementApi = {
  // 结算单
  settlements: (params?: Record<string, any>) => apiClient.get('/settlement/settlements/', params),
  settlementDetail: (id: number) => apiClient.get(`/settlement/settlements/${id}/`),
  // 有 merchant_id 生成单张；否则为全部已通过入驻商批量生成
  generateSettlement: (data: { period_start: string; period_end: string; merchant_id?: number; notes?: string }) =>
    apiClient.post('/settlement/settlements/generate/', data),
  confirmSettlement: (id: number) => apiClient.put(`/settlement/settlements/${id}/confirm/`),
  paySettlement: (id: number) => apiClient.put(`/settlement/settlements/${id}/pay/`),

  // 结算台账流水
  transactions: (params?: Record<string, any>) => apiClient.get('/settlement/transactions/', params),

  // 抽佣规则（集合/详情 REST）
  commissionRules: (params?: Record<string, any>) => apiClient.get('/settlement/commission-rules/', params),
  createCommissionRule: (data: any) => apiClient.post('/settlement/commission-rules/', data),
  updateCommissionRule: (id: number, data: any) => apiClient.put(`/settlement/commission-rules/${id}/`, data),
  deleteCommissionRule: (id: number) => apiClient.delete(`/settlement/commission-rules/${id}/`),
};
