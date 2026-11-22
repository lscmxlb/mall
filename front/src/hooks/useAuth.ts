import { useState, useEffect, useCallback } from 'react';
import { authApi, UserInfo, saveUser, getUser, clearUser, saveSessionKey } from '../api/auth';
import { triggerCartCountRefresh } from './useCartCount';

interface AuthState {
  user: UserInfo | null;
  loading: boolean;
  authenticated: boolean;
  checkingSession: boolean;
}

export function useAuth(): AuthState & {
  login: (username: string, password: string) => Promise<void>;
  smsLogin: (phone: string, code: string) => Promise<void>;
  logout: () => Promise<void>;
  sendSms: (phone: string) => Promise<any>;
  checkSession: () => Promise<boolean>;
} {
  const [user, setUser] = useState<UserInfo | null>(getUser());
  const [loading, setLoading] = useState(false);
  const [checking, setChecking] = useState(false);

  // Refresh user from server only if we have a user cached
  useEffect(() => {
    if (!user) return; // Anonymous: don't call any API
    let cancelled = false;
    setChecking(true);
    console.log('[useAuth] Checking session for user:', user.username);
    authApi.getCurrentUser({ skipRedirect: true })
      .then((u) => {
        if (cancelled) return;
        console.log('[useAuth] getCurrentUser success:', u.username);
        setUser(u);
        saveUser(u);
      })
      .catch((err) => {
        console.log('[useAuth] getCurrentUser failed:', err.message);
        if (!cancelled) {
          clearUser();
          setUser(null);
        }
      })
      .finally(() => {
        if (!cancelled) setChecking(false);
      });
    return () => { cancelled = true };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id]);

  const login = useCallback(async (username: string, password: string) => {
    setLoading(true);
    try {
      const u = await authApi.login(username, password);
      console.log('[useAuth] login() received user:', u.username, 'session_key:', (u as any).session_key ? (u as any).session_key.substring(0, 30) + '...' : 'NONE', 'Cookies:', document.cookie);
      setUser(u);
      saveUser(u);
      if ((u as any).session_key) {
        console.log('[useAuth] Saving sessionKey:', (u as any).session_key.substring(0, 30) + '...');
        saveSessionKey((u as any).session_key);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  const smsLogin = useCallback(async (phone: string, code: string) => {
    setLoading(true);
    try {
      const u = await authApi.smsLogin(phone, code);
      console.log('[useAuth] smsLogin() received user:', JSON.stringify(u));
      console.log('[useAuth] smsLogin() cookies:', document.cookie);
      setUser(u);
      saveUser(u);
      if ((u as any).session_key) saveSessionKey((u as any).session_key);
      console.log('[useAuth] smsLogin() h5_user saved:', localStorage.getItem('h5_user'));
    } finally {
      setLoading(false);
    }
  }, []);

  const logout = useCallback(async () => {
    console.log('[useAuth] logout called');
    try { await authApi.logout(); } catch { /* ignore */ }
    clearUser();
    setUser(null);
    triggerCartCountRefresh();
  }, []);

  const sendSms = useCallback(async (phone: string) => {
    return authApi.sendSms(phone);
  }, []);

  const checkSession = useCallback(async (): Promise<boolean> => {
    try {
      const res = await authApi.checkSession({ skipRedirect: true });
      return res.valid;
    } catch {
      return false;
    }
  }, []);

  return {
    user,
    loading,
    authenticated: !!user,
    checkingSession: checking,
    login,
    smsLogin,
    logout,
    sendSms,
    checkSession,
  };
}
