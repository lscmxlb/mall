/** 线下门店渠道（D16）：门店自提选店 / 门店商品 / 自提下单 */
import { http } from './client';
import type { Sku } from './product';

export interface StoreInfo {
  id: number;
  name: string;
  code: string;
  phone: string;
  province: string;
  city: string;
  district: string;
  address: string;
  business_hours: string;
  status: string;
  status_display?: string;
  is_pickup_point: boolean;
  full_address?: string;
}

export interface StoreProduct {
  id: number;
  product_id: number;
  title: string;
  summary?: string;
  has_specs: boolean;
  price_min: string;
  price_max: string;
  stock: number;
  featured_image?: { url: string } | null;
  listing_status?: string;
  skus: Sku[];
}

export interface StoreListResult {
  results: StoreInfo[];
  count: number;
}

export interface StoreDetailResult {
  store: StoreInfo;
  products: StoreProduct[];
}

export interface StoreProductDetailResult {
  store: StoreInfo;
  product: StoreProduct;
}

export const storeApi = {
  /** 营业中门店（可按城市/是否自提筛选） */
  list: (params?: { city?: string; pickup?: boolean }) =>
    http.get<StoreListResult>('/api/store/list/', {
      data: {
        ...(params?.city ? { city: params.city } : {}),
        ...(params?.pickup ? { pickup: '1' } : {}),
      },
      auth: false,
    }),

  /** 门店详情 + 在售商品 */
  detail: (storeId: number) =>
    http.get<StoreDetailResult>(`/api/store/${storeId}/`, { auth: false }),

  /** 门店单一商品（自提结算：SKU/库存） */
  product: (storeId: number, productId: number) =>
    http.get<StoreProductDetailResult>(`/api/store/${storeId}/products/${productId}/`, {
      auth: false,
    }),
};
