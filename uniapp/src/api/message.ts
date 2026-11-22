/** 商城消息中心（对接 /api/interaction/messages/） */
import { http } from './client';

export type MessageType = 'system' | 'order' | 'aftersale' | 'promotion' | 'personal';

export interface MallMessage {
  id: number;
  type: MessageType;
  type_display?: string;
  title: string;
  content: string;
  is_read: boolean;
  related_type?: string;
  related_id?: number | null;
  created_at: string;
  read_at?: string | null;
}

export interface MessageListResult {
  count: number;
  unread: number;
  page: number;
  page_size: number;
  results: MallMessage[];
}

export const messageApi = {
  /** 消息列表（type 可选过滤，分页） */
  list: (params: { type?: MessageType; page?: number; page_size?: number } = {}) =>
    http.get<MessageListResult>('/api/interaction/messages/', { data: params }),

  /** 消息详情（服务端自动标记已读） */
  detail: (id: number) =>
    http.get<MallMessage>(`/api/interaction/messages/${id}/`),

  /** 批量标记已读 */
  markRead: (messageIds: number[]) =>
    http.post<{ message: string }>('/api/interaction/messages/mark-read/', {
      message_ids: messageIds,
    }),

  /** 清空全部消息 */
  clear: () =>
    http.post<{ message: string }>('/api/interaction/messages/clear/'),
};
