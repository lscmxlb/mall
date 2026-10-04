import React from 'react';
import { Layout, Menu, Card } from 'antd';
import { 
  DashboardOutlined, 
  ApiOutlined, 
  MonitorOutlined, 
  SettingOutlined,
  ScheduleOutlined,
  HeartOutlined
} from '@ant-design/icons';
import { Link, Outlet, useLocation } from 'react-router-dom';

const { Sider, Content } = Layout;

const APIManagementLayout: React.FC = () => {
  const location = useLocation();
  
  // Get the current active menu item based on the URL path
  const getActiveKey = () => {
    if (location.pathname === '/api-management') return 'dashboard';
    if (location.pathname.startsWith('/api-management/specs')) return 'specs';
    if (location.pathname.startsWith('/api-management/endpoints')) return 'endpoints';
    if (location.pathname.startsWith('/api-management/health')) return 'health';
    if (location.pathname.startsWith('/api-management/maintenance')) return 'maintenance';
    return 'dashboard';
  };

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider width={200} className="site-layout-background">
        <Menu
          mode="inline"
          defaultSelectedKeys={['dashboard']}
          selectedKeys={[getActiveKey()]}
          style={{ height: '100%', borderRight: 0 }}
        >
          <Menu.Item key="dashboard" icon={<DashboardOutlined />}>
            <Link to="/api-management">API仪表盘</Link>
          </Menu.Item>
          <Menu.Item key="specs" icon={<ApiOutlined />}>
            <Link to="/api-management/specs">API规范管理</Link>
          </Menu.Item>
          <Menu.Item key="endpoints" icon={<MonitorOutlined />}>
            <Link to="/api-management/endpoints">端点监控</Link>
          </Menu.Item>
          <Menu.Item key="health" icon={<HeartOutlined />}>
            <Link to="/api-management/health">系统健康</Link>
          </Menu.Item>
          <Menu.Item key="maintenance" icon={<ScheduleOutlined />}>
            <Link to="/api-management/maintenance">维护任务</Link>
          </Menu.Item>
        </Menu>
      </Sider>
      <Layout>
        <Content style={{ margin: '24px 16px 0', overflow: 'initial' }}>
          <Card>
            <Outlet />
          </Card>
        </Content>
      </Layout>
    </Layout>
  );
};

export default APIManagementLayout;