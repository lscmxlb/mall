import React, { useEffect, useMemo, useState } from 'react';
import { Avatar, Button, Dropdown, Layout, Menu, message } from 'antd';
import type { MenuProps } from 'antd';
import {
  ApiOutlined,
  AppstoreOutlined,
  CalendarOutlined,
  DashboardOutlined,
  GlobalOutlined,
  LogoutOutlined,
  ShopOutlined,
  UserOutlined,
} from '@ant-design/icons';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  CONSOLE_MENU_CACHE,
  consoleApi,
  consoleAuth,
  type ConsoleMenuNode,
} from '../services/consoleApi';

const { Sider, Header, Content } = Layout;

const ICONS: Record<string, React.ReactNode> = {
  DashboardOutlined: <DashboardOutlined />,
  ShopOutlined: <ShopOutlined />,
  GlobalOutlined: <GlobalOutlined />,
  AppstoreOutlined: <AppstoreOutlined />,
  CalendarOutlined: <CalendarOutlined />,
  ApiOutlined: <ApiOutlined />,
};

const readCachedTree = (): ConsoleMenuNode[] => {
  try {
    const raw = localStorage.getItem(CONSOLE_MENU_CACHE);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed.results) ? parsed.results : [];
  } catch {
    return [];
  }
};

const toMenuItems = (nodes: ConsoleMenuNode[], navigate: (path: string) => void): MenuProps['items'] =>
  nodes.map((node) => {
    const hasChildren = node.children && node.children.length > 0;
    if (hasChildren) {
      return {
        key: `dir-${node.id}`,
        icon: node.icon ? ICONS[node.icon] : null,
        label: node.menu_name,
        children: toMenuItems(node.children, navigate),
      };
    }
    return {
      key: node.route_path,
      icon: node.icon ? ICONS[node.icon] : null,
      label: node.menu_name,
      onClick: () => navigate(node.route_path),
    };
  });

const PlatformLayout: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const [tree, setTree] = useState<ConsoleMenuNode[]>(() => readCachedTree());
  const user = consoleAuth.getUser();

  useEffect(() => {
    let cancelled = false;
    consoleApi
      .myMenus()
      .then((payload) => {
        if (cancelled) return;
        consoleAuth.setPermissionKeys(payload.permission_keys || []);
        localStorage.setItem(CONSOLE_MENU_CACHE, JSON.stringify(payload));
        setTree(payload.results || []);
      })
      .catch((err) => {
        console.error('[PlatformLayout] 平台菜单加载失败:', err);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const items = useMemo(() => toMenuItems(tree, navigate), [tree, navigate]);

  const handleLogout = () => {
    consoleApi.logout().catch(() => {});
    consoleAuth.clear();
    message.success('已退出控制台');
    navigate('/platform/login', { replace: true });
  };

  const menuItems: MenuProps['items'] = [
    {
      key: 'logout',
      icon: <LogoutOutlined />,
      label: '退出控制台',
      onClick: handleLogout,
    },
  ];

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider width={210} theme="light">
        <div
          style={{
            height: 56,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            fontWeight: 600,
            fontSize: 16,
            color: '#1677ff',
            borderBottom: '1px solid #f0f0f0',
          }}
        >
          平台控制台
        </div>
        <Menu
          mode="inline"
          selectedKeys={[location.pathname]}
          items={items}
          style={{ borderRight: 0 }}
        />
      </Sider>
      <Layout>
        <Header
          style={{
            padding: '0 24px',
            background: '#fff',
            borderBottom: '1px solid #e8e8e8',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <span style={{ color: '#595959' }}>SaaS 租户管控 · 控制平面</span>
          <Dropdown menu={{ items: menuItems }} placement="bottomRight">
            <Button type="text">
              <Avatar size="small" icon={<UserOutlined />} />
              <span style={{ marginLeft: 8 }}>{user?.username || '平台管理员'}</span>
            </Button>
          </Dropdown>
        </Header>
        <Content style={{ padding: 24, background: '#f5f5f5' }}>
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
};

export default PlatformLayout;
