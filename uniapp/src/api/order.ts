import { http } from './client';

export interface OrderItem {
  id: number;
  sku?: number;
  sku_code?: string;
  specs_snapshot?: { type?: string; value?: string }[];
  quantity: number;
  unit_price: string;
  total_price: string;
  product_name: string;
  product_image?: string | null;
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
  status: string;
  status_display?: string;
  order_type: string;
  total_amount: string;
  discount_amount?: string;
  final_amount: string;
  items_count?: number;
  created_at: string;
  notes?: string;
  receiver?: OrderReceiver | null;
  shipping_address?: string;
  items?: OrderItem[];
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
  discount_amount: number;
  final_amount: number;
}

export interface CreateOrderPayload {
  order_type?: string;
  payment_method: string;
  notes?: string;
  receiver: {
    name: string;
    phone: string;
    province: string;
    city: string;
    district: string;
    detail: string;
    postal_code?: string;
  };
  items: { product_id: number; sku_id?: number | null; quantity: number }[];
}

export interface OrderListResult {
  count: number;
  page: number;
  page_size: number;
  results: Order[];
}

export interface PayResult {
  message: string;
  status?: string;
  pay_method?: string;
  pay_params?: Record<string, string>;
  mweb_url?: string;
  order_id?: number;
  debug?: boolean;
}

const STATUS_LABELS: Record<string, string> = {
  pending: '待付款',
  confirmed: '已确认',
  shipped: '已发货',
  delivered: '已完成',
  cancelled: '已取消',
  refunded: '已退款',
};

export function statusLabel(status: string): string {
  return STATUS_LABELS[status] || status;
}

export const orderApi = {
  /** 创建订单（库存下单锁定） */
  create: (data: CreateOrderPayload) => http.post<Order>('/api/orders/create/', data),

  /** 订单预览（金额与库存校验，不创建） */
  preview: (data: {
    items: { product_id: number; sku_id?: number | null; quantity: number }[];
  }) => http.post<OrderPreview>('/api/orders/preview/', data),

  /** 订单列表（可按状态筛选） */
  getList: (params?: { page?: number; page_size?: number; status?: string }) =>
    http.get<OrderListResult>('/api/orders/', { data: params }),

  /** 订单详情（含订单项与收货人快照） */
  getDetail: (id: number) => http.get<Order>(`/api/orders/${id}/`),

  /** 取消订单（后端 PUT，释放锁定库存） */
  cancel: (id: number) => http.put(`/api/orders/${id}/cancel/`),

  /** 确认收货（已发货 → 已完成） */
  complete: (id: number) => http.put(`/api/orders/${id}/complete/`),

  /** 发起支付（微信支付初始化；DEBUG 环境返回模拟参数） */
  pay: (orderId: number, paymentMethod: string) =>
    http.post<PayResult>(`/api/orders/${orderId}/pay/`, { payment_method: paymentMethod }),

  /** 确认支付完成（pending → confirmed，库存销售出库） */
  confirmPay: (orderId: number) =>
    http.post<{ message: string; status?: string; payment_id?: number }>(
      `/api/orders/${orderId}/pay/confirm/`,
    ),
};

/**
 * 一期确认式支付：微信支付初始化后确认支付完成。
 * DEBUG 环境 pay 返回模拟参数（debug=true）直接确认；
 * 真实微信支付（uni.requestPayment）待商户资质就绪后在小程序端启用。
 */
export async function payOrderConfirm(orderId: number): Promise<string> {
  const result = await orderApi.pay(orderId, 'wechat');
  // #ifdef MP-WEIXIN
  if (!result.debug && result.pay_params) {
    await requestWechatPayment(result.pay_params);
  }
  // #endif
  const confirm = await orderApi.confirmPay(orderId);
  return confirm.message || '支付成功';
}

// #ifdef MP-WEIXIN
function requestWechatPayment(params: Record<string, string>): Promise<void> {
  return new Promise((resolve, reject) => {
    uni.requestPayment({
      provider: 'wxpay',
      timeStamp: params.timeStamp,
      nonceStr: params.nonceStr,
      package: params.package,
      signType: params.signType as any,
      paySign: params.paySign,
      success: () => resolve(),
      fail: (err: any) => {
        const msg = String(err?.errMsg || '');
        reject(new Error(msg.includes('cancel') ? '支付已取消' : '支付失败'));
      },
    } as any);
  });
}
// #endif
