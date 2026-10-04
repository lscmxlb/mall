import React, { useState } from 'react';
import { Card, Button, message } from 'antd';
import { ToolOutlined } from '@ant-design/icons';

const ScheduledTaskManagement: React.FC = () => {
  return (
    <Card>
      <div style={{ textAlign: 'center', padding: '60px 0' }}>
        <ToolOutlined style={{ fontSize: 48, color: '#d9d9d9', marginBottom: 16 }} />
        <h3>定时任务管理</h3>
        <p style={{ color: '#999' }}>该功能正在开发中，敬请期待。</p>
      </div>
    </Card>
  );
};

export default ScheduledTaskManagement;
