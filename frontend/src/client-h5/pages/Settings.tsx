import React, { useState } from 'react';
import { List, Switch, Button, Toast } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { clearUser } from '../api/auth';

export default function SettingsPage() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [notifications, setNotifications] = useState(true);

  const handleClearCache = () => {
    localStorage.removeItem('h5_user');
    Toast.show({ icon: 'success', content: '缓存已清除' });
  };

  const handleLogout = async () => {
    await logout();
    clearUser();
    navigate('/h5/login');
  };

  return (
    <div className="h5-page h5-settings">
      <div className="h5-detail-header">
        <span onClick={() => navigate(-1)} style={{ fontSize: 20, cursor: 'pointer' }}>←</span>
        <span>设置</span>
        <div style={{ width: 20 }} />
      </div>

      <List header="通知">
        <List.Item
          extra={
            <Switch
              checked={notifications}
              onChange={setNotifications}
            />
          }
        >
          推送通知
        </List.Item>
      </List>

      <List header="账号">
        <List.Item
          arrow
          onClick={() => navigate('/h5/addresses')}
        >
          收货地址管理
        </List.Item>
        <List.Item arrow>
          修改密码
        </List.Item>
      </List>

      <List header="其他">
        <List.Item arrow onClick={handleClearCache}>
          清除缓存
        </List.Item>
        <List.Item arrow>
          关于我们
        </List.Item>
        <List.Item>
          版本: 1.0.0
        </List.Item>
      </List>

      <div style={{ padding: '24px 16px' }}>
        <Button
          block
          fill="outline"
          color="danger"
          onClick={handleLogout}
        >
          退出登录
        </Button>
      </div>
    </div>
  );
}
