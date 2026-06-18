import React from 'react';
import { TabBar } from 'antd-mobile';
import { useNavigate, useLocation } from 'react-router-dom';
import { useCartCount } from '../hooks/useCartCount';

function IconHome({ active }: { active?: boolean }) {
  return (
    <svg viewBox="0 0 24 24" width="24" height="24" fill={active ? '#1677ff' : '#666'}>
      <path d="M10 20v-6h4v6h5v-8h3L12 3 2 12h3v8z" />
    </svg>
  );
}

function IconCategory({ active }: { active?: boolean }) {
  return (
    <svg viewBox="0 0 24 24" width="24" height="24" fill={active ? '#1677ff' : '#666'}>
      <path d="M4 8h4V4H4v4zm6 12h4v-4h-4v4zm-6 0h4v-4H4v4zm0-6h4v-4H4v4zm6 0h4v-4h-4v4zm6-10v4h4V4h-4zm-6 4h4V4h-4v4zm6 6h4v-4h-4v4zm0 6h4v-4h-4v4z" />
    </svg>
  );
}

function IconCart({ active }: { active?: boolean }) {
  return (
    <svg viewBox="0 0 24 24" width="24" height="24" fill={active ? '#1677ff' : '#666'}>
      <path d="M7 18c-1.1 0-1.99.9-1.99 2S5.9 22 7 22s2-.9 2-2-.9-2-2-2zM1 2v2h2l3.6 7.59-1.35 2.45c-.16.28-.25.61-.25.96 0 1.1.9 2 2 2h12v-2H7.42c-.14 0-.25-.11-.25-.25l.03-.12.9-1.63h7.45c.75 0 1.41-.41 1.75-1.03l3.58-6.49A1.003 1.003 0 0020 4H5.21l-.94-2H1zm16 16c-1.1 0-1.99.9-1.99 2s.89 2 1.99 2 2-.9 2-2-.9-2-2-2z" />
    </svg>
  );
}

function IconUser({ active }: { active?: boolean }) {
  return (
    <svg viewBox="0 0 24 24" width="24" height="24" fill={active ? '#1677ff' : '#666'}>
      <path d="M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z" />
    </svg>
  );
}

const tabs = [
  { key: '/h5', title: '首页', icon: <IconHome /> as React.ReactNode, activeIcon: <IconHome active /> as React.ReactNode },
  { key: '/h5/products', title: '分类', icon: <IconCategory /> as React.ReactNode, activeIcon: <IconCategory active /> as React.ReactNode },
  { key: '/h5/cart', title: '购物车', icon: <IconCart /> as React.ReactNode, activeIcon: <IconCart active /> as React.ReactNode },
  { key: '/h5/user', title: '我的', icon: <IconUser /> as React.ReactNode, activeIcon: <IconUser active /> as React.ReactNode },
];

export default function H5TabBar() {
  const navigate = useNavigate();
  const location = useLocation();
  const cartCount = useCartCount();

  const showTabBar = ['/h5', '/h5/', '/h5/products', '/h5/cart', '/h5/user'].includes(
    location.pathname,
  );

  if (!showTabBar) return null;

  const activeKey = location.pathname === '/h5/' ? '/h5' : location.pathname;

  return (
    <div className="h5-tab-bar">
      <TabBar
        activeKey={activeKey}
        onChange={(key) => navigate(key)}
        safeArea
      >
        {tabs.map((tab) => {
          const isActive = activeKey === tab.key;
          return (
            <TabBar.Item
              key={tab.key}
              icon={isActive ? tab.activeIcon : tab.icon}
              title={tab.title}
              badge={tab.key === '/h5/cart' && cartCount > 0 ? cartCount : undefined}
            />
          );
        })}
      </TabBar>
    </div>
  );
}
