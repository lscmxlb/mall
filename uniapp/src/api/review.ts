/** 商品评价：发布 / 我的评价 / 商品评价摘要与列表（M5-2） */
import { http } from './client';
import { t } from '@/i18n';

export type ReviewStatus = 'published' | 'hidden' | 'pending_review';

export interface Review {
  id: number;
  user: number;
  user_name: string;
  merchant: number | null;
  merchant_name: string;
  product: number | null;
  product_name: string;
  order: number;
  order_number: string;
  rating: number;
  content: string;
  image_urls: string[];
  status: ReviewStatus;
  status_display: string;
  merchant_reply?: string;
  merchant_reply_at?: string | null;
  like_count: number;
  created_at: string;
}

export interface ReviewListResult {
  count: number;
  page: number;
  page_size: number;
  results: Review[];
}

export interface ProductReviewSummary {
  product_id: number;
  avg_rating: number;
  total_reviews: number;
  rating_distribution: Record<string, number>;
  with_image_count: number;
  recent: Review[];
}

export interface ReviewCreatePayload {
  order: number;
  product: number;
  rating: number;
  content?: string;
  /** MediaFile id 列表 */
  images?: number[];
}

const STATUS_LABELS: Record<string, string> = {
  published: '已发布',
  hidden: '已隐藏',
  pending_review: '待审核',
};

export function reviewStatusLabel(status: string): string {
  const label = STATUS_LABELS[status];
  return label ? t(label) : status;
}

export function starsText(rating: number): string {
  const value = Math.max(0, Math.min(5, Math.round(rating || 0)));
  return '★★★★★'.slice(0, value) + '☆☆☆☆☆'.slice(0, 5 - value);
}

export const reviewApi = {
  /** 发布评价（订单需已完成，提交后待审核） */
  create: (data: ReviewCreatePayload) =>
    http.post<Review>('/api/reviews/create/', data),

  /** 我的评价（含待审核/已隐藏） */
  mine: (params?: { page?: number; page_size?: number; status?: string }) =>
    http.get<ReviewListResult>('/api/reviews/mine/', { data: params }),

  /** 商品评价摘要（均分/总数/星级分布/带图数/最新 3 条，公开） */
  productSummary: (productId: number) =>
    http.get<ProductReviewSummary>(`/api/reviews/product/${productId}/summary/`, {
      auth: false,
    }),

  /** 商品评价列表（公开，仅已发布） */
  productReviews: (productId: number, params?: { page?: number; page_size?: number; rating?: number }) =>
    http.get<ReviewListResult>('/api/reviews/', {
      data: { product: productId, ...(params || {}) },
      auth: false,
    }),

  /** 点赞/取消点赞 */
  like: (id: number) =>
    http.post<{ liked: boolean; like_count: number }>(`/api/reviews/${id}/like/`),
};