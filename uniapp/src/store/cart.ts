import { cartApi } from '@/api/cart';
import { isLoggedIn } from '@/store/auth';

/** 购物车 tab 在 tabBar 中的序号（pages.json 顺序） */
const CART_TAB_INDEX = 2;

/** 刷新购物车 tabBar 角标；未登录时清除角标 */
export async function refreshCartBadge() {
  if (!isLoggedIn()) {
    uni.removeTabBarBadge({ index: CART_TAB_INDEX });
    return;
  }
  try {
    const { count } = await cartApi.getCount();
    if (count > 0) {
      uni.setTabBarBadge({ index: CART_TAB_INDEX, text: count > 99 ? '99+' : String(count) });
    } else {
      uni.removeTabBarBadge({ index: CART_TAB_INDEX });
    }
  } catch {
    // 网络异常时保持现状，不阻塞页面
  }
}
