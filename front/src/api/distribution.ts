import { h5Api } from './client';

export interface TeamMember {
  user_id: number;
  username: string;
  name: string;
  level: number;
  commission_total: string;
  commission_month: string;
  has_order: boolean;
}

export interface TeamPerformance {
  direct_count: number;
  team_count: number;
  commission_total: string;
  commission_month: string;
  order_member_count: number;
  members: TeamMember[];
}

export interface SalesmanCustomer {
  id: number;
  salesman: number;
  customer?: number | null;
  customer_name: string;
  customer_phone: string;
  follow_status: number;
  bind_status: number;
  is_history: boolean;
  next_revisit_time?: string | null;
  created_at?: string;
}

export interface SalesmanAccount {
  id: number;
  record_type: number;
  order_sn?: string;
  customer_name?: string;
  bucket_num?: number;
  debt_bucket?: number;
  promo_fee?: string;
  remark?: string;
  created_at: string;
}

export interface BrokerageSummary {
  available: string;
  frozen: string;
  total: string;
  debt: string;
}

export interface Withdrawal {
  id: number;
  amount: string;
  fee: string;
  net_amount: string;
  method: string;
  method_display?: string;
  real_name?: string;
  bank_name?: string;
  bank_account?: string;
  alipay_account?: string;
  status: number;
  status_display?: string;
  remark?: string;
  audit_remark?: string;
  created_at: string;
}

export interface ApplyRow {
  id: number;
  status: number;
  created_at: string;
  [key: string]: any;
}

export const distributionApi = {
  getTeamPerformance: (depth = 3) =>
    h5Api.get<TeamPerformance>('/api/distribution/team-performance/', { depth }),

  listSalesmanCustomers: (params?: Record<string, any>) =>
    h5Api.get<{ count: number; results: SalesmanCustomer[] }>(
      '/api/distribution/salesman-customers/', params,
    ),
  createSalesmanCustomer: (data: Record<string, any>) =>
    h5Api.post<SalesmanCustomer>('/api/distribution/salesman-customers/', data),
  updateSalesmanCustomer: (id: number, data: Record<string, any>) =>
    h5Api.patch<SalesmanCustomer>(`/api/distribution/salesman-customers/${id}/`, data),
  visitCustomer: (id: number, data: Record<string, any>) =>
    h5Api.post(`/api/distribution/salesman-customers/${id}/visit/`, data),

  listSalesmanAccounts: (params?: Record<string, any>) =>
    h5Api.get<{ count: number; results: SalesmanAccount[] }>(
      '/api/distribution/salesman-accounts/', params,
    ),
  giftAccount: (data: Record<string, any>) =>
    h5Api.post('/api/distribution/salesman-accounts/gift/', data),
  recoveryAccount: (data: Record<string, any>) =>
    h5Api.post('/api/distribution/salesman-accounts/recovery/', data),

  listSpreadApplies: (params?: Record<string, any>) =>
    h5Api.get<{ count: number; results: ApplyRow[] }>(
      '/api/distribution/spread-applies/', params,
    ),
  createSpreadApply: (data: Record<string, any>) =>
    h5Api.post('/api/distribution/spread-applies/', data),
  listLeaderApplies: (params?: Record<string, any>) =>
    h5Api.get<{ count: number; results: ApplyRow[] }>(
      '/api/distribution/leader-applies/', params,
    ),
  createLeaderApply: (data: Record<string, any>) =>
    h5Api.post('/api/distribution/leader-applies/', data),
  listGroupLeaderApplies: (params?: Record<string, any>) =>
    h5Api.get<{ count: number; results: ApplyRow[] }>(
      '/api/distribution/group-leader-applies/', params,
    ),
  createGroupLeaderApply: (data: Record<string, any>) =>
    h5Api.post('/api/distribution/group-leader-applies/', data),

  getBrokerageSummary: () =>
    h5Api.get<BrokerageSummary>('/api/distribution/logs/summary/'),
  listWithdrawals: (params?: Record<string, any>) =>
    h5Api.get<{ count: number; results: Withdrawal[] }>(
      '/api/distribution/withdrawals/', params,
    ),
  applyWithdrawal: (data: Record<string, any>) =>
    h5Api.post<Withdrawal>('/api/distribution/withdrawals/', data),
};