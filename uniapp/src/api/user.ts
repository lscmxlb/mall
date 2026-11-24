import { http } from './client';

export const userApi = {
  integralBalance: () => http.get<{ balance: number }>('/api/users/integral/balance/'),
};