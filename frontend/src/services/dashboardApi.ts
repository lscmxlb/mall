import { apiClient } from './apiClient';

export const dashboardApi = {
  // Platform dashboard (superuser only)
  platformOverview: (params?: Record<string, any>) => apiClient.get('/data-visualization/dashboard/platform/overview/', params),
  platformOrderTrend: (params?: Record<string, any>) => apiClient.get('/data-visualization/dashboard/platform/order-trend/', params),
  platformRevenueTrend: (params?: Record<string, any>) => apiClient.get('/data-visualization/dashboard/platform/revenue-trend/', params),
  platformMerchantRanking: (params?: Record<string, any>) => apiClient.get('/data-visualization/dashboard/platform/merchant-ranking/', params),
  platformCategoryDistribution: (params?: Record<string, any>) => apiClient.get('/data-visualization/dashboard/platform/category-distribution/', params),
  platformCityDistribution: (params?: Record<string, any>) => apiClient.get('/data-visualization/dashboard/platform/city-distribution/', params),

  // Merchant dashboard
  merchantOverview: (merchantId: number, params?: Record<string, any>) => apiClient.get(`/data-visualization/dashboard/merchant/${merchantId}/overview/`, params),
  merchantOrderTrend: (merchantId: number, params?: Record<string, any>) => apiClient.get(`/data-visualization/dashboard/merchant/${merchantId}/order-trend/`, params),
  merchantRevenueTrend: (merchantId: number, params?: Record<string, any>) => apiClient.get(`/data-visualization/dashboard/merchant/${merchantId}/revenue-trend/`, params),
  merchantRatingTrend: (merchantId: number, params?: Record<string, any>) => apiClient.get(`/data-visualization/dashboard/merchant/${merchantId}/rating-trend/`, params),
  merchantReviewResponseRate: (merchantId: number) => apiClient.get(`/data-visualization/dashboard/merchant/${merchantId}/review-response-rate/`),
};
