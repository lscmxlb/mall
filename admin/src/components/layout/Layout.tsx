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
    <AntdLayout style={{ minHeight: '100vh' }}>
      <Sider width={200} theme="light">
        <Sidebar />
      </Sider>
      <AntdLayout>
        <Header />
        <AntdContent>
          <Content />
        </AntdContent>
      </AntdLayout>
    </AntdLayout>
  );
};

export default AppLayout;