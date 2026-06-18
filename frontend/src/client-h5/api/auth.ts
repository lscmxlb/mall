import { h5Api } from './client';

export interface UserInfo {
  id: number;
  username: string;
  email?: string;
  phone?: string;
  nickname?: string;
  gender?: string;
  city?: string;
  is_superuser?: boolean;
  is_staff?: boolean;
}

export const authApi = {
  // Get CSRF cookie
  getCsrf: () => h5Api.get('/api/auth/csrf/'),

  // Username + password login
  login: (username: string, password: string) =>
    h5Api.post<UserInfo>('/api/auth/login/', { username, password }),

  // Send SMS code
  sendSms: (phone: string) =>
    h5Api.post('/api/auth/sms/send/', { phone }),

  // Phone + SMS code login
  smsLogin: (phone: string, code: string) =>
    h5Api.post<UserInfo>('/api/auth/sms/login/', { phone, code }),

  // Get current user
  getCurrentUser: (opts?: any) => h5Api.get<UserInfo>('/api/auth/user/', undefined, opts),

  // Check session
  checkSession: (opts?: any) => h5Api.get<{ valid: boolean }>('/api/auth/check-session/', undefined, opts),

  // Logout
  logout: () => h5Api.post('/api/auth/logout/'),
};

export function saveUser(user: UserInfo) {
  localStorage.setItem('h5_user', JSON.stringify(user));
}

export function getUser(): UserInfo | null {
  const raw = localStorage.getItem('h5_user');
  if (!raw) return null;
  try { return JSON.parse(raw); } catch { return null; }
}

export function saveSessionKey(key: string) {
  localStorage.setItem('h5_session', key);
}

export function getSessionKey(): string | null {
  return localStorage.getItem('h5_session');
}

export function clearUser() {
  localStorage.removeItem('h5_user');
  localStorage.removeItem('h5_session');
}
