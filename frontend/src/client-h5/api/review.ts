import { h5Api } from './client';

export interface Review {
  id: number;
  rating: number;
  content: string;
  image_urls?: string[];
  user_name?: string;
  user?: number;
  created_at: string;
  merchant_reply?: string;
}

export interface AftersaleItem {
  id: number;
  order_id: number;
  order_number: string;
  type: 'only_refund' | 'return_refund';
  amount: string;
  reason: string;
  images: string[];
  status: string;
  created_at: string;
}

export const reviewApi = {
  // Get reviews for a product
  getList: (params?: { product_id?: number; page?: number; page_size?: number }) =>
    h5Api.get<{ count: number; results: Review[] }>('/api/reviews/', params),

  // Submit review
  create: (data: {
    order_id: number;
    product_id: number;
    rating: number;
    content: string;
    images?: number[];
  }) => h5Api.post('/api/reviews/create/', data),

  // Like review
  like: (id: number) => h5Api.post(`/api/reviews/${id}/like/`),

  // ---- Aftersale ----
  apply: (data: {
    order_id: number;
    type: 'only_refund' | 'return_refund';
    amount: number;
    reason: string;
    images?: string[];
  }) => h5Api.post('/api/aftersale/apply/', data),

  getAftersaleList: (params?: { page?: number; page_size?: number; status?: string }) =>
    h5Api.get<{ count: number; results: AftersaleItem[] }>('/api/aftersale/list/', params),

  getAftersaleDetail: (id: number) =>
    h5Api.get<AftersaleItem>(`/api/aftersale/${id}/`),

  cancelAftersale: (aftersale_id: number) =>
    h5Api.post('/api/aftersale/cancel/', { aftersale_id }),
};
