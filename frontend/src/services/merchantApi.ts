import { apiClient } from './apiClient';

export const merchantApi = {
  list: (params?: Record<string, any>) => apiClient.get('/merchants/', params),
  detail: (id: number) => apiClient.get(`/merchants/${id}/`),
  create: (data: any) => apiClient.post('/merchants/create/', data),
  update: (id: number, data: any) => apiClient.put(`/merchants/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/merchants/${id}/delete/`),
  suspend: (id: number) => apiClient.put(`/merchants/${id}/suspend/`),
  resume: (id: number) => apiClient.put(`/merchants/${id}/resume/`),

  // Applications
  applications: (params?: Record<string, any>) => apiClient.get('/merchants/applications/', params),
  applicationDetail: (id: number) => apiClient.get(`/merchants/applications/${id}/`),
  approveApplication: (id: number, data?: any) => apiClient.put(`/merchants/applications/${id}/approve/`, data),
  rejectApplication: (id: number, data?: any) => apiClient.put(`/merchants/applications/${id}/reject/`, data),

  // Staff
  staff: (merchantId: number, params?: Record<string, any>) => {
    const qs = params ? `?${new URLSearchParams(params).toString()}` : '';
    return apiClient.get(`/merchants/${merchantId}/staff/${qs}`);
  },
  addStaff: (merchantId: number, data: any) => apiClient.post(`/merchants/${merchantId}/staff/add/`, data),
  removeStaff: (merchantId: number, userId: number) => apiClient.delete(`/merchants/${merchantId}/staff/${userId}/remove/`),

  // Categories
  categories: (params?: Record<string, any>) => apiClient.get('/merchants/categories/', params),
  createCategory: (data: any) => apiClient.post('/merchants/categories/create/', data),
  updateCategory: (id: number, data: any) => apiClient.put(`/merchants/categories/${id}/update/`, data),
  deleteCategory: (id: number) => apiClient.delete(`/merchants/categories/${id}/delete/`),
};
