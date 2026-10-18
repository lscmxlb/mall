import { http } from './client';

export interface AppNavItem {
  id: number;
  name?: string;
  nav_name?: string;
  icon: string;
  active_icon?: string;
  target_type: 'page' | 'url' | 'miniapp';
  target_path: string;
  sort_order: number;
  is_active: boolean;
  need_login?: boolean;
}

interface AppNavList {
  count: number;
  results: AppNavItem[];
}

const fetchList = async (path: string): Promise<AppNavItem[]> => {
  const data = await http.get<AppNavList>(path, { auth: false });
  return data.results || [];
};

export const appnavApi = {
  tabbar: () => fetchList('/api/appnav/tabbar/'),
  home: () => fetchList('/api/appnav/home/'),
  center: () => fetchList('/api/appnav/center/'),
};
