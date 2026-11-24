import { h5Api } from './client';

export interface WaterTicketAccount {
  id: number;
  product?: number | null;
  product_name?: string;
  ticket_no: string;
  total_buckets: number;
  used_buckets: number;
  remaining_buckets: number;
  available_buckets: number;
  valid_start?: string | null;
  valid_end?: string | null;
  status: number;
  status_display?: string;
}

export interface WaterCredit {
  id: number;
  product?: number | null;
  product_name?: string;
  credit_total: number;
  credit_used: number;
  available: number;
}

export interface WaterDebt {
  id: number;
  debt_buckets: number;
  debt_amount: string;
  status: number;
  status_display?: string;
  store_name?: string;
  product_name?: string;
  created_at: string;
}

export interface WaterDeposit {
  id: number;
  deposit_count: number;
  deposit_amount: string;
  paid_amount: string;
  status: number;
  status_display?: string;
  created_at: string;
}

export interface WaterTicketLog {
  id: number;
  change_buckets: number;
  before_buckets: number;
  after_buckets: number;
  type: number;
  type_display: string;
  remark?: string;
  created_at: string;
}

export interface WaterDepositBalance {
  paid: number;
  refunded: number;
  remaining: number;
  pending_debt: number;
}

export interface WaterSummary {
  accounts: WaterTicketAccount[];
  credits: WaterCredit[];
  pending_debts: WaterDebt[];
  paid_deposits: WaterDeposit[];
  deposit_balance: WaterDepositBalance;
  points_balance?: number;
  recent_logs: WaterTicketLog[];
}

export interface AdExchangeRule {
  id: number;
  name: string;
  product: number;
  product_name?: string;
  points_cost: number;
  buckets: number;
  daily_limit: number;
  status: boolean;
  sort: number;
  remark?: string;
}

export interface AdExchangeRecord {
  id: number;
  rule: number;
  rule_name: string;
  points_cost: number;
  buckets: number;
  status: number;
  status_display?: string;
  remark?: string;
  created_at: string;
}

export interface AdExchangePayload {
  points_balance: number;
  rules: AdExchangeRule[];
  records: AdExchangeRecord[];
}

export const waterApi = {
  getMySummary: () => h5Api.get<WaterSummary>('/api/water/my/summary/'),
  getAdExchange: () => h5Api.get<AdExchangePayload>('/api/water/ad-exchange/'),
  exchangeAdPoints: (rule: number) =>
    h5Api.post<AdExchangeRecord>('/api/water/ad-exchange/', { rule }),
};