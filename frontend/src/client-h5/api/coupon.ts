import { h5Api } from './client';

export interface Coupon {
  id: number;
  name: string;
  type: 'discount' | 'percentage' | 'free_shipping';
  value: number;
  min_order_amount?: number;
  max_discount?: number;
  start_at?: string;
  end_at?: string;
  status?: string;
}

export const couponApi = {
  // Available coupons
  getList: () => h5Api.get<Coupon[]>('/api/coupons/'),

  // Claim a coupon
  claim: (couponId: number) =>
    h5Api.post(`/api/coupons/${couponId}/claim/`),

  // My coupons
  getMyCoupons: (params?: { status?: string; page?: number; page_size?: number }) =>
    h5Api.get<{ count: number; results: Coupon[] }>('/api/coupons/my/', params),

  // Calculate discount
  calculate: (couponUserId: number, orderAmount: number) =>
    h5Api.post(`/api/coupons/${couponUserId}/calculate/`, { order_amount: orderAmount }),
};
