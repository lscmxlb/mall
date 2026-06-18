import { h5Api } from './client';

export interface CartItem {
  id: number;
  product_id: number;
  product_name: string;
  product_image: string;
  price: string;
  sku_id: number | null;
  sku_specs: any[];
  quantity: number;
  subtotal: string;
}

export const cartApi = {
  // Cart items
  getList: (params?: { page?: number; page_size?: number }) =>
    h5Api.get<{ count: number; page: number; page_size: number; results: CartItem[] }>('/api/cart/items/', params),

  // Add to cart
  add: (product_id: number, sku_id?: number | null, quantity?: number) =>
    h5Api.post('/api/cart/add/', { product_id, sku_id: sku_id || null, quantity: quantity || 1 }),

  // Update quantity
  update: (item_id: number, quantity: number) =>
    h5Api.post('/api/cart/update/', { item_id, quantity }),

  // Remove item
  remove: (item_id: number) =>
    h5Api.post('/api/cart/remove/', { item_id }),

  // Batch remove
  removeBatch: (item_ids: number[]) =>
    h5Api.post('/api/cart/remove_batch/', { item_ids }),

  // Clear cart
  clear: () => h5Api.post('/api/cart/clear/', {}),

  // Cart item count
  getCount: () => h5Api.get<{ count: number }>('/api/cart/count/'),
};
