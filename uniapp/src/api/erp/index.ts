/** 移动 ERP 基座 API（M5-3）：登录引导、角标、扫码解析、站内消息。 */
import { erpHttp } from './client';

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
};