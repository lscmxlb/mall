import { http } from './client';

export const cartApi = {
  /** 加入购物车（需登录） */
  add: (product_id: number, sku_id?: number | null, quantity?: number) =>
    http.post<{ message: string; item_id: number }>('/api/cart/add/', {
      product_id,
      sku_id: sku_id ?? null,
      quantity: quantity ?? 1,
    }),

  /** 购物车商品件数（需登录，用于 tabBar 角标） */
  getCount: () => http.get<{ count: number }>('/api/cart/count/'),
};
