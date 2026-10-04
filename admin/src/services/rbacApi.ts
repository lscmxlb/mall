import { apiClient } from './apiClient';

export interface MenuNode {
  id: number;
  parent_id: number | null;
  menu_name: string;
  menu_type: number;
  route_path: string;
  icon: string;
  sort_order: number;
  permission_key: string | null;
  children: MenuNode[];
}

export interface MyMenuPayload {
  results: MenuNode[];
  permission_keys: string[];
  data_scope: string;
}

export const rbacApi = {
  fetchMyMenuTree: async (): Promise<MyMenuPayload> => {
    const res = await apiClient.get('/roles/menus/mine/');
    return res.data;
  },
};
