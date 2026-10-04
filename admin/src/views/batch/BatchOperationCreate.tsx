import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, Card, Form, Input, Select, message, Space } from 'antd';
import { ArrowLeftOutlined } from '@ant-design/icons';
import { apiClient } from '../../services/apiClient';

const { TextArea } = Input;

const BatchOperationCreate: React.FC = () => {
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const onFinish = async (values: any) => {
    setLoading(true);
    try {
      await apiClient.post('/batch/batch-operations/create/', values);
      message.success('批量操作创建成功');
      navigate('/batch/operations');
    } catch (err: any) {
      message.error(err?.message || '创建失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <Button
        icon={<ArrowLeftOutlined />}
        onClick={() => navigate('/batch/operations')}
        style={{ marginBottom: '16px' }}
      >
        返回批量操作列表
      </Button>

      <Card title="创建批量操作">
        <Form layout="vertical" onFinish={onFinish} initialValues={{ operation_type: 'delete' }}>
          <Form.Item name="operation_type" label="操作类型" rules={[{ required: true, message: '请选择操作类型' }]}>
            <Select>
              <Select.Option value="delete">删除</Select.Option>
              <Select.Option value="enable">启用</Select.Option>
              <Select.Option value="disable">禁用</Select.Option>
              <Select.Option value="export">导出</Select.Option>
              <Select.Option value="import">导入</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item name="description" label="描述" rules={[{ required: true, message: '请输入描述' }]}>
            <TextArea rows={3} placeholder="请说明此批量操作的目的" />
          </Form.Item>
          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit" loading={loading}>创建</Button>
              <Button onClick={() => navigate('/batch/operations')}>取消</Button>
            </Space>
          </Form.Item>
        </Form>
      </Card>
    </div>
  );
};

export default BatchOperationCreate;
