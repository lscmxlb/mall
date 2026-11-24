import React, { useEffect } from 'react';
import { Layout as AntdLayout } from 'antd';
import Header from './Header';
import Sidebar from './Sidebar';
import Content from './Content';
import { initSessionManager } from '../../utils/sessionManager';

const { Sider, Content: AntdContent } = AntdLayout;

const AppLayout: React.FC = () => {
  useEffect(() => {
    // 初始化会话管理器
    initSessionManager();
  }, []);

  return (
    <AntdLayout style={{ minHeight: '100vh', background: 'var(--bg)' }}>
      <Sider width={236} theme="light" className="admin-sider">
        <Sidebar />
      </Sider>
      <AntdLayout style={{ background: 'var(--bg)' }}>
        <Header />
        <AntdContent className="admin-content">
          <Content />
        </AntdContent>
      </AntdLayout>
    </AntdLayout>
  );
};

export default AppLayout;
