import { appnavApi } from '@/api/appnav';
import { t } from '@/i18n';

const TAB_PAGES = [
  '/pages/index/index',
  '/pages/category/index',
  '/pages/cart/index',
  '/pages/user/index',
];

export async function applyTabbarConfig(): Promise<void> {
  try {
    const items = await appnavApi.tabbar();
    if (!items.length) return;
    const byPage = new Map(
      items.map((item) => [item.target_path.split('?')[0], item]),
    );
    TAB_PAGES.forEach((page, index) => {
      const item = byPage.get(page);
      if (!item) return;
      uni.setTabBarItem({
        index,
        text: t(item.name || ''),
        fail: () => {},
      });
    });
  } catch {
    // 未配置或接口不可用时保留 pages.json 默认文案
  }
}
