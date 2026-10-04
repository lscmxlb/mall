import React, { useState } from 'react';
import { Card, Form, Input, InputNumber, Button, Table, message, Space } from 'antd';
import { UserDeleteOutlined } from '@ant-design/icons';
import { userSoftDeleteApi, integralAdjustApi } from '../../services/api';

const UserSoftDelete: React.FC = () => {
  const [loading, setLoading] = useState(false);

  const handleDeactivate = async () => {
    setLoading(true);
    try {
      await userSoftDeleteApi.deactivate();
      message.success('账号已注销');
    } catch { message.error('注销失败'); }
    finally { setLoading(false); }
  };

  return (
    <div>
      <h2><UserDeleteOutlined /> 账号注销</h2>
      <Card>
        <p>注销后，您的账号将被软删除，个人信息将被匿名化处理。</p>
        <Button danger icon={<UserDeleteOutlined />} onClick={handleDeactivate} loading={loading}>
          确认注销账号
        </Button>
      </Card>
    </div>
  );
};

const IntegralAdjust: React.FC = () => {
  const [loading, setLoading] = useState(false);

  const handleAdjust = async (values: any) => {
    setLoading(true);
    try {
      await integralAdjustApi.adjust(values.user_id, { amount: values.amount, reason: values.reason });
      message.success('积分调整成功');
    } catch { message.error('调整失败'); }
    finally { setLoading(false); }
  };

  return (
    <div style={{ marginTop: 24 }}>
      <h2>积分调整（管理员）</h2>
      <Card style={{ maxWidth: 500 }}>
        <Form onFinish={handleAdjust} layout="vertical">
          <Form.Item name="user_id" label="用户ID" rules={[{ required: true }]}>
            <InputNumber style={{ width: '100%' }} min={1} />
          </Form.Item>
          <Form.Item name="amount" label="调整数量（正数增加，负数减少）" rules={[{ required: true }]}>
            <InputNumber style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="reason" label="原因">
            <Input />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit" loading={loading}>调整积分</Button>
          </Form.Item>
        </Form>
      </Card>
    </div>
  );
};

const UserManagement: React.FC = () => (
  <div>
    <UserSoftDelete />
    <IntegralAdjust />
  </div>
);

export default UserManagement;
