import React, { useState, useEffect } from 'react';
import { Layout, Button, Dropdown, Avatar, Badge } from 'antd';
import { UserOutlined, LogoutOutlined, ShoppingCartOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { cartApi } from '../../services/api';
import { authApi } from '../../services/apiClient';
import { clearAuthData } from '../../utils/auth';
import { clearPermissionKeys } from '../../utils/permissions';

const { Header } = Layout;

const AppHeader: React.FC = () => {
  const navigate = useNavigate();
  const [cartCount, setCartCount] = useState(0);
  const userStr = localStorage.getItem('user_info');
  const user = userStr ? JSON.parse(userStr) : { name: '管理员' };

  useEffect(() => {
    cartApi.count().then((res: any) => {
      setCartCount(res.count || 0);
    }).catch(() => {});
  }, []);

  const handleLogout = () => {
    authApi.logout().catch(() => {});
    localStorage.removeItem('token');
    clearAuthData();
    clearPermissionKeys();
    navigate('/login');
  };

  const menuItems = [
    {
      key: '1',
      label: (
        <Button type="text" onClick={handleLogout} icon={<LogoutOutlined />}>
          退出登录
        </Button>
      ),
    },
  ];

  return (
    <Header style={{ padding: 0, background: '#fff', borderBottom: '1px solid #e8e8e8' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center' }}>
          <h2 style={{ margin: 0, color: '#1890ff' }}>Django Admin</h2>
        </div>
        <div style={{ display: 'flex', alignItems: 'center' }}>
          <Badge count={cartCount} offset={[-5, 5]}>
            <Button
              type="text"
              icon={<ShoppingCartOutlined />}
              onClick={() => navigate('/cart')}
              style={{ marginRight: 12 }}
            >
              购物车
            </Button>
          </Badge>
          <Dropdown menu={{ items: menuItems }} placement="bottomRight">
            <Button type="text" style={{ padding: '0 12px' }}>
              <Avatar size="small" icon={<UserOutlined />} />
              <span style={{ marginLeft: 8 }}>{user.name}</span>
            </Button>
          </Dropdown>
        </div>
      </div>
    </Header>
  );
};

export default AppHeader;
