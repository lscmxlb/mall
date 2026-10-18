export interface RefSku {
  id: number;
  price: string;
  original_price?: string | null;
  spec_display?: string;
  is_active?: boolean;
  specs?: { id: number; name: string }[];
}

export interface RefProduct {
  id: number;
  title: string;
  summary?: string;
  price_min?: string;
  price_max?: string;
  featured_image?: { url: string } | null;
  tags?: { id: number; name: string }[];
  skus?: RefSku[];
  status?: string;
  listing_status?: string | null;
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

export function activeSkus(product?: RefProduct): RefSku[] {
  return (product?.skus || []).filter((sku) => sku.is_active !== false);
}

export function productSpecText(product?: RefProduct): string {
  const names: string[] = [];
  activeSkus(product).forEach((sku) => {
    (sku.specs || []).forEach((spec) => {
      if (!names.includes(spec.name)) names.push(spec.name);
    });
  });
  return names.slice(0, 8).join(' / ');
}

export function productOriginalPrice(product?: RefProduct): number {
  const sorted = [...activeSkus(product)].sort(
    (left, right) => Number(left.price) - Number(right.price),
  );
  return Number(sorted[0]?.original_price || 0);
}
