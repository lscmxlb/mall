import { h5Api } from './client';

export interface Coupon {
  id: number;
  name: string;
  type: 'discount' | 'percentage' | 'free_shipping' | 'gift_buckets' | 'new_user' | 'share';
  value: number;
  min_order_amount?: number;
  max_discount?: number;
  start_at?: string;
  end_at?: string;
  status?: string;
}

/** 已领取券（CouponUser，字段以 coupon_* 冗余返回） */
export interface UserCoupon {
  id: number;
  coupon: number;
  coupon_name: string;
  coupon_code: string;
  coupon_type: Coupon['type'];
  coupon_value: string;
  min_order_amount: string;
  coupon_max_discount?: string | null;
  coupon_description?: string;
  coupon_start_at: string;
  coupon_end_at: string;
  coupon_gift_buckets?: number;
  coupon_share_enabled?: boolean;
  coupon_share_reward_points?: number;
  share_code?: string;
  is_locked?: boolean;
  status: 'unused' | 'used' | 'expired';
  status_display?: string;
  order_number?: string | null;
  used_at?: string | null;
  created_at: string;
}

export const couponApi = {
  // Available coupons
  getList: () => h5Api.get<{ count: number; results: Coupon[] }>('/api/coupons/'),

  // Claim a coupon
  claim: (couponId: number) =>
    h5Api.post(`/api/coupons/${couponId}/claim/`),

  // My coupons
  getMyCoupons: (params?: { status?: string; page?: number; page_size?: number }) =>
    h5Api.get<{ count: number; results: UserCoupon[] }>('/api/coupons/my/', params),

  // Calculate discount
  calculate: (couponUserId: number, orderAmount: number) =>
    h5Api.post(`/api/coupons/${couponUserId}/calculate/`, { order_amount: orderAmount }),

  // Share / gift buckets
  createShare: (couponUserId: number) =>
    h5Api.post<{ code: string; claimed: boolean }>(`/api/coupons/${couponUserId}/share/`),
  claimShare: (code: string) =>
    h5Api.post(`/api/coupons/share/${code}/claim/`),
  redeemGift: (couponUserId: number) =>
    h5Api.post(`/api/coupons/${couponUserId}/redeem-gift/`),
};
