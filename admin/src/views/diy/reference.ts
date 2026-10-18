export interface RefProduct {
  id: number;
  title: string;
  price_min?: string;
  price_max?: string;
  featured_image?: { url: string } | null;
}

export interface RefCategory {
  id: number;
  name: string;
  parent_id?: number | null;
}

export interface RefCoupon {
  id: number;
  name: string;
  type: 'discount' | 'percentage' | 'free_shipping';
  value: string;
  min_order_amount: string;
  description?: string;
  end_at?: string;
}

export function couponValueText(coupon: RefCoupon): string {
  if (coupon.type === 'percentage') return `${Number(coupon.value) * 10}折`;
  if (coupon.type === 'free_shipping') return '包邮';
  return `¥${Number(coupon.value)}`;
}
