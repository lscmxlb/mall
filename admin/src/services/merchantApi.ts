import { apiClient } from './apiClient';

export const merchantApi = {
  list: (params?: Record<string, any>) => apiClient.get('/merchants/', params),
  detail: (id: number) => apiClient.get(`/merchants/${id}/`),
  create: (data: any) => apiClient.post('/merchants/create/', data),
  update: (id: number, data: any) => apiClient.put(`/merchants/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/merchants/${id}/delete/`),

  // 状态机（D8）：待审核 → 已通过/已驳回；已通过 ↔ 已停用
  approve: (id: number, data?: any) => apiClient.post(`/merchants/${id}/approve/`, data),
  reject: (id: number, data?: any) => apiClient.post(`/merchants/${id}/reject/`, data),
  suspend: (id: number, data?: any) => apiClient.post(`/merchants/${id}/suspend/`, data),
  resume: (id: number, data?: any) => apiClient.post(`/merchants/${id}/resume/`, data),

  // 商品归属批量分配（merchant_id=null 表示改回自营）
  assignProducts: (data: { product_ids: number[]; merchant_id: number | null }) =>
    apiClient.post('/merchants/assign-products/', data),

  // 主理人账号开通/重置（P4-5，需 mall:merchant:account）
  bindAccount: (id: number, data: { username: string; password: string }) =>
    apiClient.post(`/merchants/${id}/account/`, data),

  // 素材上传（Logo/营业执照）：content 媒体网关
  uploadMedia: (formData: FormData) => apiClient.post('/content/media/', formData),
};
