import { h5Api } from './client';

export interface OrderItem {
  id: number;
  sku?: number;
  sku_code?: string;
  specs_snapshot?: { type: string; value: string }[];
  quantity: number;
  unit_price: string;
  total_price: string;
  product_name: string;
  product_image?: string;
}

export interface OrderReceiver {
  name: string;
  phone: string;
  province: string;
  city: string;
  district: string;
  detail: string;
  postal_code?: string;
  full_address?: string;
}

export interface Order {
  id: number;
  order_number: string;
  merchant_name?: string;
  channel_code?: string;
  channel_name?: string;
  status: string;
  status_display?: string;
  order_type: string;
  total_amount: string;
  discount_amount: string;
  delivery_fee?: string;
  deposit_amount?: string;
  final_amount: string;
  items_count: number;
  created_at: string;
  receiver?: OrderReceiver | null;
  shipping_address?: string;
  notes?: string;
  items?: OrderItem[];
}

export interface CouponCandidate {
  id: number;
  name: string;
  type: 'discount' | 'percentage' | 'free_shipping';
  value: string | number;
  discount: number;
  final_amount: number;
  min_order_amount: number;
  max_discount?: number | null;
  description?: string;
  end_at: string;
}

export interface WaterQuoteItem {
  product_id: number;
  product_name: string;
  buy_count: number;
  give_buckets: number;
  total_buckets: number;
  expire_days: number;
  deposit_price: string;
  needed_buckets: number;
  deposit_count: number;
}

export interface WaterQuote {
  is_water: boolean;
  delivery_type: number;
  total_buckets: number;
  paid_deposit_buckets: number;
  needed_deposit_buckets: number;
  deposit_count: number;
  deposit_price: string;
  deposit_amount: string;
  delivery_fee: string;
  min_delivery_buckets: number;
  allow_pickup: boolean;
  items: WaterQuoteItem[];
}

export interface OrderPreview {
  items: {
    product_id: number;
    sku_id: number;
    sku_code: string;
    product_name: string;
    quantity: number;
    unit_price: number;
    subtotal: number;
    stock: number;
  }[];
  total_amount: number;
  goods_amount?: number;
  discount_amount: number;
  delivery_fee?: number;
  deposit_amount?: number;
  final_amount: number;
  pay_amount?: number;
  water?: WaterQuote;
  coupon?: { id: number; name: string; type: string; discount: number };
  coupon_candidates?: CouponCandidate[];
  auto_coupon_id?: number | null;
}

export interface CreateOrderPayload {
  order_type?: string;
  payment_method: string;
  channel_code?: string;
  receiver?: {
    name: string;
    phone: string;
    province: string;
    city: string;
    district: string;
    detail: string;
    postal_code?: string;
  };
  notes?: string;
  coupon_user_id?: number;
  delivery_type?: number;
  deposit_count?: number;
  pickup_store_id?: number | null;
  items: { product_id: number; sku_id?: number | null; quantity: number }[];
}

const STATUS_LABELS: Record<string, string> = {
  pending: '待付款',
  confirmed: '已确认',
  shipped: '已发货',
  delivered: '已送达',
  cancelled: '已取消',
  refunded: '已退款',
};

export function getStatusLabel(status: string): string {
  return STATUS_LABELS[status] || status;
}

export const orderApi = {
  // Create order
  create: (data: CreateOrderPayload) => h5Api.post<Order>('/api/orders/create/', data),

  // Preview order (calculate price without creating)
  preview: (data: {
    items: { product_id: number; sku_id?: number | null; quantity: number }[];
    coupon_user_id?: number;
    delivery_type?: number;
    deposit_count?: number;
  }) => h5Api.post<OrderPreview>('/api/orders/preview/', data),

  // Order list
  getList: (params?: { page?: number; page_size?: number; status?: string }) =>
    h5Api.get<{ count: number; page: number; page_size: number; results: Order[] }>('/api/orders/', params),

  // Order detail（含订单项与收货人快照）
  getDetail: (id: number) => h5Api.get<Order>(`/api/orders/${id}/`),

  // Cancel order（后端 PUT，释放锁定库存）
  cancel: (id: number) => h5Api.put(`/api/orders/${id}/cancel/`),

  // Confirm receipt（已发货 → 已送达）
  confirm: (id: number) => h5Api.put(`/api/orders/${id}/complete/`),

  // Repurchase
  repurchase: (id: number) => h5Api.post(`/api/orders/${id}/repurchase/`),

  // Payment
  pay: (orderId: number, paymentMethod: string) =>
    h5Api.post<{
      message: string;
      status?: string;
      pay_method?: string;
      pay_params?: Record<string, string>;
      mweb_url?: string;
      order_id?: number;
      debug?: boolean;
    }>(
      `/api/orders/${orderId}/pay/`,
      { payment_method: paymentMethod }
    ),

  // Confirm payment completion
  confirmPay: (orderId: number) =>
    h5Api.post<{ message: string; status?: string; payment_id?: number }>(
      `/api/orders/${orderId}/pay/confirm/`
    ),

  // Express info
  getExpress: (orderId: number) =>
    h5Api.get(`/api/order/${orderId}/express/`),

  // Order logs
  getLogs: (orderId: number) =>
    h5Api.get(`/api/orders/${orderId}/logs/`),
};
