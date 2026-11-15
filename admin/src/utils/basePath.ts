const BASE = import.meta.env.BASE_URL.replace(/\/+$/, '');

/** 整页跳转（window.location）不走 react-router，子路径部署时需自行补 basename。 */
export function withBase(path: string): string {
  return `${BASE}${path}`;
}
