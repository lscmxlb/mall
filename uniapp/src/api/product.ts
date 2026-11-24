import { API_BASE_URL, http } from './client';

export interface Sku {
  id: number;
  code: string;
  price: string;
  original_price?: string | null;
  specs: { id: number; name: string }[];
  spec_display: string;
  stock: number;
  is_active: boolean;
}

export interface ProductParam {
  name: string;
  value: string;
}

export interface WaterProductConfig {
  id: number;
  water_type: number;
  water_type_display?: string;
  is_bucket_deposit: boolean;
  deposit_price: string;
  buy_count: number;
  give_buckets: number;
  total_buckets: number;
  expire_days: number;
  delivery_fee: string;
  delivery_fee_once: boolean;
  min_delivery_buckets: number;
  credit_amount: string;
  allow_pickup: boolean;
  status: boolean;
}

export interface Product {
  id: number;
  title: string;
  slug?: string;
  summary?: string;
  content?: string;
  status: string;
  price_min: string;
  price_max: string;
  stock: number;
  has_specs?: boolean;
  material_type_display?: string;
  is_featured?: boolean;
  featured_image?: { id: number; url: string; title?: string } | null;
  categories?: { id: number; name: string }[];
  skus?: Sku[];
  video_url?: string;
  share_image_url?: string;
  origin?: string;
  manufacturer?: string;
  approval_number?: string;
  batch_number?: string;
  params?: ProductParam[];
  service_tags?: string[];
  weight?: string | null;
  dimensions?: string | null;
  uom_name?: string;
  min_order_quantity?: number;
  water_config?: WaterProductConfig | null;
}

export interface ProductImage {
  id: number;
  image?: { id: number; url: string; title?: string };
  is_primary?: boolean;
}

export interface Category {
  id: number;
  name: string;
  slug?: string;
  children?: Category[];
}

export interface Paged<T> {
  count: number;
  page: number;
  page_size: number;
  results: T[];
}

export interface ProductListParams {
  page?: number;
  page_size?: number;
  q?: string;
  category_id?: number;
  ordering?: string;
  min_price?: number;
  max_price?: number;
}

/** 相对路径媒体资源补全为完整地址 */
export function mediaUrl(url?: string | null): string {
  if (!url) return '';
  if (url.startsWith('http')) return url;
  return `${API_BASE_URL}${url}`;
}

/** 价格展示：去掉多余小数位 */
export function formatPrice(value?: string | number | null): string {
  const num = Number(value ?? 0);
  if (Number.isNaN(num)) return '0';
  return num.toFixed(2);
}

export const productApi = {
  /** 商品列表（公开）：支持分页/搜索/分类/排序 */
  getList: (params?: ProductListParams) =>
    http.get<Paged<Product>>('/api/products/', { data: params, auth: false }),

  /** 商品详情（公开） */
  getDetail: (id: number) =>
    http.get<Product>(`/api/products/${id}/`, { auth: false }),

  /** 商品图片列表（公开） */
  getImages: (id: number) =>
    http.get<ProductImage[]>(`/api/products/${id}/images/`, { auth: false }),

  /** 分类树（公开） */
  getCategories: () =>
    http.get<Category[] | { results: Category[] }>('/api/products/categories/', { auth: false }),
};
