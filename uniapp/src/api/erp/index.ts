/** 移动 ERP 基座 API（M5-3）：登录引导、角标、扫码解析、站内消息。 */
import { erpHttp } from './client';

function compact(params: Record<string, any>): Record<string, any> {
  const out: Record<string, any> = {};
  Object.keys(params).forEach((key) => {
    const value = params[key];
    if (value !== undefined && value !== null && value !== '') out[key] = value;
  });
  return out;
}

export interface ErpUser {
  id: number;
  username: string;
  email?: string;
  first_name?: string;
  last_name?: string;
  is_superuser?: boolean;
  is_staff?: boolean;
}

export interface ErpLoginResult extends ErpUser {
  token: string;
}

export interface ErpTenant {
  code: string;
  name: string;
  status: string;
  status_display: string;
}

export interface ErpRole {
  id: number;
  role_code: string;
  name: string;
  data_scope: string;
  data_scope_display: string;
}

export interface ErpBadges {
  approvals: number;
  messages: number;
  tickets: number;
  todo_total: number;
}

export interface ErpFeatures {
  approvals: boolean;
  inventory: boolean;
  reports: boolean;
  tickets: boolean;
  inout: boolean;
  scan: boolean;
}

export interface ErpMenuItem {
  id: number;
  parent_id: number | null;
  menu_name: string;
  menu_type: number;
  route_path: string;
  icon: string;
  sort_order: number;
  permission_key: string;
  children: ErpMenuItem[];
}

export interface ErpBootstrap {
  user: ErpUser;
  tenant: ErpTenant | null;
  roles: ErpRole[];
  permission_keys: string[];
  data_scope: string;
  data_scope_display: string;
  menu_tree: ErpMenuItem[];
  badges: ErpBadges;
  features: ErpFeatures;
}

export type ScanType =
  | 'sku'
  | 'lot'
  | 'locator'
  | 'warehouse'
  | 'order'
  | 'ticket'
  | 'unknown';

export interface ErpScanResult {
  code: string;
  type: ScanType;
  type_label: string;
  title: string;
  subtitle: string;
  route: string | null;
  data: Record<string, any>;
}

export interface ErpMessage {
  id: number;
  type: string;
  type_display: string;
  title: string;
  content: string;
  is_read: boolean;
  related_type?: string;
  related_id?: number | null;
  created_at: string;
  read_at?: string | null;
}

export interface ErpMessageList {
  count: number;
  unread: number;
  page: number;
  page_size: number;
  results: ErpMessage[];
}

export interface ErpPaged<T> {
  count: number;
  page?: number;
  page_size?: number;
  results: T[];
}

// ---------------------------------------------------------------- 审批（M5-4）

export const ERP_DOC_TYPE_LABELS: Record<string, string> = {
  purchase_order: '采购单',
  production_order: '生产单',
  requisition: '采购申请',
  quotation: '报价单',
  sales_order: '销售订单',
  asset_depreciation: '资产折旧',
  asset_retirement: '资产处置',
  payroll: '薪资单',
  project_issue: '项目领料',
  time_expense: '工时费用',
  crm_contract: 'CRM 合同',
  auction_topic: '拍卖场次',
};

export interface ErpApprovalRecord {
  id: number;
  doc_type: string;
  flow: number;
  flow_name: string;
  object_id: number;
  object_repr: string;
  status: string;
  status_display: string;
  current_node: number | null;
  current_node_name: string;
  created_by_name: string;
  context: Record<string, any> | null;
  created_at: string;
  updated_at: string;
  approved_at?: string | null;
  rejected_at?: string | null;
  cancelled_at?: string | null;
}

export interface ErpApprovalLog {
  id: number;
  action: string;
  action_display: string;
  comment: string;
  username: string;
  created_at: string;
}

export interface ErpApprovalAssignment {
  id: number;
  node: number;
  node_name: string;
  assigned_to: number | null;
  assigned_to_name: string;
  status: string;
  assigned_at?: string | null;
  completed_at?: string | null;
}

export interface ErpApprovalNodeState {
  id: number;
  node: number;
  node_name: string;
  node_order: number;
  status: string;
  status_display: string;
  started_at?: string | null;
  completed_at?: string | null;
}

export interface ErpApprovalVote {
  id: number;
  node: number;
  node_name: string;
  user: number | null;
  username: string;
  decision: string;
  decision_display: string;
  comment: string;
  created_at: string;
}

export interface ErpFlowNode {
  id: number;
  name: string;
  order: number;
  node_type: string;
  node_type_display: string;
  user_id?: number | null;
  user_name?: string;
  role_id?: number | null;
  role_name?: string;
  approval_mode: string;
  timeout_days: number;
}

export interface ErpApprovalDetail extends ErpApprovalRecord {
  logs: ErpApprovalLog[];
  assignments: ErpApprovalAssignment[];
  node_states: ErpApprovalNodeState[];
  votes: ErpApprovalVote[];
  flow_nodes: ErpFlowNode[];
}

// ---------------------------------------------------------------- 库存（M5-4）

export interface ErpWarehouse {
  id: number;
  code: string;
  name: string;
  type: string;
  is_default: boolean;
}

export interface ErpLocator {
  id: number;
  code: string;
  name: string;
  warehouse_id: number;
  warehouse_code: string;
  is_default: boolean;
}

export interface ErpLot {
  id: number;
  code: string;
  sku_id: number;
  sku_code?: string;
  product_title?: string;
  expiry_date?: string | null;
  status?: string;
  status_display?: string;
}

export interface ErpStockRow {
  id: number;
  warehouse: ErpWarehouse;
  locator: ErpLocator;
  lot: ErpLot | null;
  sku: {
    id: number;
    code: string;
    barcode: string;
    product_id: number;
    product_title: string;
    image?: string;
    track_lot?: boolean;
    track_serial?: boolean;
    uom?: string;
  } | null;
  product_id: number;
  product_title: string;
  quantity: number;
  locked_quantity: number;
  available_quantity: number;
  min_quantity: number;
  low_stock: boolean;
  updated_at?: string | null;
}

export interface ErpInventorySummary {
  warehouse_count: number;
  sku_count: number;
  total_quantity: number;
  locked_quantity: number;
  available_quantity: number;
  low_stock_count: number;
  stock_value: string | null;
  stock_value_visible: boolean;
}

export interface ErpQuickInoutLine {
  sku_id?: number;
  sku_code?: string;
  barcode?: string;
  quantity: number;
  locator_id?: number | null;
  lot_id?: number | null;
  lot_code?: string;
  serial_no?: string;
  description?: string;
}

export interface ErpInoutDoc {
  id: number;
  doc_no: string;
  io_type: string;
  io_type_display: string;
  doc_status: string;
  doc_status_display: string;
  doc_date: string;
  warehouse: ErpWarehouse;
  total_quantity: number;
  line_count: number;
  completed_at?: string | null;
  pending_approval: boolean;
}

// ---------------------------------------------------------------- 经营报表（M5-4）

export interface ErpReportSales {
  amount: string;
  count: number;
  today_amount: string;
  trend: { date: string; amount: string }[];
  by_status: Record<string, number>;
}

export interface ErpReportPurchase {
  amount: string;
  count: number;
  today_amount: string;
  pending_receipt: number;
}

export interface ErpReportFinance {
  receivable_outstanding: string;
  receivable_count: number;
  receivable_overdue: number;
  payable_outstanding: string;
  payable_count: number;
  payable_overdue: number;
}

export interface ErpReportInventory {
  total_quantity: number;
  locked_quantity: number;
  available_quantity: number;
  low_stock_count: number;
  low_stock_items: {
    id: number;
    product_title: string;
    sku_code: string;
    warehouse_name: string;
    quantity: number;
    min_quantity: number;
  }[];
  stock_value: string | null;
  stock_value_visible: boolean;
}

export interface ErpReportSummary {
  generated_at: string;
  period: { days: number; start: string; end: string };
  sections: string[];
  sales?: ErpReportSales;
  purchase?: ErpReportPurchase;
  finance?: ErpReportFinance;
  inventory?: ErpReportInventory;
  approvals?: { pending: number };
  tickets?: { open: number; overdue: number; mine: number };
}

// ---------------------------------------------------------------- 工单（M5-4）

export interface ErpTicket {
  id: number;
  code: string;
  request_type: number;
  request_type_name: string;
  summary: string;
  priority: string;
  priority_display: string;
  status: string;
  status_display: string;
  source: string;
  source_display: string;
  requester: number | null;
  requester_name: string;
  assigned_to: number | null;
  assigned_to_name: string;
  due_response_at?: string | null;
  due_resolve_at?: string | null;
  first_response_at?: string | null;
  resolved_at?: string | null;
  escalation_level: number;
  last_escalated_at?: string | null;
  overdue_response: boolean;
  overdue_resolve: boolean;
  created_at: string;
}

export interface ErpTicketUpdate {
  id: number;
  body: string;
  is_internal: boolean;
  is_escalation: boolean;
  created_by: number | null;
  created_by_name: string;
  created_at: string;
}

export interface ErpTicketEscalation {
  id: number;
  level: number;
  reason: string;
  escalated_to: number | null;
  escalated_to_name: string;
  created_at: string;
}

export interface ErpTicketDetail extends ErpTicket {
  description: string;
  partner?: number | null;
  aftersale?: number | null;
  email_from?: string;
  closed_at?: string | null;
  updates: ErpTicketUpdate[];
  escalations: ErpTicketEscalation[];
}

export interface ErpTicketStats {
  by_status: Record<string, number>;
  overdue: number;
}


export const erpApi = {
  /** 账号密码登录（返回 Token；ERP 会话独立存储） */
  login: (username: string, password: string) =>
    erpHttp.post<ErpLoginResult>(
      '/api/auth/login/',
      { username, password },
      { auth: false },
    ),

  /** 启动引导：身份/租户/角色/权限/菜单/角标/功能开关 */
  bootstrap: () => erpHttp.get<ErpBootstrap>('/api/mobile/bootstrap/'),

  /** 工作台角标 */
  badges: () => erpHttp.get<ErpBadges>('/api/mobile/badges/'),

  /** 扫码内容解析 */
  scanResolve: (code: string) =>
    erpHttp.get<ErpScanResult>('/api/mobile/scan/resolve/', { data: { code } }),

  /** 站内消息（当前用户） */
  messages: (params: { page?: number; page_size?: number; type?: string } = {}) =>
    erpHttp.get<ErpMessageList>('/api/interaction/messages/', { data: params }),

  /** 消息详情（自动标记已读） */
  messageDetail: (id: number) => erpHttp.get<ErpMessage>(`/api/interaction/messages/${id}/`),

  /** 批量标记已读 */
  markMessagesRead: (messageIds: number[]) =>
    erpHttp.post('/api/interaction/messages/mark-read/', { message_ids: messageIds }),

  /** 清空消息 */
  clearMessages: () => erpHttp.del('/api/interaction/messages/clear/'),

  // -------------------------------------------------------------- 审批（M5-4）

  approvals: (params: {
    status?: string;
    doc_type?: string;
    mine?: boolean;
    page?: number;
    page_size?: number;
  } = {}) => {
    const query: Record<string, any> = {};
    if (params.status) query.status = params.status;
    if (params.doc_type) query.doc_type = params.doc_type;
    if (params.mine) query.mine = 1;
    query.page = params.page || 1;
    query.page_size = params.page_size || 20;
    return erpHttp.get<ErpPaged<ErpApprovalRecord>>('/api/workflow/approvals/', {
      data: query,
    });
  },

  approvalDetail: (id: number) =>
    erpHttp.get<ErpApprovalDetail>(`/api/workflow/approvals/${id}/`),

  approveApproval: (id: number, comment = '') =>
    erpHttp.post<ErpApprovalDetail>(
      `/api/workflow/approvals/${id}/approve/`, { comment },
    ),

  rejectApproval: (id: number, comment = '') =>
    erpHttp.post<ErpApprovalDetail>(
      `/api/workflow/approvals/${id}/reject/`, { comment },
    ),

  // -------------------------------------------------------------- 库存（M5-4）

  warehouses: (q = '') =>
    erpHttp.get<{ count: number; results: ErpWarehouse[] }>(
      '/api/mobile/inventory/warehouses/', { data: q ? { q } : {} },
    ),

  locators: (warehouseId?: number) =>
    erpHttp.get<{ results: ErpLocator[] }>('/api/mobile/inventory/locators/', {
      data: warehouseId ? { warehouse_id: warehouseId } : {},
    }),

  lots: (params: { sku_id?: number; q?: string } = {}) =>
    erpHttp.get<{ results: ErpLot[] }>('/api/mobile/inventory/lots/', {
      data: params,
    }),

  stock: (params: {
    warehouse_id?: number;
    locator_id?: number;
    lot_id?: number;
    sku_id?: number;
    q?: string;
    low_stock?: boolean;
    only_available?: boolean;
    page?: number;
    page_size?: number;
  } = {}) => {
    const query: Record<string, any> = { ...params };
    if (params.low_stock) query.low_stock = 1;
    if (params.only_available) query.only_available = 1;
    return erpHttp.get<ErpPaged<ErpStockRow>>('/api/mobile/inventory/stock/', {
      data: compact(query),
    });
  },

  inventorySummary: () =>
    erpHttp.get<ErpInventorySummary>('/api/mobile/inventory/summary/'),

  quickInout: (payload: {
    io_type: 'in' | 'out' | string;
    warehouse_id: number;
    lines: ErpQuickInoutLine[];
    complete?: boolean;
    doc_date?: string;
    partner_id?: number;
    source_doc?: string;
    description?: string;
  }) => erpHttp.post<ErpInoutDoc>('/api/mobile/inventory/inout/', payload),

  // -------------------------------------------------------------- 报表（M5-4）

  reportSummary: (days = 30) =>
    erpHttp.get<ErpReportSummary>('/api/mobile/reports/summary/', {
      data: { days },
    }),

  // -------------------------------------------------------------- 工单（M5-4）

  tickets: (params: {
    status?: string;
    priority?: string;
    assigned_to?: number;
    overdue?: boolean;
    q?: string;
    page?: number;
    page_size?: number;
  } = {}) => {
    const query: Record<string, any> = { ...params };
    if (params.overdue) query.overdue = 1;
    return erpHttp.get<ErpPaged<ErpTicket>>('/api/request/tickets/', {
      data: compact(query),
    });
  },

  ticketStats: () =>
    erpHttp.get<ErpTicketStats>('/api/request/tickets/stats/'),

  ticketDetail: (id: number) =>
    erpHttp.get<ErpTicketDetail>(`/api/request/tickets/${id}/`),

  ticketUpdates: (id: number) =>
    erpHttp.get<ErpTicketUpdate[]>(`/api/request/tickets/${id}/updates/`),

  addTicketUpdate: (id: number, body: string, isInternal = false) =>
    erpHttp.post<ErpTicketUpdate>(`/api/request/tickets/${id}/updates/`, {
      body, is_internal: isInternal,
    }),

  resolveTicket: (id: number, body = '') =>
    erpHttp.post<ErpTicketDetail>(`/api/request/tickets/${id}/resolve/`, { body }),

  closeTicket: (id: number) =>
    erpHttp.post<ErpTicketDetail>(`/api/request/tickets/${id}/close/`, {}),

  escalateTicket: (id: number, payload: { reason?: string; level?: number } = {}) =>
    erpHttp.post<ErpTicketDetail>(`/api/request/tickets/${id}/escalate/`, payload),
};