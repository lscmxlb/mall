import { http } from './client';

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
  customer_name: string;
  customer_phone: string;
  follow_status: number;
  bind_status: number;
  next_revisit_time?: string | null;
}

export interface SalesmanAccount {
  id: number;
  record_type: number;
  order_sn?: string;
  customer_name?: string;
  bucket_num?: number;
  debt_bucket?: number;
  promo_fee?: string;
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
  method: string;
  method_display?: string;
  status: number;
  status_display?: string;
  created_at: string;
}

export const distributionApi = {
  teamPerformance: (depth = 3) =>
    http.get<TeamPerformance>('/api/distribution/team-performance/', { data: { depth } }),
  salesmanCustomers: (params?: Record<string, any>) =>
    http.get<{ results: SalesmanCustomer[] }>('/api/distribution/salesman-customers/', { data: params }),
  createSalesmanCustomer: (data: Record<string, any>) =>
    http.post('/api/distribution/salesman-customers/', data),
  visitCustomer: (id: number, data: Record<string, any>) =>
    http.post(`/api/distribution/salesman-customers/${id}/visit/`, data),
  salesmanAccounts: (params?: Record<string, any>) =>
    http.get<{ results: SalesmanAccount[] }>('/api/distribution/salesman-accounts/', { data: params }),
  giftAccount: (data: Record<string, any>) =>
    http.post('/api/distribution/salesman-accounts/gift/', data),
  recoveryAccount: (data: Record<string, any>) =>
    http.post('/api/distribution/salesman-accounts/recovery/', data),
  spreadApplies: () =>
    http.get<{ results: any[] }>('/api/distribution/spread-applies/'),
  createSpreadApply: (data: Record<string, any>) =>
    http.post('/api/distribution/spread-applies/', data),
  leaderApplies: () =>
    http.get<{ results: any[] }>('/api/distribution/leader-applies/'),
  createLeaderApply: (data: Record<string, any>) =>
    http.post('/api/distribution/leader-applies/', data),
  groupLeaderApplies: () =>
    http.get<{ results: any[] }>('/api/distribution/group-leader-applies/'),
  createGroupLeaderApply: (data: Record<string, any>) =>
    http.post('/api/distribution/group-leader-applies/', data),
  brokerageSummary: () => http.get<BrokerageSummary>('/api/distribution/logs/summary/'),
  withdrawals: () =>
    http.get<{ results: Withdrawal[] }>('/api/distribution/withdrawals/'),
  applyWithdrawal: (data: Record<string, any>) =>
    http.post<Withdrawal>('/api/distribution/withdrawals/', data),
};