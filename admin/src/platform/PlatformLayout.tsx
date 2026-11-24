import React, { useEffect, useMemo, useState } from 'react';
import { Avatar, Dropdown, Layout, Menu, message } from 'antd';
import type { MenuProps } from 'antd';
import {
  ApiOutlined,
  AppstoreOutlined,
  CalendarOutlined,
  DashboardOutlined,
  GlobalOutlined,
  LogoutOutlined,
  ShopOutlined,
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
    <Layout style={{ minHeight: '100vh', background: 'var(--bg)' }}>
      <Sider width={236} theme="light" className="admin-sider">
        <div className="admin-sider-brand">
          <div className="admin-sider-logo">云</div>
          <div>
            <div className="admin-sider-title">云河优选</div>
            <div className="admin-sider-sub">平台控制台</div>
          </div>
        </div>
        <div className="admin-sider-nav">
          <Menu
            mode="inline"
            selectedKeys={[location.pathname]}
            items={items}
            style={{ borderRight: 0 }}
          />
        </div>
      </Sider>
      <Layout style={{ background: 'var(--bg)' }}>
        <Header
          className="admin-topbar"
        >
          <div className="admin-crumb">
            <span>控制平面</span>
            <span className="sep">/</span>
            <b>SaaS 租户管控</b>
          </div>
          <div className="admin-topbar-right">
            <Dropdown menu={{ items: menuItems }} placement="bottomRight">
              <div className="admin-topbar-user">
                <Avatar size={30} style={{ background: 'linear-gradient(135deg,#38bdf8,#6366f1)' }}>
                  {(user?.username || '管').slice(0, 1)}
                </Avatar>
                <div>
                  <div className="u-name">{user?.username || '平台管理员'}</div>
                  <div className="u-role">平台超管</div>
                </div>
              </div>
            </Dropdown>
          </div>
        </Header>
        <Content className="admin-content">
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
};

export default PlatformLayout;
