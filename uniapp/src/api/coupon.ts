/** 优惠券：领券中心 / 我的券 / 订单可用券匹配（M5-1） */
import { http } from './client';

export type CouponType =
  | 'discount'
  | 'percentage'
  | 'free_shipping'
  | 'gift_buckets'
  | 'new_user'
  | 'share';
export type CouponUserStatus = 'unused' | 'used' | 'expired';

/** 可领取券（Coupon） */
export interface Coupon {
  id: number;
  name: string;
  code: string;
  type: CouponType;
  value: string;
  min_order_amount: string;
  max_discount?: string | null;
  description?: string;
  total_count?: number;
  used_count?: number;
  start_at: string;
  end_at: string;
  status?: string;
}

/** 已领取券（CouponUser），带 coupon_* 冗余字段 */
export interface UserCoupon {
  id: number;
  coupon: number;
  coupon_name: string;
  coupon_code: string;
  coupon_type: CouponType;
  coupon_value: string;
  min_order_amount: string;
  coupon_max_discount?: string | null;
  coupon_description?: string;
  coupon_start_at: string;
  coupon_end_at: string;
  status: CouponUserStatus;
  status_display?: string;
  order?: number | null;
  order_number?: string | null;
  used_at?: string | null;
  created_at: string;
  coupon_gift_buckets?: number;
  coupon_share_enabled?: boolean;
  coupon_share_reward_points?: number;
  share_code?: string;
  is_locked?: boolean;
}

/** 订单可用券（预览返回，金额已按当前订单算好） */
export interface CouponCandidate {
  id: number;
  name: string;
  type: CouponType;
  value: string | number;
  discount: number;
  final_amount: number;
  min_order_amount: number;
  max_discount?: number | null;
  description?: string;
  end_at: string;
}

export interface CouponListResult<T> {
  count: number;
  results: T[];
}

export interface CouponCalculateResult {
  coupon_name: string;
  coupon_type: CouponType;
  order_amount: string | number;
  discount: string | number;
  final_amount: string | number;
}

export const couponApi = {
  /** 领券中心：可领取（未领、未领完、有效期内） */
  available: () => http.get<CouponListResult<Coupon>>('/api/coupons/'),

  /** 领取优惠券 */
  claim: (couponId: number) =>
    http.post<{ message: string; coupon_user: UserCoupon }>(
      `/api/coupons/${couponId}/claim/`,
    ),

  /** 我的优惠券（status：unused/used/expired，缺省全部） */
  my: (status?: CouponUserStatus) =>
    http.get<CouponListResult<UserCoupon>>('/api/coupons/my/', {
      data: status ? { status } : undefined,
    }),

  /** 按订单金额试算抵扣（结算页自选券金额联动兜底） */
  calculate: (couponUserId: number, orderAmount: number) =>
    http.post<CouponCalculateResult>(`/api/coupons/${couponUserId}/calculate/`, {
      order_amount: orderAmount,
    }),

  /** 生成分享码（重复调用返回同一个码） */
  createShare: (couponUserId: number) =>
    http.post<{ code: string }>(`/api/coupons/${couponUserId}/share/`),

  /** 通过分享码领取好友分享的优惠券 */
  claimShare: (code: string) =>
    http.post<{ message: string; coupon_user: UserCoupon }>(
      `/api/coupons/share/${code}/claim/`,
    ),

  /** 兑换赠桶券 */
  redeemGift: (couponUserId: number) =>
    http.post<{ message: string }>(`/api/coupons/${couponUserId}/redeem-gift/`),
};

/** 券面额文案：满减 ¥x / 折扣 x折 / 包邮 */
export function couponValueText(type: CouponType, value: string | number): string {
  if (type === 'percentage') {
    const rate = Number(value);
    return `${(rate * 10).toFixed(1).replace(/\.0$/, '')}折`;
  }
  if (type === 'free_shipping') return '包邮';
  return `¥${Number(value).toFixed(2).replace(/\.00$/, '')}`;
}

/** 使用门槛文案 */
export function couponThresholdText(minOrderAmount: string | number): string {
  const amount = Number(minOrderAmount || 0);
  return amount > 0 ? `满${amount.toFixed(2).replace(/\.00$/, '')}可用` : '无门槛';
}

export function formatDate(value?: string | null): string {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}