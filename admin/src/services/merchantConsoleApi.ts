import { apiClient } from './apiClient';

// 入驻商工作台（P4-5/D8）：/api/merchant/*（单数），行级数据隔离由后端保证
export const merchantConsoleApi = {
  // 我的商品
  products: (params?: Record<string, any>) => apiClient.get('/merchant/products/', params),
  setShelf: (id: number, status: 'on_sale' | 'off_sale') =>
    apiClient.put(`/merchant/products/${id}/shelf/`, { status }),

  // 我的订单（履约单元）
  orders: (params?: Record<string, any>) => apiClient.get('/merchant/orders/', params),
  confirmOrder: (id: number) => apiClient.post(`/merchant/orders/${id}/confirm/`),
  shipOrder: (id: number, remark?: string) =>
    apiClient.post(`/merchant/orders/${id}/ship/`, { remark }),

  // 我的结算单
  settlements: (params?: Record<string, any>) => apiClient.get('/merchant/settlements/', params),
  settlementDetail: (id: number) => apiClient.get(`/merchant/settlements/${id}/`),
};
