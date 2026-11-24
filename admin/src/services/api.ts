// API configuration - domain-specific API services
import { apiClient } from './apiClient';

export const API_BASE_URL = '/api';

export const api = {
  get: async (url: string, params?: Record<string, any>) => {
    const res = await apiClient.get(url, params);
    return res.data;
  },
  post: async (url: string, data?: any) => {
    const res = await apiClient.post(url, data);
    return res.data;
  },
  put: async (url: string, data?: any) => {
    const res = await apiClient.put(url, data);
    return res.data;
  },
  delete: async (url: string) => {
    const res = await apiClient.delete(url);
    return res.data;
  },
};

// Product API
export const productApi = {
  list: (params?: Record<string, any>) => apiClient.get('/products/', params),
  detail: (id: number) => apiClient.get(`/products/${id}/`),
  create: (data: any) => apiClient.post('/products/create/', data),
  update: (id: number, data: any) => apiClient.put(`/products/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/products/${id}/delete/`),
  // 商城 listing（P4-1）
  shelfOnSale: (id: number) => apiClient.post(`/products/${id}/listing/on-sale/`),
  shelfOffSale: (id: number) => apiClient.post(`/products/${id}/listing/off-sale/`),
  updateListing: (id: number, data: { is_featured?: boolean; sort_order?: number }) =>
    apiClient.put(`/products/${id}/listing/`, data),
  getProductImages: (id: number) => apiClient.get(`/products/${id}/images/`),
  createProductImage: (productId: number, data: { media_id: number; is_primary?: boolean; sort_order?: number }) =>
    apiClient.post(`/products/${productId}/images/create/`, data),
  updateProductImage: (productId: number, imageId: number, data: { is_primary?: boolean; sort_order?: number }) =>
    apiClient.put(`/products/${productId}/images/${imageId}/update/`, data),
  deleteProductImage: (productId: number, imageId: number) =>
    apiClient.delete(`/products/${productId}/images/${imageId}/delete/`),
  uploadMedia: (formData: FormData) => apiClient.post('/content/media/', formData),
  // 参数模板（商品详情「从模板带入」）
  paramsTemplates: () => apiClient.get('/products/params-templates/'),
};

// 水业务商品配置
export const waterProductConfigApi = {
  list: (params?: Record<string, any>) => apiClient.get('/water/product-configs/', params),
  create: (data: any) => apiClient.post('/water/product-configs/', data),
  update: (id: number, data: any) => apiClient.put(`/water/product-configs/${id}/`, data),
};

// Order API
export const orderApi = {
  list: (params?: Record<string, any>) => apiClient.get('/orders/', params),
  detail: (id: number) => apiClient.get(`/orders/${id}/`),
  create: (data: any) => apiClient.post('/orders/create/', data),
  update: (id: number, data: any) => apiClient.put(`/orders/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/orders/${id}/delete/`),
  getOrderItems: (orderId: number) => apiClient.get(`/orders/${orderId}/items/`),
  createOrderItem: (orderId: number, data: any) => apiClient.post(`/orders/${orderId}/items/`, data),
  getOrderLogs: (orderId: number) => apiClient.get(`/orders/${orderId}/logs/`),
  // 渠道
  channels: () => apiClient.get('/orders/channels/'),
  // Status transitions（状态机，PUT）
  confirm: (id: number) => apiClient.put(`/orders/${id}/confirm/`),
  complete: (id: number) => apiClient.put(`/orders/${id}/complete/`),
  cancel: (id: number) => apiClient.put(`/orders/${id}/cancel/`),
  transition: (id: number, status: string, reason?: string) =>
    apiClient.put(`/orders/${id}/transition/`, { status, reason }),
  // Payments
  payments: (orderId?: number) => {
    const url = orderId ? `/orders/${orderId}/payments/` : '/orders/payments/';
    return apiClient.get(url);
  },
  createPayment: (data: any) => apiClient.post('/orders/payments/create/', data),
  // Refunds
  refunds: (params?: Record<string, any>) => apiClient.get('/orders/refunds/', params),
  createRefund: (data: any) => apiClient.post('/orders/refunds/', data),
  approveRefund: (id: number) => apiClient.put(`/orders/refunds/${id}/approve/`),
  rejectRefund: (id: number) => apiClient.put(`/orders/refunds/${id}/reject/`),
  // 电子合同（PLG-5：大鸿签）
  getContract: (orderId: number) => apiClient.get(`/orders/${orderId}/contract/`),
  createContract: (orderId: number, data: any) => apiClient.post(`/orders/${orderId}/contract/create/`, data),
  syncContract: (orderId: number) => apiClient.post(`/orders/${orderId}/contract/sync/`),
  revokeContract: (orderId: number) => apiClient.post(`/orders/${orderId}/contract/revoke/`),
};

// User API
export const userApi = {
  list: (params?: Record<string, any>) => apiClient.get('/users/', params),
  detail: (id: number) => apiClient.get(`/users/${id}/`),
  create: (data: any) => apiClient.post('/users/create/', data),
  update: (id: number, data: any) => apiClient.put(`/users/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/users/${id}/delete/`),
};

// Article API
export const articleApi = {
  list: (params?: Record<string, any>) => apiClient.get('/articles/', params),
  detail: (id: number) => apiClient.get(`/articles/${id}/`),
  create: (data: any) => apiClient.post('/articles/', data),
  update: (id: number, data: any) => apiClient.put(`/articles/${id}/`, data),
  delete: (id: number) => apiClient.delete(`/articles/${id}/`),
  getArticleComments: (articleId: number, params?: Record<string, any>) =>
    apiClient.get(`/articles/${articleId}/comments/`, params),
  updateCommentStatus: (id: number, status: 'approved' | 'rejected' | 'pending') =>
    apiClient.patch(`/articles/comments/${id}/status/`, { status }),
  deleteComment: (id: number) => apiClient.delete(`/articles/comments/${id}/delete/`),
};

// Role API
export const roleApi = {
  list: (params?: Record<string, any>) => apiClient.get('/roles/', params),
  detail: (id: number) => apiClient.get(`/roles/${id}/`),
  create: (data: any) => apiClient.post('/roles/', data),
  update: (id: number, data: any) => apiClient.put(`/roles/${id}/`, data),
  delete: (id: number) => apiClient.delete(`/roles/${id}/`),
  updateScope: (id: number, data: { data_scope?: string; org_ids?: number[]; dept_ids?: number[] }) =>
    apiClient.put(`/roles/${id}/scope/`, data),
};

// 组织 / 部门（数据权限双维归属）
export const orgApi = {
  list: (params?: Record<string, any>) => apiClient.get('/roles/orgs/', params),
  create: (data: any) => apiClient.post('/roles/orgs/create/', data),
  update: (id: number, data: any) => apiClient.put(`/roles/orgs/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/roles/orgs/${id}/delete/`),
};

export const deptApi = {
  list: (params?: Record<string, any>) => apiClient.get('/roles/depts/', params),
  create: (data: any) => apiClient.post('/roles/depts/create/', data),
  update: (id: number, data: any) => apiClient.put(`/roles/depts/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/roles/depts/${id}/delete/`),
};

// 计量单位 / 币种汇率（spec §4.5/§4.6）
export const uomApi = {
  list: (params?: Record<string, any>) => apiClient.get('/common/uoms/', params),
  create: (data: any) => apiClient.post('/common/uoms/create/', data),
  update: (id: number, data: any) => apiClient.put(`/common/uoms/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/common/uoms/${id}/delete/`),
  conversions: (params?: Record<string, any>) => apiClient.get('/common/uom-conversions/', params),
  createConversion: (data: any) => apiClient.post('/common/uom-conversions/create/', data),
  deleteConversion: (id: number) => apiClient.delete(`/common/uom-conversions/${id}/delete/`),
};

export const currencyApi = {
  list: (params?: Record<string, any>) => apiClient.get('/common/currencies/', params),
  create: (data: any) => apiClient.post('/common/currencies/create/', data),
  update: (id: number, data: any) => apiClient.put(`/common/currencies/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/common/currencies/${id}/delete/`),
  rates: (params?: Record<string, any>) => apiClient.get('/common/conversion-rates/', params),
  createRate: (data: any) => apiClient.post('/common/conversion-rates/create/', data),
  deleteRate: (id: number) => apiClient.delete(`/common/conversion-rates/${id}/delete/`),
  convert: (params: Record<string, any>) => apiClient.get('/common/fx/convert/', params),
};

export const accountingApi = {
  accounts: (params?: Record<string, any>) => apiClient.get('/accounting/accounts/', params),
  createAccount: (data: any) => apiClient.post('/accounting/accounts/create/', data),
  updateAccount: (id: number, data: any) => apiClient.put(`/accounting/accounts/${id}/`, data),
  deleteAccount: (id: number) => apiClient.delete(`/accounting/accounts/${id}/`),
  schemas: (params?: Record<string, any>) => apiClient.get('/accounting/schemas/', params),
  createSchema: (data: any) => apiClient.post('/accounting/schemas/create/', data),
  updateSchema: (id: number, data: any) => apiClient.put(`/accounting/schemas/${id}/`, data),
  deleteSchema: (id: number) => apiClient.delete(`/accounting/schemas/${id}/`),
  schemaDefaults: (id: number) => apiClient.get(`/accounting/schemas/${id}/defaults/`),
  saveSchemaDefaults: (id: number, defaults: Record<string, number>) =>
    apiClient.put(`/accounting/schemas/${id}/defaults/`, { defaults }),
  bootstrapSchema: (id: number) => apiClient.post(`/accounting/schemas/${id}/bootstrap/`, {}),
  periods: (params?: Record<string, any>) => apiClient.get('/accounting/periods/', params),
  ensurePeriodYear: (year: number) => apiClient.post('/accounting/periods/ensure-year/', { year }),
  periodAction: (id: number, action: 'close' | 'reopen' | 'permanently_close') =>
    apiClient.post(`/accounting/periods/${id}/action/`, { action }),
  setPeriodControl: (id: number, data: { doc_type: string; status: 'open' | 'closed' }) =>
    apiClient.post(`/accounting/periods/${id}/controls/`, data),
  journals: (params?: Record<string, any>) => apiClient.get('/accounting/journals/', params),
  journalDetail: (id: number) => apiClient.get(`/accounting/journals/${id}/`),
  createJournal: (data: any) => apiClient.post('/accounting/journals/create/', data),
  updateJournal: (id: number, data: any) => apiClient.put(`/accounting/journals/${id}/`, data),
  deleteJournal: (id: number) => apiClient.delete(`/accounting/journals/${id}/`),
  journalAction: (id: number, action: string) =>
    apiClient.post(`/accounting/journals/${id}/action/`, { action }),
  repostJournal: (id: number) => apiClient.post(`/accounting/journals/${id}/repost/`),
  copyJournal: (id: number, data: { schema: number; post?: boolean }) =>
    apiClient.post(`/accounting/journals/${id}/copy/`, data),
  journalBatches: () => apiClient.get('/accounting/journal-batches/'),
  createJournalBatch: (data: any) => apiClient.post('/accounting/journal-batches/create/', data),
  invoices: (params?: Record<string, any>) => apiClient.get('/accounting/invoices/', params),
  invoiceDetail: (id: number) => apiClient.get(`/accounting/invoices/${id}/`),
  createInvoice: (data: any) => apiClient.post('/accounting/invoices/create/', data),
  updateInvoice: (id: number, data: any) => apiClient.put(`/accounting/invoices/${id}/`, data),
  deleteInvoice: (id: number) => apiClient.delete(`/accounting/invoices/${id}/`),
  invoiceAction: (id: number, action: string) =>
    apiClient.post(`/accounting/invoices/${id}/action/`, { action }),
  repostInvoice: (id: number) => apiClient.post(`/accounting/invoices/${id}/repost/`),
  ledgerSummary: (params?: Record<string, any>) => apiClient.get('/accounting/ledger/summary/', params),
  ledgerLines: (params?: Record<string, any>) => apiClient.get('/accounting/ledger/lines/', params),
  // 报表与结账（M1-6）
  trialBalance: (params?: Record<string, any>) => apiClient.get('/accounting/reports/trial-balance/', params),
  balanceSheet: (params?: Record<string, any>) => apiClient.get('/accounting/reports/balance-sheet/', params),
  incomeStatement: (params?: Record<string, any>) =>
    apiClient.get('/accounting/reports/income-statement/', params),
  cashFlow: (params?: Record<string, any>) => apiClient.get('/accounting/reports/cash-flow/', params),
  cashFlowItems: () => apiClient.get('/accounting/cash-flow/items/'),
  cashFlowMappings: (params?: Record<string, any>) => apiClient.get('/accounting/cash-flow/mappings/', params),
  saveCashFlowMappings: (items: any[]) => apiClient.put('/accounting/cash-flow/mappings/', { items }),
  closePeriodWithChecks: (id: number) => apiClient.post(`/accounting/periods/${id}/closing/`, {}),
  yearEndClose: (year: number) => apiClient.post('/accounting/year-end/', { year }),
  // 期末调汇 / 预算 / 分摊（M1-8）
  fxRevaluation: (id: number, dryRun = false) =>
    apiClient.post(`/accounting/periods/${id}/fx-revaluation/`, { dry_run: dryRun }),
  budgets: (params?: Record<string, any>) => apiClient.get('/accounting/budgets/', params),
  budgetDetail: (id: number) => apiClient.get(`/accounting/budgets/${id}/`),
  createBudget: (data: any) => apiClient.post('/accounting/budgets/create/', data),
  updateBudget: (id: number, data: any) => apiClient.put(`/accounting/budgets/${id}/`, data),
  deleteBudget: (id: number) => apiClient.delete(`/accounting/budgets/${id}/`),
  budgetAction: (id: number, action: 'activate' | 'close' | 'reopen') =>
    apiClient.post(`/accounting/budgets/${id}/action/`, { action }),
  budgetExecution: (id: number) => apiClient.get(`/accounting/budgets/${id}/execution/`),
  budgetAlerts: (id: number, params?: Record<string, any>) =>
    apiClient.get(`/accounting/budgets/${id}/alerts/`, params),
  distributions: (params?: Record<string, any>) => apiClient.get('/accounting/distributions/', params),
  distributionDetail: (id: number) => apiClient.get(`/accounting/distributions/${id}/`),
  createDistribution: (data: any) => apiClient.post('/accounting/distributions/create/', data),
  updateDistribution: (id: number, data: any) => apiClient.put(`/accounting/distributions/${id}/`, data),
  deleteDistribution: (id: number) => apiClient.delete(`/accounting/distributions/${id}/`),
  distributionAction: (id: number, action: 'execute' | 'reset') =>
    apiClient.post(`/accounting/distributions/${id}/action/`, { action }),
};

export const staffApi = {
  list: (params?: Record<string, any>) => apiClient.get('/roles/staff/', params),
  updateScope: (userId: number, data: { org_id?: number | null; department_id?: number | null }) =>
    apiClient.put(`/roles/staff/${userId}/scope/`, data),
};

// Re-export domain APIs
export * from './merchantApi';
export * from './settlementApi';
export * from './reviewApi';
export * from './dashboardApi';
export * from './auditLogApi';

// SKU API
export const skuApi = {
  getSpecTypes: (productId: number) => apiClient.get(`/products/${productId}/spec-types/`),
  addSpecType: (productId: number, data: any) => apiClient.post(`/products/${productId}/spec-types/`, data),
  deleteSpecType: (specTypeId: number) => apiClient.delete(`/products/spec-types/${specTypeId}/`),
  getSpecValues: (specTypeId: number) => apiClient.get(`/spec-values/${specTypeId}/`),
  addSpecValue: (specTypeId: number, data: any) => apiClient.post(`/products/spec-values/${specTypeId}/create/`, data),
  deleteSpecValue: (specValueId: number) => apiClient.delete(`/products/spec-values/${specValueId}/delete/`),
  getSkus: (productId: number) => apiClient.get(`/products/${productId}/skus/`),
  saveSku: (productId: number, data: any) => apiClient.post(`/products/${productId}/skus/save/`, data),
  deleteSku: (skuId: number) => apiClient.delete(`/products/skus/${skuId}/`),
  updateSkuInventory: (skuId: number, data: any) => apiClient.post(`/products/skus/${skuId}/inventory/`, data),
};

// Cart API
export const cartApi = {
  list: (params?: Record<string, any>) => apiClient.get('/cart/items/', params),
  add: (data: {product_id: number; sku_id?: number; quantity?: number}) => apiClient.post('/cart/add/', data),
  update: (item_id: number, quantity: number) => apiClient.post('/cart/update/', {item_id, quantity}),
  remove: (item_id: number) => apiClient.post('/cart/remove/', {item_id}),
  removeBatch: (item_ids: number[]) => apiClient.post('/cart/remove_batch/', {item_ids}),
  clear: () => apiClient.post('/cart/clear/', {}),
  count: () => apiClient.get('/cart/count/'),
};

// Aftersale API
export const aftersaleApi = {
  apply: (data: any) => apiClient.post('/aftersale/apply/', data),
  list: (params?: Record<string, any>) => apiClient.get('/aftersale/list/', params),
  detail: (id: number) => apiClient.get(`/aftersale/${id}/`),
  cancel: (id: number) => apiClient.post('/aftersale/cancel/', {aftersale_id: id}),
  adminAudit: (id: number, action: string, reason?: string) => apiClient.post('/admin/aftersale/audit/', {aftersale_id: id, action, reason}),
  confirmReturn: (id: number, reason?: string) => apiClient.post('/admin/aftersale/confirm_return/', {aftersale_id: id, reason}),
};

// Admin API
export const adminApi = {
  listUsers: (params?: Record<string, any>) => apiClient.get('/admin/users/', params),
  getUser: (id: number) => apiClient.get(`/admin/users/${id}/`),
  updateUser: (id: number, data: any) => apiClient.put(`/admin/users/${id}/update/`, data),
  toggleStatus: (id: number) => apiClient.post(`/admin/users/${id}/toggle_status/`, {}),
  getDashboard: () => apiClient.get('/admin/dashboard/'),
  listAddresses: (userId: number) => apiClient.get(`/admin/users/${userId}/addresses/`),
  createAddress: (userId: number, data: any) => apiClient.post(`/admin/users/${userId}/addresses/create/`, data),
  updateAddress: (userId: number, addressId: number, data: any) => apiClient.put(`/admin/users/${userId}/addresses/${addressId}/update/`, data),
  deleteAddress: (userId: number, addressId: number) => apiClient.delete(`/admin/users/${userId}/addresses/${addressId}/delete/`),
};

// Brand API
export const brandApi = {
  listCategories: () => apiClient.get('/brand/categories/'),
  createCategory: (data: any) => apiClient.post('/brand/categories/create/', data),
  listBrands: (params?: Record<string, any>) => apiClient.get('/brand/list/', params),
  createBrand: (data: any) => apiClient.post('/brand/create/', data),
  updateBrand: (id: number, data: any) => apiClient.put(`/brand/${id}/update/`, data),
  deleteBrand: (id: number) => apiClient.delete(`/brand/${id}/delete/`),
};

// Warehouse API
export const warehouseApi = {
  list: () => apiClient.get('/warehouse/list/'),
  create: (data: any) => apiClient.post('/warehouse/create/', data),
  update: (id: number, data: any) => apiClient.put(`/warehouse/${id}/update/`, data),
  listGoods: (params?: Record<string, any>) => apiClient.get('/warehouse/goods/', params),
  updateGoods: (id: number, data: any) => apiClient.put(`/warehouse/goods/${id}/update/`, data),
  // 手动调整（增量，经流水写入口）
  adjustGoods: (data: { sku_id: number; warehouse_id: number; change_quantity: number; remark?: string }) =>
    apiClient.post('/warehouse/goods/adjust/', data),
  // 库存流水
  movements: (params?: Record<string, any>) => apiClient.get('/warehouse/movements/', params),

  // --- M2-2 出入库单 ---
  inouts: (params?: Record<string, any>) => apiClient.get('/warehouse/inouts/', params),
  inoutDetail: (id: number) => apiClient.get(`/warehouse/inouts/${id}/`),
  createInout: (data: any) => apiClient.post('/warehouse/inouts/create/', data),
  updateInout: (id: number, data: any) => apiClient.put(`/warehouse/inouts/${id}/update/`, data),
  completeInout: (id: number) => apiClient.post(`/warehouse/inouts/${id}/complete/`),
  inoutAction: (id: number, action: string) => apiClient.post(`/warehouse/inouts/${id}/action/${action}/`),
  createInoutConfirm: (id: number, data: any) => apiClient.post(`/warehouse/inouts/${id}/confirm/`, data),
  inoutConfirms: (params?: Record<string, any>) => apiClient.get('/warehouse/inout-confirms/', params),
  completeInoutConfirm: (id: number) => apiClient.post(`/warehouse/inout-confirms/${id}/complete/`),

  // --- M2-2 盘点单 ---
  inventories: (params?: Record<string, any>) => apiClient.get('/warehouse/inventories/', params),
  inventoryDetail: (id: number) => apiClient.get(`/warehouse/inventories/${id}/`),
  createInventory: (data: any) => apiClient.post('/warehouse/inventories/create/', data),
  updateInventoryLines: (id: number, data: any) => apiClient.put(`/warehouse/inventories/${id}/lines/`, data),
  completeInventory: (id: number) => apiClient.post(`/warehouse/inventories/${id}/complete/`),
  inventoryAction: (id: number, action: string) => apiClient.post(`/warehouse/inventories/${id}/action/${action}/`),

  // --- M2-2 调拨单 ---
  movementDocs: (params?: Record<string, any>) => apiClient.get('/warehouse/movements/docs/', params),
  movementDocDetail: (id: number) => apiClient.get(`/warehouse/movements/docs/${id}/`),
  createMovementDoc: (data: any) => apiClient.post('/warehouse/movements/docs/create/', data),
  completeMovementDoc: (id: number) => apiClient.post(`/warehouse/movements/docs/${id}/complete/`),
  movementDocAction: (id: number, action: string) =>
    apiClient.post(`/warehouse/movements/docs/${id}/action/${action}/`),

  // --- M2 主数据 ---
  locators: (params?: Record<string, any>) => apiClient.get('/warehouse/locators/', params),
  createLocator: (data: any) => apiClient.post('/warehouse/locators/', data),
  updateLocator: (id: number, data: any) => apiClient.put(`/warehouse/locators/${id}/update/`, data),
  lots: (params?: Record<string, any>) => apiClient.get('/warehouse/lots/', params),
  createLot: (data: any) => apiClient.post('/warehouse/lots/', data),
  attributeSets: () => apiClient.get('/warehouse/attribute-sets/'),
  createAttributeSet: (data: any) => apiClient.post('/warehouse/attribute-sets/', data),
  attributeInstances: (params?: Record<string, any>) => apiClient.get('/warehouse/attribute-instances/', params),
  createAttributeInstance: (data: any) => apiClient.post('/warehouse/attribute-instances/', data),

  // --- M2-3 成本 / M2-7 估值 ---
  costs: (params?: Record<string, any>) => apiClient.get('/warehouse/costs/', params),
  costDetails: (params?: Record<string, any>) => apiClient.get('/warehouse/cost-details/', params),
  costReference: () => apiClient.get('/warehouse/cost-reference/'),
  valuation: (params?: Record<string, any>) => apiClient.get('/warehouse/valuation/', params),

  // --- M2-5 补货 ---
  replenishRules: (params?: Record<string, any>) => apiClient.get('/warehouse/replenish/', params),
  saveReplenishRule: (data: any) => apiClient.post('/warehouse/replenish/', data),
  deleteReplenishRule: (id: number) => apiClient.delete(`/warehouse/replenish/${id}/`),
  runReplenish: (data?: any) => apiClient.post('/warehouse/replenish/run/', data || {}),
  replenishSuggestions: (params?: Record<string, any>) =>
    apiClient.get('/warehouse/replenish-suggestions/', params),
  updateReplenishSuggestion: (id: number, data: { status: string }) =>
    apiClient.put(`/warehouse/replenish-suggestions/${id}/`, data),

  // --- M2-4 追溯 ---
  traceLot: (id: number) => apiClient.get(`/warehouse/trace/lot/${id}/`),
  traceSerial: (serialNo: string) => apiClient.get('/warehouse/trace/serial/', { serial_no: serialNo }),
  traceDocument: (docNo: string) => apiClient.get('/warehouse/trace/document/', { doc_no: docNo }),

  // --- M2-6 仓库科目映射 ---
  accounts: (params?: Record<string, any>) => apiClient.get('/warehouse/accounts/', params),
  createAccount: (data: any) => apiClient.post('/warehouse/accounts/', data),
};

// Express API
export const expressApi = {
  list: () => apiClient.get('/express/list/'),
  listAdmin: () => apiClient.get('/express/admin/list/'),
  create: (data: any) => apiClient.post('/express/admin/create/', data),
  update: (id: number, data: any) => apiClient.put(`/express/admin/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/express/admin/${id}/delete/`),
};

// Notifications API
export const notificationApi = {
  listSms: (params?: Record<string, any>) => apiClient.get('/notifications/sms/', params),
  listEmail: (params?: Record<string, any>) => apiClient.get('/notifications/email/', params),
};

// User P1 API (Integral, Address, Platform)
export const userP1Api = {
  getIntegralBalance: () => apiClient.get('/users/integral/balance/'),
  getIntegralLogs: (params?: Record<string, any>) => apiClient.get('/users/integral/logs/', params),
  getAddresses: () => apiClient.get('/users/addresses/'),
  createAddress: (data: any) => apiClient.post('/users/address/create/', data),
  updateAddress: (id: number, data: any) => apiClient.put(`/users/address/${id}/update/`, data),
  deleteAddress: (id: number) => apiClient.delete(`/users/address/${id}/delete/`),
  getPlatforms: () => apiClient.get('/users/platforms/'),
  unbindPlatform: (data: any) => apiClient.post('/users/platform/unbind/', data),
};

// Products P1 API (SpecTemplate, ParamsTemplate, Favor)
export const productsP1Api = {
  listSpecTemplates: () => apiClient.get('/products/spec-templates/'),
  createSpecTemplate: (data: any) => apiClient.post('/products/spec-templates/create/', data),
  deleteSpecTemplate: (id: number) => apiClient.delete(`/products/spec-templates/${id}/delete/`),
  listParamsTemplates: () => apiClient.get('/products/params-templates/'),
  createParamsTemplate: (data: any) => apiClient.post('/products/params-templates/create/', data),
  deleteParamsTemplate: (id: number) => apiClient.delete(`/products/params-templates/${id}/delete/`),
  listFavors: () => apiClient.get('/products/favors/'),
  toggleFavor: (data: any) => apiClient.post('/products/favor/toggle/', data),
};

// Orders P1 API
export const ordersP1Api = {
  getOrderDetails: (orderId: number) => apiClient.get(`/orders/orders/${orderId}/details/`),
  getOrderAddress: (orderId: number) => apiClient.get(`/orders/orders/${orderId}/address/`),
  listInventoryLogs: (params?: Record<string, any>) => apiClient.get('/orders/inventory-logs/', params),
  listPayRequests: (params?: Record<string, any>) => apiClient.get('/orders/pay-requests/', params),
};

// Config API
export const configApi = {
  list: (params?: Record<string, any>) => apiClient.get('/batch/config/', params),
  create: (data: any) => apiClient.post('/batch/config/create/', data),
  update: (id: number, data: any) => apiClient.put(`/batch/config/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/batch/config/${id}/delete/`),
  getPublic: () => apiClient.get('/batch/config/public/'),
};

// Display API (P2 - Slides, Navigation, QuickNav)
export const displayApi = {
  listSlides: () => apiClient.get('/display/slides/'),
  listSlidesAdmin: () => apiClient.get('/display/admin/slides/'),
  createSlide: (data: any) => apiClient.post('/display/admin/slides/create/', data),
  updateSlide: (id: number, data: any) => apiClient.put(`/display/admin/slides/${id}/update/`, data),
  deleteSlide: (id: number) => apiClient.delete(`/display/admin/slides/${id}/delete/`),
  listNavigation: (params?: Record<string, any>) => apiClient.get('/display/navigation/', params),
  listNavigationAdmin: () => apiClient.get('/display/admin/navigation/'),
  createNavigation: (data: any) => apiClient.post('/display/admin/navigation/create/', data),
  updateNavigation: (id: number, data: any) => apiClient.put(`/display/admin/navigation/${id}/update/`, data),
  deleteNavigation: (id: number) => apiClient.delete(`/display/admin/navigation/${id}/delete/`),
  listQuickNav: () => apiClient.get('/display/quick-nav/'),
};

// Interaction API (P2 - Search, Browse, Messages)
export const interactionApi = {
  recordSearch: (data: any) => apiClient.post('/interaction/search/record/', data),
  getSearchHistory: () => apiClient.get('/interaction/search/history/'),
  clearSearchHistory: () => apiClient.delete('/interaction/search/history/clear/'),
  getBrowseHistory: () => apiClient.get('/interaction/browse/history/'),
  clearBrowseHistory: () => apiClient.delete('/interaction/browse/history/clear/'),
  listMessages: (params?: Record<string, any>) => apiClient.get('/interaction/messages/', params),
  getMessage: (id: number) => apiClient.get(`/interaction/messages/${id}/`),
  markReadMessage: (data: any) => apiClient.post('/interaction/messages/mark-read/', data),
  clearMessages: () => apiClient.delete('/interaction/messages/clear/'),
};

// Store API (P2)
export const storeApi = {
  list: (params?: Record<string, any>) => apiClient.get('/store/list/', params),
  listAdmin: () => apiClient.get('/store/admin/list/'),
  create: (data: any) => apiClient.post('/store/admin/create/', data),
  update: (id: number, data: any) => apiClient.put(`/store/admin/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/store/admin/${id}/delete/`),
  // 门店商品（StoreListing）
  adminProducts: (storeId: number, params?: Record<string, any>) =>
    apiClient.get(`/store/admin/${storeId}/products/`, params),
  toggleListing: (storeId: number, data: { product_id: number; status: 'on_sale' | 'off_sale' }) =>
    apiClient.post(`/store/admin/${storeId}/listings/toggle/`, data),
  // 门店订单与自提核销
  adminOrders: (params?: Record<string, any>) => apiClient.get('/store/admin/orders/', params),
  markReady: (orderId: number, data?: { remark?: string }) =>
    apiClient.post(`/orders/${orderId}/store/ready/`, data || {}),
  confirmPickup: (orderId: number, data?: { remark?: string }) =>
    apiClient.post(`/orders/${orderId}/store/pickup/`, data || {}),
};

// Orders P2 API
export const ordersP2Api = {
  createExpress: (orderId: number, data: any) => apiClient.post(`/orders/orders/${orderId}/express/`, data),
  getExpress: (orderId: number) => apiClient.get(`/orders/order/${orderId}/express/`),
  listTraceSources: (params?: Record<string, any>) => apiClient.get('/orders/trace-sources/', params),
};

// Form API (P3)
export const formApi = {
  listPublic: () => apiClient.get('/forms/'),
  detailPublic: (formCode: string) => apiClient.get(`/forms/${formCode}/`),
  submitForm: (formCode: string, data: any) => apiClient.post(`/forms/${formCode}/submit/`, { data }),
  listForms: (params?: Record<string, any>) => apiClient.get('/form/admin/list/', params),
  getForm: (id: number) => apiClient.get(`/form/admin/${id}/`),
  createForm: (data: any) => apiClient.post('/form/admin/create/', data),
  updateForm: (id: number, data: any) => apiClient.put(`/form/admin/${id}/`, data),
  deleteForm: (id: number) => apiClient.delete(`/form/admin/${id}/delete/`),
  setFormStatus: (id: number, status: string) => apiClient.post(`/form/admin/${id}/status/`, { status }),
  getFormSubmissions: (formId: number, params?: Record<string, any>) =>
    apiClient.get(`/form/admin/${formId}/submissions/`, params),
  deleteFormSubmission: (id: number) => apiClient.delete(`/form/admin/submissions/${id}/delete/`),
};

// DIY Page API (P3)
export const diyApi = {
  listPublic: () => apiClient.get('/diy/pages/'),
  detailPublic: (pageCode: string) => apiClient.get(`/diy/pages/${pageCode}/`),
  list: () => apiClient.get('/diy/admin/pages/'),
  detail: (id: number) => apiClient.get(`/diy/admin/pages/${id}/`),
  create: (data: any) => apiClient.post('/diy/admin/pages/create/', data),
  update: (id: number, data: any) => apiClient.put(`/diy/admin/pages/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/diy/admin/pages/${id}/delete/`),
  publish: (id: number) => apiClient.post(`/diy/admin/pages/${id}/publish/`, {}),
  offline: (id: number) => apiClient.post(`/diy/admin/pages/${id}/offline/`, {}),
};

// Service Plugin Market API (tenant plane, D25)
export const pluginMarketApi = {
  list: () => apiClient.get('/service-plugins/market/'),
  detail: (code: string) => apiClient.get(`/service-plugins/market/${code}/`),
  apply: (code: string, data: { credential_mode?: string; note?: string }) =>
    apiClient.post(`/service-plugins/market/${code}/apply/`, data),
  saveConfig: (code: string, config: Record<string, any>, clearSecrets: string[] = []) =>
    apiClient.post(`/service-plugins/market/${code}/config/`, { config, clear_secrets: clearSecrets }),
  toggle: (code: string, enabled: boolean) =>
    apiClient.post(`/service-plugins/market/${code}/toggle/`, { enabled }),
};

// AppNav API (P3)
export const appnavApi = {
  listTabbar: () => apiClient.get('/appnav/tabbar/'),
  listHomeNav: () => apiClient.get('/appnav/home/'),
  listCenterNav: () => apiClient.get('/appnav/center/'),
  listTabbarAdmin: () => apiClient.get('/appnav/admin/tabbar/'),
  createTabbar: (data: any) => apiClient.post('/appnav/admin/tabbar/create/', data),
  updateTabbar: (id: number, data: any) => apiClient.put(`/appnav/admin/tabbar/${id}/update/`, data),
  deleteTabbar: (id: number) => apiClient.delete(`/appnav/admin/tabbar/${id}/delete/`),
  listHomeNavAdmin: () => apiClient.get('/appnav/admin/home/'),
  createHomeNav: (data: any) => apiClient.post('/appnav/admin/home/create/', data),
  updateHomeNav: (id: number, data: any) => apiClient.put(`/appnav/admin/home/${id}/update/`, data),
  deleteHomeNav: (id: number) => apiClient.delete(`/appnav/admin/home/${id}/delete/`),
  listCenterNavAdmin: () => apiClient.get('/appnav/admin/center/'),
  createCenterNav: (data: any) => apiClient.post('/appnav/admin/center/create/', data),
  updateCenterNav: (id: number, data: any) => apiClient.put(`/appnav/admin/center/${id}/update/`, data),
  deleteCenterNav: (id: number) => apiClient.delete(`/appnav/admin/center/${id}/delete/`),
};

// I18n API (P3 i18n rebuild)
export const i18nApi = {
  listLanguagesPublic: () => apiClient.get('/i18n/languages/'),
  messages: (locale: string) => apiClient.get(`/i18n/messages/${encodeURIComponent(locale)}/`),
  listLanguages: () => apiClient.get('/i18n/admin/languages/'),
  createLanguage: (data: any) => apiClient.post('/i18n/admin/languages/create/', data),
  updateLanguage: (id: number, data: any) => apiClient.put(`/i18n/admin/languages/${id}/`, data),
  deleteLanguage: (id: number) => apiClient.delete(`/i18n/admin/languages/${id}/delete/`),
  catalog: (params?: Record<string, any>) => apiClient.get('/i18n/admin/catalog/', params),
  createKey: (data: any) => apiClient.post('/i18n/admin/keys/create/', data),
  updateKey: (id: number, data: any) => apiClient.put(`/i18n/admin/keys/${id}/`, data),
  deleteKey: (id: number) => apiClient.delete(`/i18n/admin/keys/${id}/delete/`),
  saveTranslation: (data: any) => apiClient.post('/i18n/admin/translations/save/', data),
  bulkSave: (data: any) => apiClient.post('/i18n/admin/translations/bulk/', data),
};

// Storage API (P3)
export const storageApi = {
  listFiles: (params?: Record<string, any>) => apiClient.get('/storage/admin/files/', params),
  createFile: (data: any) => apiClient.post('/storage/admin/files/create/', data),
  deleteFile: (id: number) => apiClient.delete(`/storage/admin/files/${id}/delete/`),
};

// Coupon API (P4)
export const couponApi = {
  listAvailable: () => apiClient.get('/coupons/'),
  claimCoupon: (couponId: number) => apiClient.post(`/coupons/${couponId}/claim/`, {}),
  myCoupons: (status?: string) => apiClient.get('/coupons/my/' + (status ? `?status=${status}` : '')),
  calculateDiscount: (couponUserId: number, orderAmount: number) =>
    apiClient.post(`/coupons/${couponUserId}/calculate/`, { order_amount: orderAmount }),
  listCouponsAdmin: () => apiClient.get('/coupons/admin/list/'),
  createCoupon: (data: any) => apiClient.post('/coupons/admin/create/', data),
  updateCoupon: (id: number, data: any) => apiClient.put(`/coupons/admin/${id}/update/`, data),
  deleteCoupon: (id: number) => apiClient.delete(`/coupons/admin/${id}/delete/`),
  usageLogs: () => apiClient.get('/coupons/admin/usage-logs/'),
};

// Link API (P4)
export const linkApi = {
  list: () => apiClient.get('/links/'),
  listLinksAdmin: () => apiClient.get('/links/admin/list/'),
  createLink: (data: any) => apiClient.post('/links/admin/create/', data),
  updateLink: (id: number, data: any) => apiClient.put(`/links/admin/${id}/update/`, data),
  deleteLink: (id: number) => apiClient.delete(`/links/admin/${id}/delete/`),
};

// Screening API (P4)
export const screeningApi = {
  listPrices: () => apiClient.get('/screening/prices/'),
  listPricesAdmin: () => apiClient.get('/screening/admin/prices/'),
  createPrice: (data: any) => apiClient.post('/screening/admin/prices/create/', data),
  updatePrice: (id: number, data: any) => apiClient.put(`/screening/admin/prices/${id}/update/`, data),
  deletePrice: (id: number) => apiClient.delete(`/screening/admin/prices/${id}/delete/`),
};

// Interaction API extended (P4 - hot search)
export const interactionSearchApi = {
  getHotSearch: (limit?: number) => apiClient.get(`/interaction/search/hot/${limit ? `?limit=${limit}` : ''}`),
};

// --- P5 APIs ---

// Integral Adjust API (admin)
export const integralAdjustApi = {
  adjust: (userId: number, data: { amount: number; reason?: string }) =>
    apiClient.post(`/users/${userId}/integral/adjust/`, data),
};

// Repurchase API
export const repurchaseApi = {
  repurchase: (orderId: number) => apiClient.post(`/orders/${orderId}/repurchase/`, {}),
};

// Stats API
export const statsApi = {
  getTopProducts: (params?: Record<string, any>) => apiClient.get('/stats/top-products/', params),
  getPaymentDistribution: (params?: Record<string, any>) => apiClient.get('/stats/payment-distribution/', params),
  getUserTrend: (params?: Record<string, any>) => apiClient.get('/stats/user-trend/', params),
};

// Manual Payment API
export const manualPaymentApi = {
  markPayment: (orderId: number, data: { payment_method?: string; transaction_id?: string }) =>
    apiClient.post(`/orders/${orderId}/manual-pay/`, data),
};

// Category API
export const categoryApi = {
  list: () => apiClient.get('/content/categories/'),
  listFlat: () => apiClient.get('/content/categories/flat/'),
  create: (data: any) => apiClient.post('/content/categories/create/', data),
  update: (id: number, data: any) => apiClient.put(`/content/categories/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/content/categories/${id}/delete/`),
};

// Tag API
export const tagApi = {
  list: () => apiClient.get('/content/tags/'),
  create: (data: any) => apiClient.post('/content/tags/create/', data),
  delete: (id: number) => apiClient.delete(`/content/tags/${id}/delete/`),
};

// --- Phase 2 采购（P2-5）---

// 往来单位 API（D18：供应商/客户/既供又客）
export const partnerApi = {
  list: (params?: Record<string, any>) => apiClient.get('/partners/', params),
  detail: (id: number) => apiClient.get(`/partners/${id}/`),
  create: (data: any) => apiClient.post('/partners/create/', data),
  update: (id: number, data: any) => apiClient.put(`/partners/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/partners/${id}/delete/`),
};

// 采购单 API（状态机 draft→confirmed→received/cancelled）
export const purchaseApi = {
  list: (params?: Record<string, any>) => apiClient.get('/purchase/orders/', params),
  detail: (id: number) => apiClient.get(`/purchase/orders/${id}/`),
  create: (data: any) => apiClient.post('/purchase/orders/create/', data),
  update: (id: number, data: any) => apiClient.put(`/purchase/orders/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/purchase/orders/${id}/delete/`),
  confirm: (id: number) => apiClient.put(`/purchase/orders/${id}/confirm/`),
  receive: (id: number, data: { items: { item_id: number; quantity: number }[] }) =>
    apiClient.post(`/purchase/orders/${id}/receive/`, data),
  cancel: (id: number, reason?: string) => apiClient.put(`/purchase/orders/${id}/cancel/`, { reason }),
  logs: (id: number) => apiClient.get(`/purchase/orders/${id}/logs/`),
};

// 应付与付款 API（D9）
export const payableApi = {
  list: (params?: Record<string, any>) => apiClient.get('/finance/payables/', params),
  detail: (id: number) => apiClient.get(`/finance/payables/${id}/`),
  pay: (id: number, data: any) => apiClient.post(`/finance/payables/${id}/pay/`, data),
  payments: (id: number) => apiClient.get(`/finance/payables/${id}/payments/`),
  paymentList: (params?: Record<string, any>) => apiClient.get('/finance/payments/', params),
};

// 应收 / 收付款 / 核销 API（spec §5.5）
export const receivableApi = {
  list: (params?: Record<string, any>) => apiClient.get('/finance/receivables/', params),
  detail: (id: number) => apiClient.get(`/finance/receivables/${id}/`),
};

export const paymentApi = {
  list: (params?: Record<string, any>) => apiClient.get('/finance/payments/', params),
  detail: (id: number) => apiClient.get(`/finance/payments/${id}/`),
  create: (data: any) => apiClient.post('/finance/payments/', data),
  allocate: (id: number, data: any) => apiClient.post(`/finance/payments/${id}/allocate/`, data),
  reverse: (id: number) => apiClient.post(`/finance/payments/${id}/reverse/`, {}),
};

export const allocationApi = {
  list: (params?: Record<string, any>) => apiClient.get('/finance/allocations/', params),
  detail: (id: number) => apiClient.get(`/finance/allocations/${id}/`),
  create: (data: any) => apiClient.post('/finance/allocations/', data),
};

// 账龄分析 / 催收（M1-6）
export const agingApi = {
  report: (params: { direction: 'receivable' | 'payable'; as_of?: string; org?: number }) =>
    apiClient.get('/finance/reports/aging/', params),
};

export const dunningApi = {
  list: (params?: Record<string, any>) => apiClient.get('/finance/dunnings/', params),
  create: (data: any) => apiClient.post('/finance/dunnings/create/', data),
  update: (id: number, data: any) => apiClient.put(`/finance/dunnings/${id}/`, data),
  remove: (id: number) => apiClient.delete(`/finance/dunnings/${id}/`),
  runs: (params?: Record<string, any>) => apiClient.get('/finance/dunning-runs/', params),
  createRun: (data: { as_of_date?: string; dunning?: number | null; org?: number | null; note?: string }) =>
    apiClient.post('/finance/dunning-runs/', data),
  runDetail: (id: number) => apiClient.get(`/finance/dunning-runs/${id}/`),
  letterUrl: (id: number) => `/api/finance/dunning-runs/${id}/letter/`,
};

// 银行 / 现金 / 税 API（spec §5.6 §5.7）
export const bankApi = {
  list: (params?: Record<string, any>) => apiClient.get('/finance/banks/', params),
  create: (data: any) => apiClient.post('/finance/banks/', data),
};

export const bankAccountApi = {
  list: (params?: Record<string, any>) => apiClient.get('/finance/bank-accounts/', params),
  detail: (id: number) => apiClient.get(`/finance/bank-accounts/${id}/`),
  create: (data: any) => apiClient.post('/finance/bank-accounts/', data),
  update: (id: number, data: any) => apiClient.patch(`/finance/bank-accounts/${id}/`, data),
};

export const bankStatementApi = {
  list: (params?: Record<string, any>) => apiClient.get('/finance/bank-statements/', params),
  detail: (id: number) => apiClient.get(`/finance/bank-statements/${id}/`),
  create: (data: any) => apiClient.post('/finance/bank-statements/', data),
  autoMatch: (id: number, windowDays = 7) =>
    apiClient.post(`/finance/bank-statements/${id}/auto-match/`, { window_days: windowDays }),
  matchLine: (statementId: number, lineId: number, payment: number) =>
    apiClient.post(`/finance/bank-statements/${statementId}/lines/${lineId}/match/`, { payment }),
  unmatchLine: (statementId: number, lineId: number) =>
    apiClient.post(`/finance/bank-statements/${statementId}/lines/${lineId}/unmatch/`, {}),
  ignoreLine: (statementId: number, lineId: number) =>
    apiClient.post(`/finance/bank-statements/${statementId}/lines/${lineId}/ignore/`, {}),
};

export const cashApi = {
  books: () => apiClient.get('/finance/cash-books/'),
  createBook: (data: any) => apiClient.post('/finance/cash-books/', data),
  list: (params?: Record<string, any>) => apiClient.get('/finance/cash/', params),
  detail: (id: number) => apiClient.get(`/finance/cash/${id}/`),
  create: (data: any) => apiClient.post('/finance/cash/', data),
  action: (id: number, action: 'complete' | 'reverse') =>
    apiClient.post(`/finance/cash/${id}/action/`, { action }),
};

// 专款基金（M1-8d）
export const fundApi = {
  list: (params?: Record<string, any>) => apiClient.get('/finance/funds/', params),
  detail: (id: number) => apiClient.get(`/finance/funds/${id}/`),
  create: (data: any) => apiClient.post('/finance/funds/', data),
  update: (id: number, data: any) => apiClient.put(`/finance/funds/${id}/`, data),
  remove: (id: number) => apiClient.delete(`/finance/funds/${id}/`),
  action: (id: number, action: 'close' | 'reopen') =>
    apiClient.post(`/finance/funds/${id}/action/`, { action }),
  usages: (id: number) => apiClient.get(`/finance/funds/${id}/usages/`),
};

export const taxApi = {
  categories: () => apiClient.get('/finance/tax-categories/'),
  createCategory: (data: any) => apiClient.post('/finance/tax-categories/', data),
  list: (params?: Record<string, any>) => apiClient.get('/finance/taxes/', params),
  create: (data: any) => apiClient.post('/finance/taxes/', data),
  update: (id: number, data: any) => apiClient.patch(`/finance/taxes/${id}/`, data),
  declarations: (params?: Record<string, any>) => apiClient.get('/finance/tax-declarations/', params),
  declaration: (id: number) => apiClient.get(`/finance/tax-declarations/${id}/`),
  generate: (data: { period: number; declaration_type: string; note?: string }) =>
    apiClient.post('/finance/tax-declarations/', data),
  file: (id: number) => apiClient.post(`/finance/tax-declarations/${id}/file/`, {}),
  summary: (period: number) => apiClient.get('/finance/tax-declarations/summary/', { period }),
};

// 审批 API（D19：策略 + 审批流 + 审批单）
export const approvalApi = {
  listPolicies: (params?: Record<string, any>) => apiClient.get('/workflow/approval-policies/', params),
  createPolicy: (data: any) => apiClient.post('/workflow/approval-policies/create/', data),
  updatePolicy: (id: number, data: any) => apiClient.put(`/workflow/approval-policies/${id}/update/`, data),
  deletePolicy: (id: number) => apiClient.delete(`/workflow/approval-policies/${id}/delete/`),
  listFlows: (params?: Record<string, any>) => apiClient.get('/workflow/flows/', params),
  createFlow: (data: any) => apiClient.post('/workflow/flows/create/', data),
  updateFlow: (id: number, data: any) => apiClient.put(`/workflow/flows/${id}/update/`, data),
  deleteFlow: (id: number) => apiClient.delete(`/workflow/flows/${id}/delete/`),
  listApprovals: (params?: Record<string, any>) => apiClient.get('/workflow/approvals/', params),
  approvalDetail: (id: number) => apiClient.get(`/workflow/approvals/${id}/`),
  approve: (id: number, comment?: string) => apiClient.post(`/workflow/approvals/${id}/approve/`, { comment }),
  reject: (id: number, comment?: string) => apiClient.post(`/workflow/approvals/${id}/reject/`, { comment }),
  addSign: (id: number, data: { user_id: number; node_id?: number; comment?: string }) =>
    apiClient.post(`/workflow/approvals/${id}/add-sign/`, data),
  reassign: (id: number, data: { to_user_id: number; from_user_id?: number; node_id?: number; comment?: string }) =>
    apiClient.post(`/workflow/approvals/${id}/reassign/`, data),
  returnTo: (id: number, data: { node_id: number; comment?: string }) =>
    apiClient.post(`/workflow/approvals/${id}/return-to/`, data),
};

// 打印引擎 API（M4-5：配置化套打 + 归档）
export const printApi = {
  listFormats: (params?: Record<string, any>) => apiClient.get('/print/formats/', params),
  createFormat: (data: any) => apiClient.post('/print/formats/create/', data),
  updateFormat: (id: number, data: any) => apiClient.put(`/print/formats/${id}/update/`, data),
  deleteFormat: (id: number) => apiClient.delete(`/print/formats/${id}/delete/`),
  renderHtml: (data: { doc_type: string; object_id: number; format_id?: number }) =>
    apiClient.post('/print/render/html/', data),
  archive: (data: { doc_type: string; object_id: number; format_id?: number }) =>
    apiClient.post('/print/archives/create/', data),
  listArchives: (params?: Record<string, any>) => apiClient.get('/print/archives/', params),
  archiveDownloadUrl: (id: number) => `/api/print/archives/${id}/download/`,
};

// --- Phase 3 生产（P3-5）---

// BOM API（多层 BOM：版本管理 + 需求展开）
export const bomApi = {
  list: (params?: Record<string, any>) => apiClient.get('/production/boms/', params),
  detail: (id: number) => apiClient.get(`/production/boms/${id}/`),
  create: (data: any) => apiClient.post('/production/boms/create/', data),
  update: (id: number, data: any) => apiClient.put(`/production/boms/${id}/update/`, data),
  activate: (id: number) => apiClient.post(`/production/boms/${id}/activate/`),
  delete: (id: number) => apiClient.post(`/production/boms/${id}/delete/`),
  requirements: (params: { sku_id: number; quantity: number | string }) =>
    apiClient.get('/production/boms/requirements/', params),
};

// 生产单 API（状态机 draft→confirmed→in_progress→completed/cancelled）
export const productionOrderApi = {
  list: (params?: Record<string, any>) => apiClient.get('/production/orders/', params),
  detail: (id: number) => apiClient.get(`/production/orders/${id}/`),
  create: (data: any) => apiClient.post('/production/orders/create/', data),
  update: (id: number, data: any) => apiClient.put(`/production/orders/${id}/update/`, data),
  confirm: (id: number) => apiClient.post(`/production/orders/${id}/confirm/`),
  issue: (id: number, items: { line_id: number; quantity: number }[]) =>
    apiClient.post(`/production/orders/${id}/issue/`, { items }),
  produce: (id: number, data: { quantity?: number; waste_quantity?: number; remark?: string }) =>
    apiClient.post(`/production/orders/${id}/produce/`, data),
  cancel: (id: number, reason?: string) => apiClient.post(`/production/orders/${id}/cancel/`, { reason }),
  delete: (id: number) => apiClient.post(`/production/orders/${id}/delete/`),
  logs: (id: number) => apiClient.get(`/production/orders/${id}/logs/`),
  costs: (id: number) => apiClient.get(`/production/orders/${id}/costs/`),
  costAdd: (id: number, data: { cost_type: string; amount: string | number; remark?: string }) =>
    apiClient.post(`/production/orders/${id}/costs/add/`, data),
  costDelete: (id: number, costId: number) =>
    apiClient.post(`/production/orders/${id}/costs/${costId}/delete/`),
};

// --- M4-1 生产计划（独立需求 / 销售预测 / 资源排程 / MRP）---

export const demandApi = {
  list: (params?: Record<string, any>) => apiClient.get('/production/demands/', params),
  detail: (id: number) => apiClient.get(`/production/demands/${id}/`),
  create: (data: any) => apiClient.post('/production/demands/create/', data),
  update: (id: number, data: any) => apiClient.put(`/production/demands/${id}/update/`, data),
  activate: (id: number) => apiClient.post(`/production/demands/${id}/activate/`),
  close: (id: number) => apiClient.post(`/production/demands/${id}/close/`),
  cancel: (id: number) => apiClient.post(`/production/demands/${id}/cancel/`),
  delete: (id: number) => apiClient.delete(`/production/demands/${id}/delete/`),
};

export const forecastApi = {
  list: (params?: Record<string, any>) => apiClient.get('/production/forecasts/', params),
  detail: (id: number) => apiClient.get(`/production/forecasts/${id}/`),
  create: (data: any) => apiClient.post('/production/forecasts/create/', data),
  update: (id: number, data: any) => apiClient.put(`/production/forecasts/${id}/update/`, data),
  activate: (id: number) => apiClient.post(`/production/forecasts/${id}/activate/`),
  close: (id: number) => apiClient.post(`/production/forecasts/${id}/close/`),
  delete: (id: number) => apiClient.delete(`/production/forecasts/${id}/delete/`),
};

export const resourceApi = {
  list: (params?: Record<string, any>) => apiClient.get('/production/resources/', params),
  create: (data: any) => apiClient.post('/production/resources/create/', data),
  update: (id: number, data: any) => apiClient.put(`/production/resources/${id}/update/`, data),
  delete: (id: number) => apiClient.delete(`/production/resources/${id}/delete/`),
  schedule: (id: number, params?: Record<string, any>) =>
    apiClient.get(`/production/resources/${id}/schedule/`, params),
  assign: (id: number, data: any) => apiClient.post(`/production/resources/${id}/assign/`, data),
  unassign: (assignmentId: number) =>
    apiClient.delete(`/production/assignments/${assignmentId}/delete/`),
};

export const mrpApi = {
  view: (params?: Record<string, any>) => apiClient.get('/production/mrp/', params),
  run: (data?: Record<string, any>) => apiClient.post('/production/mrp/run/', data || {}),
};

export const productionPostingApi = {
  post: (id: number) => apiClient.post(`/production/orders/${id}/post/`),
};

// --- M4-2 项目 + 工时费用 ---
export const projectApi = {
  list: (params?: Record<string, any>) => apiClient.get('/project/projects/', params),
  detail: (id: number) => apiClient.get(`/project/projects/${id}/`),
  create: (data: any) => apiClient.post('/project/projects/create/', data),
  update: (id: number, data: any) => apiClient.put(`/project/projects/${id}/update/`, data),
  remove: (id: number) => apiClient.delete(`/project/projects/${id}/delete/`),
  summary: (id: number) => apiClient.get(`/project/projects/${id}/summary/`),
  activate: (id: number) => apiClient.post(`/project/projects/${id}/activate/`),
  complete: (id: number) => apiClient.post(`/project/projects/${id}/complete/`),
  cancel: (id: number) => apiClient.post(`/project/projects/${id}/cancel/`),
  phases: (id: number) => apiClient.get(`/project/projects/${id}/phases/`),
  addPhase: (id: number, data: any) =>
    apiClient.post(`/project/projects/${id}/phases/`, data),
  updatePhase: (phaseId: number, data: any) =>
    apiClient.put(`/project/phases/${phaseId}/`, data),
  removePhase: (phaseId: number) => apiClient.delete(`/project/phases/${phaseId}/delete/`),
  addTask: (phaseId: number, data: any) =>
    apiClient.post(`/project/phases/${phaseId}/tasks/`, data),
  updateTask: (taskId: number, data: any) => apiClient.put(`/project/tasks/${taskId}/`, data),
  removeTask: (taskId: number) => apiClient.delete(`/project/tasks/${taskId}/delete/`),
  addLine: (id: number, data: any) =>
    apiClient.post(`/project/projects/${id}/lines/`, data),
  removeLine: (lineId: number) => apiClient.delete(`/project/lines/${lineId}/delete/`),
};

export const projectIssueApi = {
  list: (params?: Record<string, any>) => apiClient.get('/project/issues/', params),
  detail: (id: number) => apiClient.get(`/project/issues/${id}/`),
  create: (data: any) => apiClient.post('/project/issues/create/', data),
  update: (id: number, data: any) => apiClient.put(`/project/issues/${id}/update/`, data),
  remove: (id: number) => apiClient.delete(`/project/issues/${id}/delete/`),
  complete: (id: number) => apiClient.post(`/project/issues/${id}/complete/`),
  void: (id: number) => apiClient.post(`/project/issues/${id}/void/`),
};

export const projectExpenseTypeApi = {
  list: (params?: Record<string, any>) => apiClient.get('/project/expense-types/', params),
  create: (data: any) => apiClient.post('/project/expense-types/create/', data),
  update: (id: number, data: any) => apiClient.put(`/project/expense-types/${id}/update/`, data),
  remove: (id: number) => apiClient.delete(`/project/expense-types/${id}/delete/`),
};

export const projectTimeExpenseApi = {
  list: (params?: Record<string, any>) => apiClient.get('/project/time-expenses/', params),
  detail: (id: number) => apiClient.get(`/project/time-expenses/${id}/`),
  create: (data: any) => apiClient.post('/project/time-expenses/create/', data),
  update: (id: number, data: any) => apiClient.put(`/project/time-expenses/${id}/update/`, data),
  remove: (id: number) => apiClient.delete(`/project/time-expenses/${id}/delete/`),
  complete: (id: number) => apiClient.post(`/project/time-expenses/${id}/complete/`),
  void: (id: number) => apiClient.post(`/project/time-expenses/${id}/void/`),
};

export const assetGroupApi = {
  list: (params?: Record<string, any>) => apiClient.get('/asset/groups/', params),
  detail: (id: number) => apiClient.get(`/asset/groups/${id}/`),
  create: (data: any) => apiClient.post('/asset/groups/create/', data),
  update: (id: number, data: any) => apiClient.put(`/asset/groups/${id}/update/`, data),
  remove: (id: number) => apiClient.delete(`/asset/groups/${id}/delete/`),
};

export const assetApi = {
  list: (params?: Record<string, any>) => apiClient.get('/asset/assets/', params),
  detail: (id: number) => apiClient.get(`/asset/assets/${id}/`),
  create: (data: any) => apiClient.post('/asset/assets/create/', data),
  update: (id: number, data: any) => apiClient.put(`/asset/assets/${id}/update/`, data),
  remove: (id: number) => apiClient.delete(`/asset/assets/${id}/delete/`),
  activate: (id: number) => apiClient.post(`/asset/assets/${id}/activate/`),
  deliver: (id: number, data: any) => apiClient.post(`/asset/assets/${id}/deliver/`, data),
  registrations: (id: number) => apiClient.get(`/asset/assets/${id}/registrations/`),
  addRegistration: (id: number, data: any) =>
    apiClient.post(`/asset/assets/${id}/registrations/`, data),
};

export const assetDeliveryApi = {
  list: (params?: Record<string, any>) => apiClient.get('/asset/deliveries/', params),
  returnAsset: (id: number, data?: any) =>
    apiClient.post(`/asset/deliveries/${id}/return/`, data || {}),
};

export const assetDepreciationApi = {
  list: (params?: Record<string, any>) => apiClient.get('/asset/depreciations/', params),
  detail: (id: number) => apiClient.get(`/asset/depreciations/${id}/`),
  preview: (params?: Record<string, any>) =>
    apiClient.get('/asset/depreciations/preview/', params),
  create: (data: any) => apiClient.post('/asset/depreciations/create/', data),
  run: (data: any) => apiClient.post('/asset/depreciations/run/', data),
  complete: (id: number) => apiClient.post(`/asset/depreciations/${id}/complete/`),
  void: (id: number) => apiClient.post(`/asset/depreciations/${id}/void/`),
  remove: (id: number) => apiClient.delete(`/asset/depreciations/${id}/delete/`),
};

export const assetRetirementApi = {
  list: (params?: Record<string, any>) => apiClient.get('/asset/retirements/', params),
  detail: (id: number) => apiClient.get(`/asset/retirements/${id}/`),
  create: (data: any) => apiClient.post('/asset/retirements/create/', data),
  complete: (id: number) => apiClient.post(`/asset/retirements/${id}/complete/`),
  void: (id: number) => apiClient.post(`/asset/retirements/${id}/void/`),
  remove: (id: number) => apiClient.delete(`/asset/retirements/${id}/delete/`),
};

// --- M4-6 CRM ---
export const crmApi = {
  stages: (params?: Record<string, any>) => apiClient.get('/crm/stages/', params),
  createStage: (data: any) => apiClient.post('/crm/stages/', data),
  updateStage: (id: number, data: any) => apiClient.put(`/crm/stages/${id}/`, data),
  deleteStage: (id: number) => apiClient.delete(`/crm/stages/${id}/`),
  sources: () => apiClient.get('/crm/sources/'),
  createSource: (data: any) => apiClient.post('/crm/sources/', data),

  leads: (params?: Record<string, any>) => apiClient.get('/crm/leads/', params),
  leadDetail: (id: number) => apiClient.get(`/crm/leads/${id}/`),
  createLead: (data: any) => apiClient.post('/crm/leads/create/', data),
  updateLead: (id: number, data: any) => apiClient.put(`/crm/leads/${id}/update/`, data),
  deleteLead: (id: number) => apiClient.delete(`/crm/leads/${id}/delete/`),
  qualifyLead: (id: number, data: any) => apiClient.post(`/crm/leads/${id}/qualify/`, data),
  convertLead: (id: number, data?: any) => apiClient.post(`/crm/leads/${id}/convert/`, data || {}),
  loseLead: (id: number) => apiClient.post(`/crm/leads/${id}/lose/`, {}),

  opportunities: (params?: Record<string, any>) => apiClient.get('/crm/opportunities/', params),
  createOpportunity: (data: any) => apiClient.post('/crm/opportunities/create/', data),
  updateOpportunity: (id: number, data: any) =>
    apiClient.put(`/crm/opportunities/${id}/update/`, data),
  deleteOpportunity: (id: number) => apiClient.delete(`/crm/opportunities/${id}/delete/`),
  advanceOpportunity: (id: number, stage_id: number) =>
    apiClient.post(`/crm/opportunities/${id}/advance/`, { stage_id }),
  winOpportunity: (id: number) => apiClient.post(`/crm/opportunities/${id}/win/`, {}),
  loseOpportunity: (id: number) => apiClient.post(`/crm/opportunities/${id}/lose/`, {}),
  quoteOpportunity: (id: number, data: any) =>
    apiClient.post(`/crm/opportunities/${id}/quote/`, data),
  contractOpportunity: (id: number, data: any) =>
    apiClient.post(`/crm/opportunities/${id}/contract/`, data),
  funnel: () => apiClient.get('/crm/funnel/'),

  activities: (params?: Record<string, any>) => apiClient.get('/crm/activities/', params),
  createActivity: (data: any) => apiClient.post('/crm/activities/', data),
  completeActivity: (id: number, data: any) =>
    apiClient.post(`/crm/activities/${id}/complete/`, data),
  cancelActivity: (id: number) => apiClient.post(`/crm/activities/${id}/cancel/`, {}),

  contracts: (params?: Record<string, any>) => apiClient.get('/crm/contracts/', params),
  createContract: (data: any) => apiClient.post('/crm/contracts/', data),
  updateContract: (id: number, data: any) => apiClient.put(`/crm/contracts/${id}/update/`, data),
  deleteContract: (id: number) => apiClient.delete(`/crm/contracts/${id}/delete/`),
};

// --- M4-7 HR 薪资 ---
export const hrApi = {
  categories: (params?: Record<string, any>) => apiClient.get('/hr/categories/', params),
  createCategory: (data: any) => apiClient.post('/hr/categories/create/', data),
  updateCategory: (id: number, data: any) => apiClient.put(`/hr/categories/${id}/`, data),
  deleteCategory: (id: number) => apiClient.delete(`/hr/categories/${id}/`),

  jobs: (params?: Record<string, any>) => apiClient.get('/hr/jobs/', params),
  createJob: (data: any) => apiClient.post('/hr/jobs/create/', data),
  updateJob: (id: number, data: any) => apiClient.put(`/hr/jobs/${id}/`, data),
  deleteJob: (id: number) => apiClient.delete(`/hr/jobs/${id}/`),

  assignments: (params?: Record<string, any>) => apiClient.get('/hr/assignments/', params),
  createAssignment: (data: any) => apiClient.post('/hr/assignments/create/', data),
  updateAssignment: (id: number, data: any) => apiClient.put(`/hr/assignments/${id}/`, data),
  endAssignment: (id: number) => apiClient.delete(`/hr/assignments/${id}/`),
  employees: (params?: Record<string, any>) => apiClient.get('/hr/employees/', params),

  types: (params?: Record<string, any>) => apiClient.get('/hr/types/', params),
  createType: (data: any) => apiClient.post('/hr/types/create/', data),
  updateType: (id: number, data: any) => apiClient.put(`/hr/types/${id}/`, data),
  deleteType: (id: number) => apiClient.delete(`/hr/types/${id}/`),

  payrolls: (params?: Record<string, any>) => apiClient.get('/hr/payrolls/', params),
  payrollDetail: (id: number) => apiClient.get(`/hr/payrolls/${id}/`),
  generatePayroll: (data: any) => apiClient.post('/hr/payrolls/generate/', data),
  deletePayroll: (id: number) => apiClient.delete(`/hr/payrolls/${id}/delete/`),
  completePayroll: (id: number) => apiClient.post(`/hr/payrolls/${id}/complete/`),
  voidPayroll: (id: number) => apiClient.post(`/hr/payrolls/${id}/void/`),

  // 考勤
  shifts: (params?: Record<string, any>) => apiClient.get('/hr/shifts/', params),
  createShift: (data: any) => apiClient.post('/hr/shifts/create/', data),
  updateShift: (id: number, data: any) => apiClient.put(`/hr/shifts/${id}/`, data),
  deleteShift: (id: number) => apiClient.delete(`/hr/shifts/${id}/`),
  attendanceRule: () => apiClient.get('/hr/attendance-rule/'),
  updateAttendanceRule: (data: any) => apiClient.put('/hr/attendance-rule/', data),
  holidays: (params?: Record<string, any>) => apiClient.get('/hr/holidays/', params),
  createHoliday: (data: any) => apiClient.post('/hr/holidays/create/', data),
  deleteHoliday: (id: number) => apiClient.delete(`/hr/holidays/${id}/delete/`),
  shiftAssignments: (params?: Record<string, any>) =>
    apiClient.get('/hr/shift-assignments/', params),
  createShiftAssignment: (data: any) =>
    apiClient.post('/hr/shift-assignments/create/', data),
  deleteShiftAssignment: (id: number) =>
    apiClient.delete(`/hr/shift-assignments/${id}/`),
  attendanceRecords: (params?: Record<string, any>) =>
    apiClient.get('/hr/attendance/', params),
  punch: (data: any) => apiClient.post('/hr/attendance/punch/', data),
  generateAttendance: (data: any) => apiClient.post('/hr/attendance/generate/', data),
  attendanceSummary: (params?: Record<string, any>) =>
    apiClient.get('/hr/attendance-summary/', params),
  generateAttendanceSummary: (data: any) =>
    apiClient.post('/hr/attendance-summary/generate/', data),

  // 请假 / 加班
  leaves: (params?: Record<string, any>) => apiClient.get('/hr/leaves/', params),
  createLeave: (data: any) => apiClient.post('/hr/leaves/create/', data),
  leaveAction: (id: number, action: string) =>
    apiClient.post(`/hr/leaves/${id}/action/`, { action }),
  overtimes: (params?: Record<string, any>) => apiClient.get('/hr/overtimes/', params),
  createOvertime: (data: any) => apiClient.post('/hr/overtimes/create/', data),
  overtimeAction: (id: number, action: string) =>
    apiClient.post(`/hr/overtimes/${id}/action/`, { action }),

  // 个税档案
  taxProfiles: (params?: Record<string, any>) =>
    apiClient.get('/hr/tax-profiles/', params),
  taxProfile: (employeeId: number) => apiClient.get(`/hr/tax-profiles/${employeeId}/`),
  saveTaxProfile: (employeeId: number, data: any) =>
    apiClient.put(`/hr/tax-profiles/${employeeId}/`, data),
};

// --- M4-9 绩效与 SLA ---
export const perfApi = {
  measures: (params?: Record<string, any>) => apiClient.get('/performance/measures/', params),
  createMeasure: (data: any) => apiClient.post('/performance/measures/create/', data),
  updateMeasure: (id: number, data: any) =>
    apiClient.put(`/performance/measures/${id}/`, data),
  deleteMeasure: (id: number) => apiClient.delete(`/performance/measures/${id}/`),

  goals: (params?: Record<string, any>) => apiClient.get('/performance/goals/', params),
  createGoal: (data: any) => apiClient.post('/performance/goals/create/', data),
  updateGoal: (id: number, data: any) => apiClient.put(`/performance/goals/${id}/`, data),
  deleteGoal: (id: number) => apiClient.delete(`/performance/goals/${id}/`),

  ratios: (params?: Record<string, any>) => apiClient.get('/performance/ratios/', params),
  createRatio: (data: any) => apiClient.post('/performance/ratios/create/', data),
  deleteRatio: (id: number) => apiClient.delete(`/performance/ratios/${id}/`),

  benchmarks: (params?: Record<string, any>) =>
    apiClient.get('/performance/benchmarks/', params),
  createBenchmark: (data: any) => apiClient.post('/performance/benchmarks/create/', data),
  deleteBenchmark: (id: number) => apiClient.delete(`/performance/benchmarks/${id}/`),

  achievements: (params?: Record<string, any>) =>
    apiClient.get('/performance/achievements/', params),
  setAchievement: (data: any) => apiClient.post('/performance/achievements/', data),
  computeAchievements: (data: any) => apiClient.post('/performance/achievements/', data),

  reports: (params?: Record<string, any>) => apiClient.get('/performance/reports/', params),
  reportDetail: (id: number) => apiClient.get(`/performance/reports/${id}/`),
  createReport: (data: any) => apiClient.post('/performance/reports/create/', data),
  completeReport: (id: number) => apiClient.post(`/performance/reports/${id}/complete/`),
  deleteReport: (id: number) => apiClient.delete(`/performance/reports/${id}/`),

  criteria: (params?: Record<string, any>) => apiClient.get('/performance/criteria/', params),
  createCriteria: (data: any) => apiClient.post('/performance/criteria/create/', data),
  updateCriteria: (id: number, data: any) =>
    apiClient.put(`/performance/criteria/${id}/`, data),
  deleteCriteria: (id: number) => apiClient.delete(`/performance/criteria/${id}/`),

  slaGoals: (params?: Record<string, any>) =>
    apiClient.get('/performance/sla-goals/', params),
  createSlaGoal: (data: any) => apiClient.post('/performance/sla-goals/create/', data),
  deleteSlaGoal: (id: number) => apiClient.delete(`/performance/sla-goals/${id}/`),

  slaMeasures: (params?: Record<string, any>) =>
    apiClient.get('/performance/sla-measures/', params),
  calcSlaMeasures: (data: any) => apiClient.post('/performance/sla-measures/', data),

  stats: (params?: Record<string, any>) => apiClient.get('/performance/stats/', params),
};

// --- M4-8 服务工单与 SLA ---
export const requestApi = {
  types: (params?: Record<string, any>) => apiClient.get('/request/types/', params),
  createType: (data: any) => apiClient.post('/request/types/create/', data),
  updateType: (id: number, data: any) => apiClient.put(`/request/types/${id}/`, data),
  deleteType: (id: number) => apiClient.delete(`/request/types/${id}/`),

  tickets: (params?: Record<string, any>) => apiClient.get('/request/tickets/', params),
  ticketDetail: (id: number) => apiClient.get(`/request/tickets/${id}/`),
  createTicket: (data: any) => apiClient.post('/request/tickets/create/', data),
  ticketStats: (params?: Record<string, any>) =>
    apiClient.get('/request/tickets/stats/', params),
  slaScan: () => apiClient.post('/request/tickets/sla-scan/', {}),
  assignTicket: (id: number, data: any) =>
    apiClient.post(`/request/tickets/${id}/assign/`, data),
  ticketUpdates: (id: number, data: any) =>
    apiClient.post(`/request/tickets/${id}/updates/`, data),
  resolveTicket: (id: number, data: any) =>
    apiClient.post(`/request/tickets/${id}/resolve/`, data),
  closeTicket: (id: number, data?: any) =>
    apiClient.post(`/request/tickets/${id}/close/`, data || {}),
  cancelTicket: (id: number, data?: any) =>
    apiClient.post(`/request/tickets/${id}/cancel/`, data || {}),
  escalateTicket: (id: number, data: any) =>
    apiClient.post(`/request/tickets/${id}/escalate/`, data),
};

// --- M4-10 知识库 ---
export const knowledgeApi = {
  categories: (params?: Record<string, any>) =>
    apiClient.get('/knowledge/categories/', params),
  createCategory: (data: any) => apiClient.post('/knowledge/categories/create/', data),
  updateCategory: (id: number, data: any) =>
    apiClient.put(`/knowledge/categories/${id}/`, data),
  deleteCategory: (id: number) => apiClient.delete(`/knowledge/categories/${id}/`),

  entries: (params?: Record<string, any>) => apiClient.get('/knowledge/entries/', params),
  entryDetail: (id: number) => apiClient.get(`/knowledge/entries/${id}/`),
  createEntry: (data: any) => apiClient.post('/knowledge/entries/create/', data),
  updateEntry: (id: number, data: any) =>
    apiClient.put(`/knowledge/entries/${id}/`, data),
  deleteEntry: (id: number) => apiClient.delete(`/knowledge/entries/${id}/`),
  publishEntry: (id: number) => apiClient.post(`/knowledge/entries/${id}/publish/`),
  archiveEntry: (id: number) => apiClient.post(`/knowledge/entries/${id}/archive/`),
  comments: (id: number) => apiClient.get(`/knowledge/entries/${id}/comments/`),
  addComment: (id: number, data: any) =>
    apiClient.post(`/knowledge/entries/${id}/comments/`, data),
  deleteComment: (id: number) => apiClient.delete(`/knowledge/comments/${id}/`),

  synonyms: (params?: Record<string, any>) => apiClient.get('/knowledge/synonyms/', params),
  createSynonym: (data: any) => apiClient.post('/knowledge/synonyms/', data),
  deleteSynonym: (id: number) => apiClient.delete(`/knowledge/synonyms/${id}/`),

  stopwords: (params?: Record<string, any>) => apiClient.get('/knowledge/stopwords/', params),
  createStopword: (data: any) => apiClient.post('/knowledge/stopwords/', data),
  deleteStopword: (id: number) => apiClient.delete(`/knowledge/stopwords/${id}/`),

  reindex: () => apiClient.post('/knowledge/entries/reindex/'),
  stats: () => apiClient.get('/knowledge/stats/'),
};

// --- M4-11 竞价拍卖 ---
export const auctionApi = {
  buyers: (params?: Record<string, any>) => apiClient.get('/auction/buyers/', params),
  createBuyer: (data: any) => apiClient.post('/auction/buyers/create/', data),
  sellers: (params?: Record<string, any>) => apiClient.get('/auction/sellers/', params),
  createSeller: (data: any) => apiClient.post('/auction/sellers/create/', data),

  topics: (params?: Record<string, any>) => apiClient.get('/auction/topics/', params),
  topicDetail: (id: number) => apiClient.get(`/auction/topics/${id}/`),
  createTopic: (data: any) => apiClient.post('/auction/topics/create/', data),
  deleteTopic: (id: number) => apiClient.delete(`/auction/topics/${id}/`),
  startTopic: (id: number) => apiClient.post(`/auction/topics/${id}/start/`),
  closeTopic: (id: number) => apiClient.post(`/auction/topics/${id}/close/`),
  cancelTopic: (id: number) => apiClient.post(`/auction/topics/${id}/cancel/`, {}),
  createOffer: (id: number, data: any) =>
    apiClient.post(`/auction/topics/${id}/offers/create/`, data),
  stats: () => apiClient.get('/auction/topics/stats/'),

  bids: (params?: Record<string, any>) => apiClient.get('/auction/bids/', params),
  offerBids: (offerId: number) => apiClient.get(`/auction/offers/${offerId}/bids/`),
  placeBid: (offerId: number, data: any) =>
    apiClient.post(`/auction/offers/${offerId}/bids/`, data),
};

// --- M4-12 培训 ---
export const trainingApi = {
  courses: (params?: Record<string, any>) =>
    apiClient.get('/project/training/courses/', params),
  createCourse: (data: any) => apiClient.post('/project/training/courses/create/', data),
  updateCourse: (id: number, data: any) =>
    apiClient.put(`/project/training/courses/${id}/`, data),
  deleteCourse: (id: number) => apiClient.delete(`/project/training/courses/${id}/`),

  classes: (params?: Record<string, any>) =>
    apiClient.get('/project/training/classes/', params),
  createClass: (data: any) => apiClient.post('/project/training/classes/create/', data),
  classAction: (id: number, action: string) =>
    apiClient.post(`/project/training/classes/${id}/${action}/`),

  enrollments: (params?: Record<string, any>) =>
    apiClient.get('/project/training/enrollments/', params),
  createEnrollment: (data: any) =>
    apiClient.post('/project/training/enrollments/create/', data),
  cancelEnrollment: (id: number) =>
    apiClient.post(`/project/training/enrollments/${id}/cancel/`),
  completeEnrollment: (id: number, data: any) =>
    apiClient.post(`/project/training/enrollments/${id}/complete/`, data),
  stats: () => apiClient.get('/project/training/stats/'),
};

// --- M4-13 告警规则与通知 ---
export const alertApi = {
  rules: (params?: Record<string, any>) => apiClient.get('/alerts/rules/', params),
  ruleDetail: (id: number) => apiClient.get(`/alerts/rules/${id}/`),
  createRule: (data: any) => apiClient.post('/alerts/rules/create/', data),
  updateRule: (id: number, data: any) =>
    apiClient.put(`/alerts/rules/${id}/`, data),
  deleteRule: (id: number) => apiClient.delete(`/alerts/rules/${id}/`),
  runRule: (id: number) => apiClient.post(`/alerts/rules/${id}/run/`, {}),
  runAll: () => apiClient.post('/alerts/run-all/', {}),
  recipients: (id: number) => apiClient.get(`/alerts/rules/${id}/recipients/`),
  addRecipient: (id: number, data: any) =>
    apiClient.post(`/alerts/rules/${id}/recipients/`, data),
  deleteRecipient: (id: number) => apiClient.delete(`/alerts/recipients/${id}/`),

  alerts: (params?: Record<string, any>) => apiClient.get('/alerts/alerts/', params),
  acknowledge: (id: number) => apiClient.post(`/alerts/alerts/${id}/acknowledge/`, {}),
  close: (id: number) => apiClient.post(`/alerts/alerts/${id}/close/`, {}),
  stats: () => apiClient.get('/alerts/stats/'),
};

// --- M4-14 数据导入导出 ---
export const impexpApi = {
  formats: (params?: Record<string, any>) => apiClient.get('/impexp/formats/', params),
  formatDetail: (id: number) => apiClient.get(`/impexp/formats/${id}/`),
  saveFormat: (data: any) => apiClient.post('/impexp/formats/', data),
  updateFormat: (id: number, data: any) =>
    apiClient.put(`/impexp/formats/${id}/`, data),
  deleteFormat: (id: number) => apiClient.delete(`/impexp/formats/${id}/`),

  runs: (params?: Record<string, any>) => apiClient.get('/impexp/runs/', params),
  runDetail: (id: number) => apiClient.get(`/impexp/runs/${id}/`),
  runImport: (formData: FormData) => apiClient.post('/impexp/runs/create/', formData),
  stats: () => apiClient.get('/impexp/stats/'),
};
