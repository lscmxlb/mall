/** 售后：退款/退货申请、进度、撤销（M5-2） */
import { http } from './client';
import { t } from '@/i18n';

export type AftersaleType = 'only_refund' | 'return_refund';
export type AftersaleStatus =
  | 'pending'
  | 'waiting_return'
  | 'reviewing'
  | 'completed'
  | 'cancelled'
  | 'rejected';

export interface AftersaleListItem {
  id: number;
  order_id: number;
  order_number: string;
  order_status: string;
  final_amount: string;
  user: string;
  user_name: string;
  type: AftersaleType;
  type_display: string;
  amount: string;
  reason: string;
  status: AftersaleStatus;
  status_display: string;
  can_cancel: boolean;
  created_at: string;
}

export interface AftersaleOrderItem {
  product_name: string;
  quantity: number;
  unit_price: string;
}

export interface AftersaleStatusHistory {
  from_status: string;
  to_status: string;
  operator: string;
  reason: string;
  created_at: string;
}

export interface AftersaleDetail {
  id: number;
  order: {
    id: number;
    order_number: string;
    status: string;
    status_display: string;
    final_amount: string;
    created_at: string;
    items: AftersaleOrderItem[];
  };
  user: string;
  user_name: string;
  type: AftersaleType;
  type_display: string;
  amount: string;
  reason: string;
  images: string[];
  status: AftersaleStatus;
  status_display: string;
  refund_method: string;
  refund_method_text: string;
  can_cancel: boolean;
  handled_by: string | null;
  handled_at: string | null;
  created_at: string;
  updated_at: string;
  status_history: AftersaleStatusHistory[];
}

export interface AftersaleApplyPayload {
  order_id: number;
  type: AftersaleType;
  amount: string | number;
  reason: string;
  images?: string[];
}

export interface AftersaleListResult {
  count: number;
  page: number;
  page_size: number;
  results: AftersaleListItem[];
}

const STATUS_LABELS: Record<string, string> = {
  pending: '待审核',
  waiting_return: '待退货',
  reviewing: '审核中',
  completed: '已完成',
  cancelled: '已取消',
  rejected: '已拒绝',
};

const TYPE_LABELS: Record<string, string> = {
  only_refund: '仅退款',
  return_refund: '退货退款',
};

export function aftersaleStatusLabel(status: string): string {
  const label = STATUS_LABELS[status];
  return label ? t(label) : status;
}

export function aftersaleTypeLabel(type: string): string {
  const label = TYPE_LABELS[type];
  return label ? t(label) : type;
}

export const aftersaleApi = {
  /** 提交售后申请（仅退款/退货退款） */
  apply: (data: AftersaleApplyPayload) =>
    http.post<{ message: string; id: number; status: string }>('/api/aftersale/apply/', data),

  /** 我的售后列表（可按状态筛选） */
  list: (params?: { page?: number; page_size?: number; status?: string }) =>
    http.get<AftersaleListResult>('/api/aftersale/list/', { data: params }),

  /** 售后详情（含状态流转记录） */
  detail: (id: number) => http.get<AftersaleDetail>(`/api/aftersale/${id}/`),

  /** 撤销待审核的售后申请 */
  cancel: (id: number) =>
    http.post<{ message: string }>('/api/aftersale/cancel/', { aftersale_id: id }),
};