/** 后台配置的站点链接（H5 路由 /diy/<code>、/h5/...）到 uniapp 页面的映射与跳转 */

const TAB_PAGES = [
  '/pages/index/index',
  '/pages/category/index',
  '/pages/cart/index',
  '/pages/user/index',
];

interface ParsedLink {
  path: string;
  search: string;
}

function parseLink(link: string): ParsedLink {
  if (/^https?:\/\//i.test(link)) {
    // 小程序环境不保证存在 URL 构造器，用正则提取 path/search
    const matched = link.match(/^https?:\/\/[^/]+(\/[^?#]*)?(\?[^#]*)?/i);
    return { path: (matched && matched[1]) || '/', search: (matched && matched[2]) || '' };
  }
  const index = link.indexOf('?');
  return {
    path: index >= 0 ? link.slice(0, index) : link,
    search: index >= 0 ? link.slice(index) : '',
  };
}

/**
 * 将 H5 站点地址映射为 uniapp 页面路径：
 * - /diy/<pageCode>（含完整域名）→ /pages/diy/index?pageCode=<pageCode>
 * - /h5/products/<id>、/h5/products?category_id=... 等商城路由
 * 无法识别时原样返回（外链由调用方用 webview 打开）。
 */
export function mapSiteLink(link: string): string {
  const { path, search } = parseLink(link);
  if (path === '/h5' || path === '/h5/') return '/pages/index/index';
  const product = path.match(/^\/h5\/products\/(\d+)\/?$/);
  if (product) return `/pages/product/detail?id=${product[1]}`;
  if (path.startsWith('/h5/products')) return `/pages/product/list${search}`;
  if (path.startsWith('/h5/cart')) return '/pages/cart/index';
  if (path.startsWith('/h5/orders')) return '/pages/order/list';
  if (path.startsWith('/h5/coupons')) return '/pages/coupon/center';
  if (path.startsWith('/h5/favorites')) return '/pages/favorite/list';
  if (path.startsWith('/h5/messages')) return '/pages/message/list';
  const store = path.match(/^\/h5\/stores\/(\d+)\/?$/);
  if (store) return `/pages/store/detail?id=${store[1]}`;
  if (path.startsWith('/h5/stores')) return '/pages/store/list';
  if (path.startsWith('/h5/user')) return '/pages/user/index';
  const diy = path.match(/^\/diy\/([\w-]+)\/?$/);
  if (diy) return `/pages/diy/index?pageCode=${encodeURIComponent(diy[1])}`;
  return link;
}

/** 打开站点链接：站内路径走原生页面，外链走 webview */
export function openSiteLink(link?: string) {
  if (!link) return;
  if (/^(tel|mailto):/i.test(link)) {
    // #ifdef H5
    window.location.href = link;
    // #endif
    return;
  }
  const target = mapSiteLink(link);
  if (target.startsWith('/pages/')) {
    const base = target.split('?')[0];
    if (TAB_PAGES.includes(base)) {
      uni.switchTab({ url: base });
    } else {
      uni.navigateTo({ url: target });
    }
    return;
  }
  if (/^https?:\/\//i.test(target)) {
    uni.navigateTo({ url: `/pages/webview/index?url=${encodeURIComponent(target)}` });
  }
}
