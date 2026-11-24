import React, { useEffect, useMemo, useState } from 'react';
import { Layout, Button, Dropdown, Avatar, Badge, Select, AutoComplete, Input } from 'antd';
import {
  LogoutOutlined, ShoppingCartOutlined, GlobalOutlined, BellOutlined, SearchOutlined,
} from '@ant-design/icons';
import { useLocation, useNavigate } from 'react-router-dom';
import { cartApi } from '../../services/api';
import { authApi } from '../../services/apiClient';
import { clearAuthData } from '../../utils/auth';
import { clearPermissionKeys } from '../../utils/permissions';
import { useI18n } from '../../i18n';
import { findCrumb, flattenLeaves, readCachedTree } from './menuTree';

const { Header } = Layout;

const AppHeader: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { locale, languages, setLocale } = useI18n();
  const [cartCount, setCartCount] = useState(0);
  const [keyword, setKeyword] = useState('');

  const userStr = localStorage.getItem('user_info');
  const user = (() => {
    try {
      return userStr ? JSON.parse(userStr) : { name: '管理员' };
    } catch {
      return { name: '管理员' };
    }
  })();

  const userName = typeof user.name === 'string' && user.name ? user.name : '管理员';
  const userRole = typeof user.role === 'string' && user.role
    ? user.role
    : user.role?.name || user.role_name || '管理员';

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
      key: 'logout',
      label: '退出登录',
      icon: <LogoutOutlined />,
      onClick: handleLogout,
    },
  ];

  // 面包屑：优先用后端下发的菜单名，找不到时退回路由路径
  const crumb = useMemo(() => findCrumb(readCachedTree(), location.pathname), [location.pathname]);

  // 全局搜索：在已授权菜单里匹配，点击直接跳页面
  const searchOptions = useMemo(() => {
    const leaves = flattenLeaves(readCachedTree());
    const kw = keyword.trim().toLowerCase();
    const matched = kw
      ? leaves.filter((leaf) => leaf.name.toLowerCase().includes(kw) || leaf.path.toLowerCase().includes(kw))
      : leaves.slice(0, 8);
    return matched.map((leaf) => ({
      value: leaf.path,
      label: (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span>{leaf.name}</span>
          {leaf.group ? <span style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--text-3)' }}>{leaf.group}</span> : null}
        </div>
      ),
    }));
  }, [keyword]);

  return (
    <Header className="admin-topbar">
      <div className="admin-crumb">
        {crumb?.group ? (
          <>
            <span>{crumb.group}</span>
            <span className="sep">/</span>
          </>
        ) : null}
        <b>{crumb?.name || '工作台'}</b>
      </div>

      <AutoComplete
        className="admin-global-search"
        value={keyword}
        options={searchOptions}
        onSearch={setKeyword}
        onChange={(value) => setKeyword(value)}
        onSelect={(path) => {
          setKeyword('');
          navigate(path);
        }}
      >
        <Input
          allowClear
          prefix={<SearchOutlined style={{ color: 'var(--text-3)' }} />}
          placeholder="搜索菜单、订单、商品…"
          suffix={<span style={{ fontSize: 11, color: 'var(--text-3)' }}>⌘K</span>}
        />
      </AutoComplete>

      <div className="admin-topbar-right">
        <Select
          size="small"
          variant="borderless"
          value={locale || undefined}
          onChange={setLocale}
          suffixIcon={<GlobalOutlined />}
          options={languages.map((language) => ({ value: language.code, label: language.name }))}
          style={{ minWidth: 96 }}
        />
        <Badge count={cartCount} size="small" offset={[-2, 4]}>
          <Button
            type="text"
            icon={<ShoppingCartOutlined />}
            onClick={() => navigate('/cart')}
          />
        </Badge>
        <Button type="text" icon={<BellOutlined />} />
        <Dropdown menu={{ items: menuItems }} placement="bottomRight">
          <div className="admin-topbar-user">
            <Avatar size={30} style={{ background: 'linear-gradient(135deg,#38bdf8,#6366f1)' }}>
              {userName.slice(0, 1)}
            </Avatar>
            <div>
              <div className="u-name">{userName}</div>
              <div className="u-role">{userRole}</div>
            </div>
          </div>
        </Dropdown>
      </div>
    </Header>
  );
};

export default AppHeader;
