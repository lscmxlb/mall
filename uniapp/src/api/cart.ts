import { http } from './client';

export interface CartItem {
  id: number;
  product_id: number;
  product_name: string;
  product_image: string | null;
  sku_id: number | null;
  sku_code: string | null;
  sku_specs: string[];
  price: string | null;
  sku_price: string | null;
  quantity: number;
  subtotal: string | null;
}

export interface CartListResult {
  count: number;
  page: number;
  page_size: number;
  results: CartItem[];
}

export const cartApi = {
  /** 加入购物车（需登录） */
  add: (product_id: number, sku_id?: number | null, quantity?: number) =>
    http.post<{ message: string; item_id: number }>('/api/cart/add/', {
      product_id,
      sku_id: sku_id ?? null,
      quantity: quantity ?? 1,
    }),

  /** 购物车明细（需登录） */
  getList: (params?: { page?: number; page_size?: number }) =>
    http.get<CartListResult>('/api/cart/items/', { data: params }),

  /** 修改数量（需登录） */
  update: (item_id: number, quantity: number) =>
    http.post<{ message: string; quantity: number }>('/api/cart/update/', { item_id, quantity }),

  /** 移除单项（需登录） */
  remove: (item_id: number) => http.post('/api/cart/remove/', { item_id }),

  /** 批量移除（需登录） */
  removeBatch: (item_ids: number[]) => http.post('/api/cart/remove_batch/', { item_ids }),

  /** 清空购物车（需登录） */
  clear: () => http.post('/api/cart/clear/', {}),

  /** 购物车商品件数（需登录，用于 tabBar 角标） */
  getCount: () => http.get<{ count: number }>('/api/cart/count/'),
};

/** 购物车行单价（price/sku_price 兜底，无效价返回 0） */
export function cartItemPrice(item: CartItem): number {
  const raw = item.price ?? item.sku_price;
  const price = Number(raw ?? NaN);
  return Number.isFinite(price) ? price : 0;
}

/** 购物车行小计：单价×数量（单价缺失时退回后端 subtotal） */
export function cartItemSubtotal(item: CartItem): number {
  const raw = item.price ?? item.sku_price;
  if (raw !== null && raw !== undefined && raw !== '') {
    const price = Number(raw);
    if (Number.isFinite(price)) {
      return Math.round(price * item.quantity * 100) / 100;
    }
  }
  const subtotal = Number(item.subtotal ?? NaN);
  return Number.isFinite(subtotal) ? subtotal : 0;
}
