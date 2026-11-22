import { apiClient } from './apiClient';

export const reviewApi = {
  list: (params?: Record<string, any>) => apiClient.get('/reviews/', params),
  detail: (id: number) => apiClient.get(`/reviews/${id}/`),
  create: (data: any) => apiClient.post('/reviews/create/', data),
  update: (id: number, data: any) => apiClient.put(`/reviews/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/reviews/${id}/delete/`),
  reply: (id: number, data: any) => apiClient.put(`/reviews/${id}/reply/`, data),
  like: (id: number) => apiClient.post(`/reviews/${id}/like/`),
  moderate: (id: number, status: string) => apiClient.post(`/reviews/${id}/moderate/`, { status }),

  // Stats
  merchantStats: (merchantId: number) => apiClient.get(`/reviews/merchant/${merchantId}/stats/`),
  productSummary: (productId: number) => apiClient.get(`/reviews/product/${productId}/summary/`),
  userReviews: (userId: number, params?: Record<string, any>) => apiClient.get(`/reviews/user/${userId}/`, params),
};
