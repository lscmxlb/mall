import { apiClient } from './apiClient';

// 自媒体渠道（P4-6/D15）：/api/media/douyin/*（渠道类插件复用 service_plugins 协议）
export const mediaApi = {
  douyinListings: (params?: Record<string, any>) => apiClient.get('/media/douyin/listings/', params),
  douyinSync: (productId: number) => apiClient.post(`/media/douyin/listings/${productId}/sync/`),
  douyinOnSale: (productId: number) => apiClient.post(`/media/douyin/listings/${productId}/on-sale/`),
  douyinOffSale: (productId: number) => apiClient.post(`/media/douyin/listings/${productId}/off-sale/`),
};
