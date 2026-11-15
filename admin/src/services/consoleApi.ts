/**
 * 平台控制台 API（控制平面，/console/api/，Token 认证）。
 *
 * - 与租户后台（/api/，Session 认证）完全独立：独立 token、独立缓存键；
 * - 401 时清理控制台会话并跳转 /platform/login；
 * - 平台菜单/权限键来自 /console/api/menus/mine/（D13 后端驱动）。
 */
import { withBase } from '../utils/basePath';

export const CONSOLE_TOKEN_KEY = 'console_token';
export const CONSOLE_USER_KEY = 'console_user';
export const CONSOLE_PERM_KEY = 'console_permission_keys';
export const CONSOLE_MENU_CACHE = 'console_menu_tree';

const BASE = '/console/api';

export interface ConsoleMenuNode {
  id: number;
  parent_id: number | null;
  menu_name: string;
  menu_type: number;
  route_path: string;
  icon: string;
  sort_order: number;
  permission_key: string | null;
  children: ConsoleMenuNode[];
}

export interface MyMenuPayload {
  results: ConsoleMenuNode[];
  permission_keys: string[];
  data_scope: string;
}

export interface TenantBrief {
  code: string;
  name: string;
  status: string;
  status_label: string;
  db_name: string;
  domains: string[];
  wx_appid?: string;
  has_wx_secret?: boolean;
  created_at: string;
  module_overrides?: number;
}

export interface ModuleInfo {
  id: number;
  code: string;
  name: string;
  description: string;
  is_default_enabled: boolean;
  sort: number;
  override_count: number;
}

export interface TenantModuleInfo {
  code: string;
  name: string;
  enabled: boolean;
  source: 'default' | 'override';
}

export interface DomainInfo {
  id: number;
  domain: string;
  tenant_code: string;
  tenant_name: string;
  is_primary: boolean;
  verified: boolean;
  created_at: string;
}

export interface SubscriptionInfo {
  id: number;
  tenant_code: string;
  tenant_name: string;
  domain: string;
  start_date: string;
  end_date: string;
  amount: string;
  status: string;
  status_label: string;
}

export interface PluginSchemaField {
  key: string;
  label: string;
  secret?: boolean;
  required?: boolean;
  modes?: string[];
}

export interface PluginInfo {
  id: number;
  code: string;
  name: string;
  category: string;
  category_label: string;
  description: string;
  credential_modes: string[];
  sort: number;
  is_active: boolean;
  adapter_registered: boolean;
  tenant_stats?: {
    applied: number;
    approved: number;
    enabled: number;
    disabled: number;
    rejected: number;
    total: number;
  };
}

export interface PluginDetailPayload {
  plugin: PluginInfo & {
    config_schema: { fields?: PluginSchemaField[] };
    platform_config_schema: { fields?: PluginSchemaField[] };
    secret_keys: string[];
    platform_secret_keys: string[];
  };
  platform_config: Record<string, string>;
  platform_config_ready: boolean;
  tenants: {
    tenant_code: string;
    tenant_name: string;
    status: string;
    status_label: string;
    credential_mode: string;
    config_ready: boolean;
    updated_at: string;
  }[];
}

export interface TenantPluginInfo {
  id: number;
  code: string;
  name: string;
  category: string;
  category_label: string;
  description: string;
  credential_modes: string[];
  sort: number;
  is_active: boolean;
  adapter_registered: boolean;
  status: string;
  status_label: string;
  credential_mode: string;
  config: Record<string, string>;
  config_ready: boolean;
  missing_config_keys: string[];
  apply_note: string;
  review_note: string;
  applied_at: string;
  approved_at: string;
  updated_at: string;
}

interface RequestOptions {
  method?: string;
  body?: unknown;
}

export const clearConsoleAuth = (): void => {
  [CONSOLE_TOKEN_KEY, CONSOLE_USER_KEY, CONSOLE_PERM_KEY, CONSOLE_MENU_CACHE].forEach((key) =>
    localStorage.removeItem(key),
  );
};

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const token = localStorage.getItem(CONSOLE_TOKEN_KEY);
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = `Token ${token}`;

  const response = await fetch(`${BASE}${path}`, {
    method: options.method || 'GET',
    headers,
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });

  let data: any = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (response.status === 401) {
    clearConsoleAuth();
    if (!window.location.pathname.startsWith(withBase('/platform/login'))) {
      window.location.href = withBase('/platform/login');
    }
    throw new Error(data?.detail || '平台登录已过期，请重新登录');
  }
  if (!response.ok) {
    throw new Error(data?.detail || data?.message || `请求失败（${response.status}）`);
  }
  return data as T;
}

export const consoleAuth = {
  getToken: (): string | null => localStorage.getItem(CONSOLE_TOKEN_KEY),

  getUser: (): { username?: string; is_superuser?: boolean } | null => {
    try {
      const raw = localStorage.getItem(CONSOLE_USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  },

  getPermissionKeys: (): string[] => {
    try {
      const raw = localStorage.getItem(CONSOLE_PERM_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  },

  setSession: (payload: { token: string; user?: unknown; permission_keys?: string[] }): void => {
    localStorage.setItem(CONSOLE_TOKEN_KEY, payload.token);
    localStorage.setItem(CONSOLE_USER_KEY, JSON.stringify(payload.user || {}));
    if (payload.permission_keys) {
      localStorage.setItem(CONSOLE_PERM_KEY, JSON.stringify(payload.permission_keys));
    }
  },

  setPermissionKeys: (keys: string[]): void => {
    localStorage.setItem(CONSOLE_PERM_KEY, JSON.stringify(keys || []));
  },

  clear: clearConsoleAuth,
};

export const hasConsolePermission = (key: string): boolean =>
  consoleAuth.getPermissionKeys().includes(key);

export const consoleApi = {
  login: (username: string, password: string) =>
    request<{ token: string; user: { id: number; username: string; is_superuser: boolean }; permission_keys: string[] }>(
      '/auth/login/',
      { method: 'POST', body: { username, password } },
    ),

  logout: () => request<{ detail: string }>('/auth/logout/', { method: 'POST' }),

  currentUser: () =>
    request<{ id: number; username: string; is_superuser: boolean; permission_keys: string[]; data_scope: string }>(
      '/auth/user/',
    ),

  myMenus: () => request<MyMenuPayload>('/menus/mine/'),

  dashboard: () =>
    request<{
      tenants: { total: number; active: number; provisioning: number; suspended: number; archived: number };
      domains: number;
      modules: number;
      subscriptions: { total: number; active: number; amount_sum: number };
      recent_tenants: TenantBrief[];
    }>('/dashboard/stats/'),

  tenants: (params?: { status?: string; q?: string }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.q) qs.set('q', params.q);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<{ results: TenantBrief[]; count: number }>(`/tenants/${suffix}`);
  },

  createTenant: (payload: {
    code: string;
    name?: string;
    domain?: string;
    admin_username?: string;
    admin_password?: string;
  }) => request<{ tenant: TenantBrief; notes: string[] }>('/tenants/create/', { method: 'POST', body: payload }),

  setTenantStatus: (code: string, status: string) =>
    request<TenantBrief>(`/tenants/${code}/status/`, { method: 'POST', body: { status } }),

  tenantSetWechat: (
    code: string,
    payload: { wx_appid?: string; wx_secret?: string; clear_secret?: boolean },
  ) => request<TenantBrief>(`/tenants/${code}/wechat/`, { method: 'POST', body: payload }),

  tenantModules: (code: string) =>
    request<{ tenant: { code: string; name: string }; results: TenantModuleInfo[] }>(
      `/tenants/${code}/modules/`,
    ),

  toggleTenantModule: (code: string, module: string, enabled: boolean) =>
    request<{ tenant: string; module: string; enabled: boolean }>(`/tenants/${code}/modules/toggle/`, {
      method: 'POST',
      body: { module, enabled },
    }),

  modules: () => request<{ results: ModuleInfo[] }>('/modules/'),

  domains: () => request<{ results: DomainInfo[] }>('/domains/'),

  createDomain: (payload: { domain: string; tenant_code: string; is_primary?: boolean }) =>
    request<{ id: number; domain: string; tenant_code: string }>('/domains/create/', {
      method: 'POST',
      body: payload,
    }),

  deleteDomain: (id: number) =>
    request<{ detail: string; tenant: string }>(`/domains/${id}/`, { method: 'DELETE' }),

  subscriptions: () => request<{ results: SubscriptionInfo[] }>('/subscriptions/'),

  createSubscription: (payload: {
    tenant_code: string;
    domain: string;
    start_date?: string;
    end_date?: string;
    amount?: string | number;
  }) =>
    request<{
      id: number;
      tenant_code: string;
      domain: string;
      start_date: string;
      end_date: string;
      amount: string;
    }>('/subscriptions/create/', { method: 'POST', body: payload }),

  servicePlugins: () => request<{ results: PluginInfo[]; count: number }>('/service-plugins/'),

  servicePluginDetail: (code: string) => request<PluginDetailPayload>(`/service-plugins/${code}/`),

  setPluginPlatformConfig: (code: string, payload: { config: Record<string, string>; clear_secrets?: string[] }) =>
    request<{ plugin: string; platform_config: Record<string, string>; platform_config_ready: boolean }>(
      `/service-plugins/${code}/platform-config/`,
      { method: 'POST', body: payload },
    ),

  tenantServicePlugins: (code: string) =>
    request<{ tenant: { code: string; name: string }; results: TenantPluginInfo[] }>(
      `/tenants/${code}/service-plugins/`,
    ),

  tenantPluginAction: (
    code: string,
    payload: { plugin: string; action: string; credential_mode?: string; note?: string },
  ) => request<TenantPluginInfo>(`/tenants/${code}/service-plugins/action/`, { method: 'POST', body: payload }),

  setTenantPluginConfig: (
    code: string,
    payload: { plugin: string; config: Record<string, string>; clear_secrets?: string[] },
  ) =>
    request<{
      plugin: string;
      config: Record<string, string>;
      config_ready: boolean;
      missing_config_keys: string[];
    }>(`/tenants/${code}/service-plugins/config/`, { method: 'POST', body: payload }),
};
