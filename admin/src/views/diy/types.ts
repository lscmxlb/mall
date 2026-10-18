export type ComponentType =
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

export interface DiyComponent {
  id: string;
  type: ComponentType;
  props: Record<string, any>;
}

export interface DiyPage {
  id: number;
  name: string;
  page_code: string;
  page_type: 'home' | 'activity' | 'custom';
  page_type_display?: string;
  components: DiyComponent[];
  published_components: DiyComponent[];
  component_count?: number;
  published_component_count?: number;
  status: 'draft' | 'published' | 'offline';
  status_display?: string;
  preview_image?: string;
  publish_at?: string | null;
  sort_order: number;
  created_at?: string;
  updated_at?: string;
}

export interface ComponentMeta {
  label: string;
  icon: string;
  group: string;
}

export const COMPONENT_META: Record<ComponentType, ComponentMeta> = {
  banner: { label: '轮播图', icon: '🖼️', group: '基础组件' },
  image: { label: '单图', icon: '🏞️', group: '基础组件' },
  text: { label: '文本', icon: '📝', group: '基础组件' },
  nav: { label: '图标导航', icon: '🧭', group: '基础组件' },
  spacer: { label: '辅助空白', icon: '⬜', group: '基础组件' },
  product_grid: { label: '商品橱窗', icon: '🛍️', group: '商品与营销' },
  category_nav: { label: '分类导航', icon: '🗂️', group: '商品与营销' },
  menu_products: { label: '分类点单', icon: '🧋', group: '商品与营销' },
  coupon: { label: '优惠券', icon: '🎫', group: '商品与营销' },
  countdown: { label: '倒计时', icon: '⏰', group: '商品与营销' },
  notice: { label: '公告条', icon: '📢', group: '商品与营销' },
  video: { label: '视频', icon: '🎬', group: '商品与营销' },
  rich_text: { label: '富文本', icon: '📄', group: '内容' },
};

export const COMPONENT_GROUPS = ['基础组件', '商品与营销', '内容'];

export function uid(): string {
  return `c${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
}

function defaultProps(type: ComponentType): Record<string, any> {
  switch (type) {
    case 'banner':
      return { items: [{ image: '', title: '', link: '' }], height: 160, radius: 12 };
    case 'image':
      return { image: '', link: '', alt: '', bg_color: '' };
    case 'text':
      return {
        content: '点击右侧面板编辑文本内容',
        align: 'left',
        color: '#333333',
        bg_color: '',
        font_size: 16,
        padding: 12,
      };
    case 'nav':
      return { items: [{ title: '入口', icon: '📌', link: '' }], columns: 4, bg_color: '#ffffff' };
    case 'product_grid':
      return { title: '商品橱窗', product_ids: [], columns: 2, show_price: true };
    case 'category_nav':
      return { title: '分类导航', category_ids: [], columns: 4 };
    case 'menu_products':
      return {
        groups: [
          {
            category_id: null,
            title: '',
            subtitle: '本店必点，口碑推荐',
            badge: '',
            icon: '🔥',
            product_ids: [],
          },
        ],
        show_description: true,
        show_tags: true,
        show_original_price: true,
        height: 520,
        bg_color: '#f5f6f7',
      };
    case 'spacer':
      return { height: 20, bg_color: '' };
    case 'notice':
      return {
        text: '公告内容',
        icon: '📢',
        link: '',
        bg_color: '#fff7e6',
        color: '#fa8c16',
      };
    case 'countdown': {
      const end = new Date(Date.now() + 24 * 3600 * 1000);
      return {
        title: '活动倒计时',
        end_time: end.toISOString(),
        bg_color: '#ff4d4f',
        text_color: '#ffffff',
      };
    }
    case 'video':
      return { title: '', url: '', poster: '' };
    case 'coupon':
      return { title: '优惠券领取', coupon_ids: [], columns: 1 };
    case 'rich_text':
      return { html: '<p>请输入富文本内容</p>' };
    default:
      return {};
  }
}

export function newComponent(type: ComponentType): DiyComponent {
  return { id: uid(), type, props: defaultProps(type) };
}

export const ALIGN_OPTIONS = [
  { label: '左对齐', value: 'left' },
  { label: '居中', value: 'center' },
  { label: '右对齐', value: 'right' },
];

export const PAGE_TYPE_OPTIONS = [
  { label: '首页', value: 'home' },
  { label: '活动页', value: 'activity' },
  { label: '自定义页', value: 'custom' },
];
