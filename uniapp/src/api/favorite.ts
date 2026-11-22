/** 我的收藏（对接 /api/products/favors/ 与 /api/products/favor/toggle/） */
import { http } from './client';

export interface FavoriteItem {
  id: number;
  product_id: number;
  product_name: string;
  product_price: string;
  product_image: string;
  created_at: string;
}

export interface FavoriteListResult {
  results: FavoriteItem[];
}

export interface FavoriteToggleResult {
  action: 'added' | 'removed';
  message: string;
}

export const favoriteApi = {
  /** 收藏列表（当前登录用户，按收藏时间倒序） */
  list: () => http.get<FavoriteListResult>('/api/products/favors/'),

  /** 切换收藏：已收藏则取消，未收藏则添加 */
  toggle: (productId: number) =>
    http.post<FavoriteToggleResult>('/api/products/favor/toggle/', { product_id: productId }),
};
