import { useState, useEffect } from 'react';
import { cartApi } from '../api/cart';
import { authApi } from '../api/auth';

const CART_COUNT_REFRESH_EVENT = 'h5_cart_count_refresh';

export function useCartCount(): number {
  const [count, setCount] = useState(0);

  const fetchCartCount = () => {
    const userStr = localStorage.getItem('h5_user');
    if (!userStr) {
      setCount(0);
      return;
    }

    // First verify the session is valid, then fetch cart count
    authApi.checkSession({ skipRedirect: true })
      .then((res) => {
        if (!res.valid) {
          setCount(0);
          return;
        }
        return cartApi.getCount()
          .then((r) => setCount(r.count))
          .catch(() => setCount(0));
      })
      .catch(() => {});
  };

  useEffect(() => {
    // 初始加载
    fetchCartCount();

    // 监听 storage 变化（用于跨标签页同步）
    const handleStorage = (e: StorageEvent) => {
      if (e.key === 'h5_user' || e.key === null) {
        fetchCartCount();
      }
    };
    window.addEventListener('storage', handleStorage);

    // 监听自定义事件（用于同标签页退出登录时刷新）
    const handleCustomEvent = () => fetchCartCount();
    window.addEventListener(CART_COUNT_REFRESH_EVENT, handleCustomEvent);

    // 创建一个定时器，每隔30秒检查一次登录状态
    const interval = setInterval(fetchCartCount, 30000);

    return () => {
      window.removeEventListener('storage', handleStorage);
      window.removeEventListener(CART_COUNT_REFRESH_EVENT, handleCustomEvent);
      clearInterval(interval);
    };
  }, []);

  return count;
}

// 触发购物车数量刷新事件
export function triggerCartCountRefresh() {
  window.dispatchEvent(new Event(CART_COUNT_REFRESH_EVENT));
}

export function refreshCartCount(): Promise<number> {
  return cartApi.getCount()
    .then((res) => res.count)
    .catch(() => 0);
}
