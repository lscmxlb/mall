// M3 通用 B2B 采购销售链 API（价格/账期/采购申请询价/三单匹配/销售/POS/佣金/订阅/营销）
import { apiClient } from './apiClient';

// ---------------------------------------------------------------------------
// 价格与折扣（M3-1）
// ---------------------------------------------------------------------------
export const pricingApi = {
  lists: (params?: Record<string, any>) => apiClient.get('/pricing/lists/', params),
  listDetail: (id: number) => apiClient.get(`/pricing/lists/${id}/`),
  createList: (data: any) => apiClient.post('/pricing/lists/create/', data),
  updateList: (id: number, data: any) => apiClient.put(`/pricing/lists/${id}/`, data),
  deleteList: (id: number) => apiClient.delete(`/pricing/lists/${id}/`),
  versions: (priceListId: number, params?: Record<string, any>) =>
    apiClient.get(`/pricing/lists/${priceListId}/versions/`, params),
  createVersion: (priceListId: number, data: any) =>
    apiClient.post(`/pricing/lists/${priceListId}/versions/create/`, data),
  versionDetail: (id: number) => apiClient.get(`/pricing/versions/${id}/`),
  updateVersion: (id: number, data: any) => apiClient.put(`/pricing/versions/${id}/`, data),
  deleteVersion: (id: number) => apiClient.delete(`/pricing/versions/${id}/`),
  prices: (params?: Record<string, any>) => apiClient.get('/pricing/prices/', params),
  createPrice: (versionId: number, data: any) =>
    apiClient.post(`/pricing/versions/${versionId}/prices/`, data),
  updatePrice: (id: number, data: any) => apiClient.put(`/pricing/prices/${id}/`, data),
  deletePrice: (id: number) => apiClient.delete(`/pricing/prices/${id}/`),
  discountSchemas: (params?: Record<string, any>) =>
    apiClient.get('/pricing/discount-schemas/', params),
  createDiscountSchema: (data: any) =>
    apiClient.post('/pricing/discount-schemas/create/', data),
  updateDiscountSchema: (id: number, data: any) =>
    apiClient.put(`/pricing/discount-schemas/${id}/`, data),
  deleteDiscountSchema: (id: number) => apiClient.delete(`/pricing/discount-schemas/${id}/`),
  breaks: (schemaId: number) => apiClient.get(`/pricing/discount-schemas/${schemaId}/breaks/`),
  createBreak: (schemaId: number, data: any) =>
    apiClient.post(`/pricing/discount-schemas/${schemaId}/breaks/create/`, data),
  updateBreak: (id: number, data: any) => apiClient.put(`/pricing/breaks/${id}/`, data),
  deleteBreak: (id: number) => apiClient.delete(`/pricing/breaks/${id}/`),
  quote: (params: Record<string, any>) => apiClient.get('/pricing/quote/', params),
};

// ---------------------------------------------------------------------------
// 账期（M3-1，挂在财务菜单）
// ---------------------------------------------------------------------------
export const paymentTermApi = {
  list: (params?: Record<string, any>) => apiClient.get('/finance/payment-terms/', params),
  detail: (id: number) => apiClient.get(`/finance/payment-terms/${id}/`),
  create: (data: any) => apiClient.post('/finance/payment-terms/create/', data),
  update: (id: number, data: any) => apiClient.put(`/finance/payment-terms/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/finance/payment-terms/${id}/delete/`),
};

// ---------------------------------------------------------------------------
// 采购申请 / 询价（M3-2）
// ---------------------------------------------------------------------------
export const requisitionApi = {
  list: (params?: Record<string, any>) => apiClient.get('/procurement/requisitions/', params),
  detail: (id: number) => apiClient.get(`/procurement/requisitions/${id}/`),
  create: (data: any) => apiClient.post('/procurement/requisitions/create/', data),
  update: (id: number, data: any) =>
    apiClient.put(`/procurement/requisitions/${id}/update/`, data),
  submit: (id: number) => apiClient.post(`/procurement/requisitions/${id}/submit/`),
  cancel: (id: number, reason?: string) =>
    apiClient.post(`/procurement/requisitions/${id}/cancel/`, { reason }),
  convert: (id: number, data: any) =>
    apiClient.post(`/procurement/requisitions/${id}/convert/`, data),
};

export const rfqApi = {
  list: (params?: Record<string, any>) => apiClient.get('/procurement/rfqs/', params),
  detail: (id: number) => apiClient.get(`/procurement/rfqs/${id}/`),
  create: (data: any) => apiClient.post('/procurement/rfqs/create/', data),
  update: (id: number, data: any) => apiClient.put(`/procurement/rfqs/${id}/update/`, data),
  send: (id: number) => apiClient.post(`/procurement/rfqs/${id}/send/`),
  recordResponse: (id: number, data: any) =>
    apiClient.post(`/procurement/rfqs/${id}/responses/`, data),
  submitResponse: (id: number, responseId: number) =>
    apiClient.post(`/procurement/rfqs/${id}/responses/${responseId}/submit/`),
  compare: (id: number) => apiClient.get(`/procurement/rfqs/${id}/compare/`),
  award: (id: number, responseId: number) =>
    apiClient.post(`/procurement/rfqs/${id}/award/`, { response_id: responseId }),
  convert: (id: number, data?: any) =>
    apiClient.post(`/procurement/rfqs/${id}/convert/`, data || {}),
  cancel: (id: number, reason?: string) =>
    apiClient.post(`/procurement/rfqs/${id}/cancel/`, { reason }),
};

// ---------------------------------------------------------------------------
// 三单匹配 / 批量发票 / 采购退货（M3-3）
// ---------------------------------------------------------------------------
export const procurementMatchApi = {
  get: (invoiceId: number) => apiClient.get(`/procurement/invoices/${invoiceId}/match/`),
  run: (invoiceId: number) => apiClient.post(`/procurement/invoices/${invoiceId}/match/`),
  createReturn: (invoiceId: number, data: any) =>
    apiClient.post(`/procurement/invoices/${invoiceId}/return/`, data),
};

export const invoiceBatchApi = {
  list: (params?: Record<string, any>) => apiClient.get('/procurement/invoice-batches/', params),
  detail: (id: number) => apiClient.get(`/procurement/invoice-batches/${id}/`),
  create: (data: any) => apiClient.post('/procurement/invoice-batches/create/', data),
  complete: (id: number) => apiClient.post(`/procurement/invoice-batches/${id}/complete/`),
  delete: (id: number) => apiClient.delete(`/procurement/invoice-batches/${id}/`),
};

// ---------------------------------------------------------------------------
// 销售报价 / 订单（M3-4）
// ---------------------------------------------------------------------------
export const quotationApi = {
  list: (params?: Record<string, any>) => apiClient.get('/sales/quotations/', params),
  detail: (id: number) => apiClient.get(`/sales/quotations/${id}/`),
  create: (data: any) => apiClient.post('/sales/quotations/create/', data),
  update: (id: number, data: any) => apiClient.put(`/sales/quotations/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/sales/quotations/${id}/delete/`),
  send: (id: number) => apiClient.put(`/sales/quotations/${id}/send/`),
  accept: (id: number) => apiClient.put(`/sales/quotations/${id}/accept/`),
  convert: (id: number, data: any) => apiClient.post(`/sales/quotations/${id}/convert/`, data),
  cancel: (id: number, reason?: string) =>
    apiClient.put(`/sales/quotations/${id}/cancel/`, { reason }),
};

export const salesOrderApi = {
  list: (params?: Record<string, any>) => apiClient.get('/sales/orders/', params),
  detail: (id: number) => apiClient.get(`/sales/orders/${id}/`),
  create: (data: any) => apiClient.post('/sales/orders/create/', data),
  update: (id: number, data: any) => apiClient.put(`/sales/orders/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/sales/orders/${id}/delete/`),
  confirm: (id: number) => apiClient.put(`/sales/orders/${id}/confirm/`),
  deliver: (id: number, data: any) => apiClient.post(`/sales/orders/${id}/deliver/`, data),
  invoice: (id: number, data: any) => apiClient.post(`/sales/orders/${id}/invoice/`, data),
  close: (id: number) => apiClient.put(`/sales/orders/${id}/close/`),
  cancel: (id: number, reason?: string) =>
    apiClient.put(`/sales/orders/${id}/cancel/`, { reason }),
  logs: (id: number) => apiClient.get(`/sales/orders/${id}/logs/`),
};

// ---------------------------------------------------------------------------
// 分期开票计划（M3 遗留第 4 项 → M4 补强）
// ---------------------------------------------------------------------------
export const invoiceScheduleApi = {
  // 台账
  list: (params?: Record<string, any>) => apiClient.get('/sales/invoice-schedules/', params),
  generateDue: (data?: any) =>
    apiClient.post('/sales/invoice-schedules/generate-due/', data || {}),
  generate: (id: number, data?: any) =>
    apiClient.post(`/sales/invoice-schedules/${id}/generate/`, data || {}),
  skip: (id: number, reason?: string) =>
    apiClient.post(`/sales/invoice-schedules/${id}/skip/`, { reason }),
  // 按订单
  forOrder: (orderId: number) =>
    apiClient.get(`/sales/orders/${orderId}/invoice-schedule/`),
  setForOrder: (orderId: number, data: any) =>
    apiClient.post(`/sales/orders/${orderId}/invoice-schedule/set/`, data),
  generateForOrder: (orderId: number, data?: any) =>
    apiClient.post(`/sales/orders/${orderId}/invoice-schedule/generate/`, data || {}),
};

// ---------------------------------------------------------------------------
// 销售退货（M3 补强）
// ---------------------------------------------------------------------------
export const salesReturnApi = {
  list: (params?: Record<string, any>) => apiClient.get('/sales/invoices/', params),
  detail: (id: number) => apiClient.get(`/sales/invoices/${id}/`),
  createReturn: (id: number, data: any) => apiClient.post(`/sales/invoices/${id}/return/`, data),
};

// ---------------------------------------------------------------------------
// POS 收银（M3-5）
// ---------------------------------------------------------------------------
export const posApi = {
  terminals: (params?: Record<string, any>) => apiClient.get('/sales/pos/terminals/', params),
  terminalDetail: (id: number) => apiClient.get(`/sales/pos/terminals/${id}/`),
  createTerminal: (data: any) => apiClient.post('/sales/pos/terminals/create/', data),
  updateTerminal: (id: number, data: any) =>
    apiClient.put(`/sales/pos/terminals/${id}/update/`, data),
  deleteTerminal: (id: number) => apiClient.delete(`/sales/pos/terminals/${id}/delete/`),
  shifts: (params?: Record<string, any>) => apiClient.get('/sales/pos/shifts/', params),
  shiftDetail: (id: number) => apiClient.get(`/sales/pos/shifts/${id}/`),
  openShift: (data: any) => apiClient.post('/sales/pos/shifts/open/', data),
  currentShift: (terminalId: number) =>
    apiClient.get('/sales/pos/shifts/current/', { terminal_id: terminalId }),
  closeShift: (id: number, data: any) => apiClient.post(`/sales/pos/shifts/${id}/close/`, data),
  orders: (params?: Record<string, any>) => apiClient.get('/sales/pos/orders/', params),
  orderDetail: (id: number) => apiClient.get(`/sales/pos/orders/${id}/`),
  checkout: (data: any) => apiClient.post('/sales/pos/orders/checkout/', data),
  orderSync: (id: number) => apiClient.post(`/sales/pos/orders/${id}/sync/`),
  terminalKeys: (id: number) => apiClient.get(`/sales/pos/terminals/${id}/keys/`),
  keyLayouts: (params?: Record<string, any>) =>
    apiClient.get('/sales/pos/key-layouts/', params),
  keyLayoutDetail: (id: number) => apiClient.get(`/sales/pos/key-layouts/${id}/`),
  createKeyLayout: (data: any) => apiClient.post('/sales/pos/key-layouts/create/', data),
  updateKeyLayout: (id: number, data: any) =>
    apiClient.put(`/sales/pos/key-layouts/${id}/update/`, data),
  deleteKeyLayout: (id: number) =>
    apiClient.delete(`/sales/pos/key-layouts/${id}/delete/`),
  gateways: () => apiClient.get('/sales/pos/gateways/'),
  queryPayment: (id: number) => apiClient.post(`/sales/pos/payments/${id}/query/`),
  cancelPayment: (id: number, data?: any) =>
    apiClient.post(`/sales/pos/payments/${id}/cancel/`, data || {}),
};

// ---------------------------------------------------------------------------
// 销售员佣金（M3-6）
// ---------------------------------------------------------------------------
export const commissionRuleApi = {
  list: (params?: Record<string, any>) => apiClient.get('/sales/commission-rules/', params),
  detail: (id: number) => apiClient.get(`/sales/commission-rules/${id}/`),
  create: (data: any) => apiClient.post('/sales/commission-rules/create/', data),
  update: (id: number, data: any) =>
    apiClient.put(`/sales/commission-rules/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/sales/commission-rules/${id}/delete/`),
};

export const commissionRunApi = {
  list: (params?: Record<string, any>) => apiClient.get('/sales/commission-runs/', params),
  detail: (id: number) => apiClient.get(`/sales/commission-runs/${id}/`),
  create: (data: any) => apiClient.post('/sales/commission-runs/create/', data),
  calculate: (id: number) => apiClient.post(`/sales/commission-runs/${id}/calculate/`),
  post: (id: number) => apiClient.post(`/sales/commission-runs/${id}/post/`),
  cancel: (id: number) => apiClient.put(`/sales/commission-runs/${id}/cancel/`),
  delete: (id: number) => apiClient.delete(`/sales/commission-runs/${id}/delete/`),
};

// ---------------------------------------------------------------------------
// 订阅（M3-7 / M4 SLA + 交付）
// ---------------------------------------------------------------------------
export const slaApi = {
  list: (params?: Record<string, any>) => apiClient.get('/sales/service-level-plans/', params),
  detail: (id: number) => apiClient.get(`/sales/service-level-plans/${id}/`),
  create: (data: any) => apiClient.post('/sales/service-level-plans/create/', data),
  update: (id: number, data: any) =>
    apiClient.put(`/sales/service-level-plans/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/sales/service-level-plans/${id}/delete/`),
};

export const subscriptionTypeApi = {
  list: (params?: Record<string, any>) => apiClient.get('/sales/subscription-types/', params),
  detail: (id: number) => apiClient.get(`/sales/subscription-types/${id}/`),
  create: (data: any) => apiClient.post('/sales/subscription-types/create/', data),
  update: (id: number, data: any) =>
    apiClient.put(`/sales/subscription-types/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/sales/subscription-types/${id}/delete/`),
};

export const subscriptionApi = {
  list: (params?: Record<string, any>) => apiClient.get('/sales/subscriptions/', params),
  detail: (id: number) => apiClient.get(`/sales/subscriptions/${id}/`),
  create: (data: any) => apiClient.post('/sales/subscriptions/create/', data),
  update: (id: number, data: any) => apiClient.put(`/sales/subscriptions/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/sales/subscriptions/${id}/delete/`),
  pause: (id: number) => apiClient.post(`/sales/subscriptions/${id}/pause/`),
  resume: (id: number) => apiClient.post(`/sales/subscriptions/${id}/resume/`),
  cancel: (id: number) => apiClient.post(`/sales/subscriptions/${id}/cancel/`),
  bill: (id: number, data?: any) => apiClient.post(`/sales/subscriptions/${id}/bill/`, data || {}),
  billings: (id: number) => apiClient.get(`/sales/subscriptions/${id}/billings/`),
  deliveries: (id: number, params?: Record<string, any>) =>
    apiClient.get(`/sales/subscriptions/${id}/deliveries/`, params),
  createDelivery: (id: number, data: any) =>
    apiClient.post(`/sales/subscriptions/${id}/deliveries/create/`, data),
  deliveryDetail: (id: number) => apiClient.get(`/sales/deliveries/${id}/`),
  updateDelivery: (id: number, data: any) =>
    apiClient.put(`/sales/deliveries/${id}/update/`, data),
  deleteDelivery: (id: number) => apiClient.delete(`/sales/deliveries/${id}/delete/`),
  deliver: (id: number) => apiClient.post(`/sales/deliveries/${id}/deliver/`),
  respond: (id: number) => apiClient.post(`/sales/deliveries/${id}/respond/`),
  resolve: (id: number) => apiClient.post(`/sales/deliveries/${id}/resolve/`),
  review: (id: number) => apiClient.post(`/sales/deliveries/${id}/review/`),
  cancelDelivery: (id: number) => apiClient.post(`/sales/deliveries/${id}/cancel/`),
};

// ---------------------------------------------------------------------------
// 营销渠道 / 战役（M3-8）
// ---------------------------------------------------------------------------
export const channelApi = {
  list: (params?: Record<string, any>) => apiClient.get('/sales/channels/', params),
  detail: (id: number) => apiClient.get(`/sales/channels/${id}/`),
  create: (data: any) => apiClient.post('/sales/channels/create/', data),
  update: (id: number, data: any) => apiClient.put(`/sales/channels/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/sales/channels/${id}/delete/`),
};

export const campaignApi = {
  list: (params?: Record<string, any>) => apiClient.get('/sales/campaigns/', params),
  detail: (id: number) => apiClient.get(`/sales/campaigns/${id}/`),
  create: (data: any) => apiClient.post('/sales/campaigns/create/', data),
  update: (id: number, data: any) => apiClient.put(`/sales/campaigns/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/sales/campaigns/${id}/delete/`),
};