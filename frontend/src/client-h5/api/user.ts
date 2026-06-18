import { h5Api } from './client';

export interface UserAddress {
  id: number;
  name: string;
  phone: string;
  province: string;
  city: string;
  district: string;
  detail: string;
  postal_code?: string;
  is_default: boolean;
}

export interface UserIntegral {
  balance: number;
}

export interface IntegralLog {
  id: number;
  amount: number;
  reason: string;
  created_at: string;
}

export interface BrowseRecord {
  id: number;
  product: any;
  created_at: string;
}

export interface Message {
  id: number;
  type: string;
  title: string;
  content: string;
  is_read: boolean;
  created_at: string;
}

export const userApi = {
  // ---- Addresses ----
  getAddresses: () =>
    h5Api.get<{ results: UserAddress[] }>('/api/users/addresses/'),

  createAddress: (data: Omit<UserAddress, 'id'>) =>
    h5Api.post<UserAddress>('/api/users/address/create/', data),

  updateAddress: (id: number, data: Partial<UserAddress>) =>
    h5Api.put<UserAddress>(`/api/users/address/${id}/update/`, data),

  deleteAddress: (id: number) =>
    h5Api.del(`/api/users/address/${id}/delete/`),

  // ---- Integral ----
  getIntegralBalance: () =>
    h5Api.get<UserIntegral>('/api/users/integral/balance/'),

  getIntegralLogs: (params?: { page?: number; page_size?: number }) =>
    h5Api.get<{ count: number; results: IntegralLog[] }>('/api/users/integral/logs/', params),

  // ---- Browse history ----
  getBrowseHistory: (params?: { page?: number; page_size?: number }) =>
    h5Api.get<{ count: number; results: BrowseRecord[] }>('/api/interaction/browse/history/', params),

  clearBrowseHistory: () =>
    h5Api.post('/api/interaction/browse/history/clear/'),

  // ---- Search ----
  getSearchHistory: () =>
    h5Api.get<string[]>('/api/interaction/search/history/'),

  clearSearchHistory: () =>
    h5Api.post('/api/interaction/search/history/clear/'),

  // ---- Messages ----
  getMessages: (params?: { page?: number; page_size?: number }) =>
    h5Api.get<{ count: number; results: Message[] }>('/api/interaction/messages/', params),

  getMessage: (id: number) =>
    h5Api.get<Message>(`/api/interaction/messages/${id}/`),

  markRead: () =>
    h5Api.post('/api/interaction/messages/mark-read/'),

  clearMessages: () =>
    h5Api.post('/api/interaction/messages/clear/'),

  // ---- Update user profile ----
  updateProfile: (userId: number, data: Record<string, any>) =>
    h5Api.patch(`/api/users/${userId}/`, data),
};
