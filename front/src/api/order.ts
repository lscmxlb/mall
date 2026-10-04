import { h5Api } from './client';

export interface OrderItem {
  id: number;
  product_id: number;
  product_name: string;
  quantity: number;
  unit_price: string;
  total_price: string;
  sku?: string;
  product_image?: string;
}

export interface Order {
  id: number;
  order_number: string;
  merchant_name: string;
  status: string;
  order_type: string;
  total_amount: string;
  discount_amount: string;
  final_amount: string;
  items_count: number;
  created_at: string;
  shipping_address?: string;
  notes?: string;
  items?: OrderItem[];
}

export interface OrderPreview {
  items: {
    product_id: number;
    product_name: string;
    quantity: number;
    unit_price: number;
    subtotal: number;
    stock: number;
  }[];
  total_amount: number;
  discount_amount: number;
  final_amount: number;
  coupon?: { id: number; name: string; type: string; discount: number };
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
  create: (data: {
    order_type?: string;
    payment_method: string;
    shipping_address: string;
    billing_address?: string;
    notes?: string;
    city?: string;
    coupon_user_id?: number;
    items: { product_id: number; quantity: number }[];
  }) => h5Api.post<Order>('/api/orders/create/', data),

  // Preview order (calculate price without creating)
  preview: (data: {
    items: { product_id: number; quantity: number }[];
    coupon_user_id?: number;
  }) => h5Api.post<OrderPreview>('/api/orders/preview/', data),

  // Order list
  getList: (params?: { page?: number; page_size?: number; status?: string }) =>
    h5Api.get<{ count: number; page: number; page_size: number; results: Order[] }>('/api/orders/', params),

  // Order detail
  getDetail: (id: number) => h5Api.get<Order>(`/api/orders/${id}/`),

  // Order items detail
  getDetails: (orderId: number) =>
    h5Api.get<OrderItem[]>(`/api/orders/${orderId}/details/`),

  // Cancel order
  cancel: (id: number) => h5Api.post(`/api/orders/${id}/cancel/`),

  // Confirm receipt
  confirm: (id: number) => h5Api.post(`/api/orders/${id}/confirm/`),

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
