/** DIY 页面（公开接口 /api/diy/pages/） */
import { http } from './client';

export type DiyComponentType =
  | 'banner'
  | 'image'
  | 'text'
  | 'nav'
  | 'product_grid'
  | 'category_nav'
  | 'menu_products'
  | 'spacer'
  | 'notice'
  | 'countdown'
  | 'video'
  | 'coupon'
  | 'rich_text';

export interface DiyProductCard {
  id: number;
  title: string;
  summary?: string;
  tags?: string[];
  spec_display?: string;
  price_min: string;
  price_max: string;
  original_price?: string;
  featured_image?: { url: string } | null;
}

export interface DiyComponent {
  id: string;
  type: DiyComponentType;
  props: Record<string, any>;
}

export interface DiyPageDetail {
  id: number;
  name: string;
  page_code: string;
  page_type: string;
  preview_image?: string | null;
  publish_at?: string | null;
  components: DiyComponent[];
}

export interface DiyPageSummary {
  id: number;
  name: string;
  page_code: string;
  page_type: string;
  page_type_display?: string;
  preview_image?: string | null;
  status: string;
  publish_at?: string | null;
  updated_at?: string;
}

export const diyApi = {
  /** 已发布页面列表 */
  list: () =>
    http.get<{ count: number; results: DiyPageSummary[] }>('/api/diy/pages/', {
      auth: false,
    }),

  /** 页面详情（含实时商品/分类/优惠券数据） */
  detail: (pageCode: string) =>
    http.get<DiyPageDetail>(`/api/diy/pages/${encodeURIComponent(pageCode)}/`, {
      auth: false,
    }),
};
