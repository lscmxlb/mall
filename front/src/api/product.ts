import { h5Api } from './client';
import { type Review } from './review';

export interface Sku {
  id: number;
  code: string;
  price: string;
  original_price?: string | null;
  cost?: string;
  weight?: string | null;
  barcode?: string;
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
  slug: string;
  summary?: string;
  content?: string;
  status: string;
  price_min: string;
  price_max: string;
  stock: number;
  has_specs?: boolean;
  material_type?: string;
  material_type_display?: string;
  is_featured?: boolean;
  featured_image?: { id: number; url: string; title?: string };
  categories?: any[];
  tags?: any[];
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

export interface SpecType {
  id: number;
  name: string;
  values: string[];
}

export const productApi = {
  // Product list (paginated)
  getList: (params?: {
    page?: number;
    page_size?: number;
    q?: string;
    title?: string;
    category_id?: number;
    min_price?: number;
    max_price?: number;
    ordering?: string;
  }) => h5Api.get<{ count: number; page: number; page_size: number; results: Product[] }>('/api/products/', params),

  // Product detail
  getDetail: (id: number) => h5Api.get<Product>(`/api/products/${id}/`),

  // Product images
  getImages: (id: number) => h5Api.get<ProductImage[]>(`/api/products/${id}/images/`),

  // Product spec types
  getSpecTypes: (id: number) => h5Api.get<SpecType[]>(`/api/products/${id}/spec-types/`),

  // Categories (tree)
  getCategories: () => h5Api.get<any[]>('/api/products/categories/'),

  // Reviews for a product
  getReviews: (id: number, params?: { page?: number; page_size?: number }) =>
    h5Api.get<{ count: number; results: Review[] }>(`/api/reviews/`, { product_id: id, ...params }),

  // Toggle favorite
  toggleFavor: (product_id: number) =>
    h5Api.post('/api/products/favor/toggle/', { product_id }),

  // My favorites
  getFavorites: (params?: { page?: number; page_size?: number }) =>
    h5Api.get<{ count: number; results: Product[] }>('/api/products/favors/', params),

  // Browse history
  getBrowseHistory: (params?: { page?: number; page_size?: number }) =>
    h5Api.get<{ count: number; results: Product[] }>('/api/interaction/browse/history/', params),

  // Clear browse history
  clearBrowseHistory: () => h5Api.post('/api/interaction/browse/history/clear/'),

  // Hot search terms
  getHotSearch: () => h5Api.get<string[]>('/api/interaction/search/hot/'),

  // Search history
  getSearchHistory: () => h5Api.get<string[]>('/api/interaction/search/history/'),

  // Clear search history
  clearSearchHistory: () => h5Api.post('/api/interaction/search/history/clear/'),
};

export { mediaUrl } from './client';
