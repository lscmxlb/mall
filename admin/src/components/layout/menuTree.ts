import type { MenuNode } from '../../services/rbacApi';
import { RBAC_MENU_CACHE } from '../../utils/permissions';

export interface MenuLeaf {
  name: string;
  path: string;
  group: string;
  icon: string;
}

/** 读取本地缓存的菜单树（首屏可立即渲染，接口返回后再刷新） */
export const readCachedTree = (): MenuNode[] => {
  try {
    const raw = localStorage.getItem(RBAC_MENU_CACHE);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed.results) ? parsed.results : [];
  } catch {
    return [];
  }
};

/** 拍平菜单树，得到所有可跳转的叶子菜单（带所属分组名） */
export const flattenLeaves = (nodes: MenuNode[], group = ''): MenuLeaf[] =>
  nodes.flatMap((node) => {
    const children = node.children || [];
    if (children.length === 0) {
      return node.route_path
        ? [{ name: node.menu_name, path: node.route_path, group, icon: node.icon }]
        : [];
    }
    const nextGroup = node.menu_type === 1 || node.menu_name ? node.menu_name : group;
    return flattenLeaves(children, nextGroup);
  });

/** 按路径找菜单叶子及其所属分组，用于顶栏面包屑 */
export const findCrumb = (nodes: MenuNode[], pathname: string): { group: string; name: string } | null => {
  for (const node of nodes) {
    const children = node.children || [];
    if (children.length === 0) {
      if (node.route_path === pathname) return { group: '', name: node.menu_name };
      continue;
    }
    const found = findCrumb(children, pathname);
    if (found) {
      return { group: found.group || node.menu_name, name: found.name };
    }
  }
  return null;
};
