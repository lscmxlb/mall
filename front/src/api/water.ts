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
  recent_logs: WaterTicketLog[];
}

export const waterApi = {
  getMySummary: () => h5Api.get<WaterSummary>('/api/water/my/summary/'),
};