import { h5Api } from './client';

export interface PickupStore {
  id: number;
  name: string;
  code: string;
  phone: string;
  province: string;
  city: string;
  district: string;
  address: string;
  business_hours: string;
  is_pickup_point: boolean;
  full_address: string;
}

export const storeApi = {
  pickupList: (params?: { city?: string }) =>
    h5Api.get<{ results: PickupStore[]; count: number }>('/api/store/list/', {
      pickup: '1',
      ...params,
    }),
};