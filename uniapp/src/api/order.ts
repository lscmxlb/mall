import { http } from './client';
import { t } from '@/i18n';

export interface OrderItem {
  id: number;
  product?: { id: number; title?: string } | null;
  sku?: number;
  sku_code?: string;
  specs_snapshot?: { type?: string; value?: string }[];
  quantity: number;
  unit_price: string;
  total_price: string;
  product_name: string;
  product_image?: string | null;
}

/** 当前用户在该订单上的评价摘要（订单详情返回） */
export interface OrderReviewBrief {
  id: number;
  status: string;
  status_display: string;
  rating: number;
}

/** 当前用户在该订单上的最新售后摘要（订单详情返回） */
export interface OrderAftersaleBrief {
  id: number;
  type: string;
  type_display: string;
  amount: string;
  status: string;
  status_display: string;
  created_at: string;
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

export interface OrderContract {
  id: number;
  contract_no: string;
  title: string;
  status: string;
  status_label?: string;
  sign_url?: string;
  signer_name?: string;
  signer_phone?: string;
  signed_at?: string | null;
  created_at: string;
}

export interface OrderStore {
  store_id: number;
  store_name: string;
  store_code: string;
  phone: string;
  business_hours: string;
  address: string;
  pickup_code: string;
  pickup_status: 'pending' | 'ready' | 'picked_up' | 'cancelled' | string;
  pickup_status_display: string;
  contact_name: string;
  contact_phone: string;
  remark?: string;
  ready_at?: string | null;
  picked_up_at?: string | null;
}

export interface Order {
  id: number;
  order_number: string;
  status: string;
  status_display?: string;
  order_type: string;
  channel_code?: string;
  channel_name?: string;
  total_amount: string;
  discount_amount?: string;
  delivery_fee?: string;
  deposit_amount?: string;
  final_amount: string;
  items_count?: number;
  created_at: string;
  notes?: string;
  receiver?: OrderReceiver | null;
  shipping_address?: string;
  store?: OrderStore | null;
  items?: OrderItem[];
  contract?: OrderContract | null;
  review?: OrderReviewBrief | null;
  aftersale?: OrderAftersaleBrief | null;
}

export interface PayChannel {
  code: string;
  name: string;
  enabled: boolean;
}

export interface PreviewCoupon {
  id: number;
  name: string;
  type: string;
  discount: number;
}

/** 订单可用券（预览返回，amount 已按当前订单试算） */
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
  coupon?: PreviewCoupon | { error: string } | null;
  coupon_candidates?: CouponCandidate[];
  auto_coupon_id?: number | null;
}

export interface CreateOrderPayload {
  order_type?: string;
  payment_method: string;
  notes?: string;
  /** 商城渠道必填；门店渠道可不传 */
  receiver?: {
    name: string;
    phone: string;
    province: string;
    city: string;
    district: string;
    detail: string;
    postal_code?: string;
  };
  items: { product_id: number; sku_id?: number | null; quantity: number }[];
  coupon_user_id?: number | null;
  /** 1=网点自提 / 2=配送上门（默认） */
  delivery_type?: number;
  /** 本单缴纳押金桶数 */
  deposit_count?: number;
  pickup_store_id?: number | null;
  /** mall=商城（默认）/ store=门店自提 */
  channel_code?: 'mall' | 'store';
  store_id?: number;
  contact_name?: string;
  contact_phone?: string;
  pickup_remark?: string;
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
  channel?: 'plugin' | 'legacy';
}

export interface SyncPayResult {
  message: string;
  paid: boolean;
  status?: string;
  trade_state?: string;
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
  return STATUS_LABELS[status] ? t(STATUS_LABELS[status]) : status;
}

export const orderApi = {
  /** 创建订单（库存下单锁定） */
  create: (data: CreateOrderPayload) => http.post<Order>('/api/orders/create/', data),

  /** 订单预览（金额与库存校验，不创建） */
  preview: (data: {
    items: { product_id: number; sku_id?: number | null; quantity: number }[];
    coupon_user_id?: number | null;
    delivery_type?: number;
    deposit_count?: number;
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

  /** 发起支付（scene：mp=小程序 / h5=外部浏览器；DEBUG 环境返回模拟参数） */
  pay: (orderId: number, paymentMethod: string, scene: 'mp' | 'h5' = 'mp') =>
    http.post<PayResult>(`/api/orders/${orderId}/pay/`, {
      payment_method: paymentMethod,
      scene,
    }),

  /** 可用支付通道（按店铺插件开通状态实时下发） */
  payChannels: () =>
    http.get<{ results: PayChannel[] }>('/api/orders/pay-channels/'),

  /** 支付结果同步（插件通道查单落账；未开通插件时调试环境确认式回退） */
  syncPay: (orderId: number, paymentMethod = 'wechat') =>
    http.post<SyncPayResult>(`/api/orders/${orderId}/pay/sync/`, {
      payment_method: paymentMethod,
    }),

  /** 确认支付完成（旧确认式通道；插件通道请使用 syncPay） */
  confirmPay: (orderId: number) =>
    http.post<{ message: string; status?: string; payment_id?: number }>(
      `/api/orders/${orderId}/pay/confirm/`,
    ),
};

/**
 * 确认式支付：发起支付 → （小程序/H5 调起微信支付）→ sync 查单落账。
 * DEBUG 环境 pay 返回模拟参数（debug=true），sync 走插件 mock 或旧通道确认式回退，直接落账；
 * 真实支付（uni.requestPayment / H5 跳转）在商户资质就绪后启用。
 * paymentMethod：wechat=微信支付（可回退旧通道）/ yspay=银盛支付（仅插件通道）。
 */
export async function payOrderConfirm(
  orderId: number,
  paymentMethod: 'wechat' | 'yspay' = 'wechat',
): Promise<string> {
  let scene: 'mp' | 'h5' = 'mp';
  // #ifdef H5
  scene = 'h5';
  // #endif
  const result = await orderApi.pay(orderId, paymentMethod, scene);
  // #ifdef MP-WEIXIN
  if (!result.debug && result.pay_params) {
    await requestWechatPayment(result.pay_params);
  }
  // #endif
  // #ifdef H5
  if (!result.debug && result.mweb_url) {
    window.location.href = result.mweb_url;
    return t('已跳转完成支付');
  }
  // #endif
  const sync = await orderApi.syncPay(orderId, paymentMethod);
  return sync.message || t('支付成功');
}

/**
 * 选择支付通道：按店铺开通状态拉取可用通道，仅一个时直接返回，多个时弹原生选择器。
 * 返回 null 表示用户取消选择；通道接口异常时回退微信支付。
 */
export async function pickPayChannel(): Promise<'wechat' | 'yspay' | null> {
  let channels: PayChannel[] = [];
  try {
    const res = await orderApi.payChannels();
    channels = (res.results || []).filter((c) => c.enabled);
  } catch {
    channels = [{ code: 'wechat', name: '微信支付', enabled: true }];
  }
  if (!channels.length) {
    uni.showToast({ title: t('暂无可用的支付通道'), icon: 'none' });
    return null;
  }
  if (channels.length === 1) {
    return channels[0].code as 'wechat' | 'yspay';
  }
  return new Promise((resolve) => {
    uni.showActionSheet({
      itemList: channels.map((c) => c.name),
      success: (res) =>
        resolve(((channels[res.tapIndex] || {}).code as 'wechat' | 'yspay') || null),
      fail: () => resolve(null),
    });
  });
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
        reject(new Error(msg.includes('cancel') ? t('支付已取消') : t('支付失败')));
      },
    } as any);
  });
}
// #endif
