import { http } from './client';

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

export type AddressInput = Omit<UserAddress, 'id'>;

export const addressApi = {
  /** 当前用户地址列表（需登录） */
  getList: () => http.get<{ results: UserAddress[] }>('/api/users/addresses/'),

  /** 新增地址（需登录） */
  create: (data: AddressInput) => http.post<UserAddress>('/api/users/address/create/', data),

  /** 更新地址（需登录） */
  update: (id: number, data: Partial<AddressInput>) =>
    http.put<UserAddress>(`/api/users/address/${id}/update/`, data),

  /** 删除地址（需登录，软删除） */
  remove: (id: number) => http.del(`/api/users/address/${id}/delete/`),
};

/** 地址全串展示 */
export function fullAddress(addr: UserAddress): string {
  return [addr.province, addr.city, addr.district, addr.detail].filter(Boolean).join(' ');
}
