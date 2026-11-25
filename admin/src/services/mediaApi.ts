import { apiClient } from './apiClient';

// 自媒体渠道（P4-6/P4-7/D15）：/api/media/<channel>/*（渠道类插件复用 service_plugins 协议）
export const mediaApi = {
  douyinListings: (params?: Record<string, any>) => apiClient.get('/media/douyin/listings/', params),
  douyinSync: (productId: number) => apiClient.post(`/media/douyin/listings/${productId}/sync/`),
  douyinOnSale: (productId: number) => apiClient.post(`/media/douyin/listings/${productId}/on-sale/`),
  douyinOffSale: (productId: number) => apiClient.post(`/media/douyin/listings/${productId}/off-sale/`),

  wechatChannelsListings: (params?: Record<string, any>) => apiClient.get('/media/wechat-channels/listings/', params),
  wechatChannelsSync: (productId: number) => apiClient.post(`/media/wechat-channels/listings/${productId}/sync/`),
  wechatChannelsOnSale: (productId: number) => apiClient.post(`/media/wechat-channels/listings/${productId}/on-sale/`),
  wechatChannelsOffSale: (productId: number) => apiClient.post(`/media/wechat-channels/listings/${productId}/off-sale/`),

  xiaohongshuListings: (params?: Record<string, any>) => apiClient.get('/media/xiaohongshu/listings/', params),
  xiaohongshuSync: (productId: number) => apiClient.post(`/media/xiaohongshu/listings/${productId}/sync/`),
  xiaohongshuOnSale: (productId: number) => apiClient.post(`/media/xiaohongshu/listings/${productId}/on-sale/`),
  xiaohongshuOffSale: (productId: number) => apiClient.post(`/media/xiaohongshu/listings/${productId}/off-sale/`),
};