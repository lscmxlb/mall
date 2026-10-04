import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Tag, message, Modal, Form, Input } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import { fetchSystemConfigs, createSystemConfig, updateSystemConfig, deleteSystemConfig } from '../../services/systemService';

interface SystemConfig {
  key: string;
  value: any;
  description: string;
  created_at: string;
  updated_at: string;
}

const SystemConfigList: React.FC = () => {
  const [configs, setConfigs] = useState<SystemConfig[]>([]);
  const [loading, setLoading] = useState(true);
  const [form] = Form.useForm();
  const [editingKey, setEditingKey] = useState<string | null>(null);

  useEffect(() => {
    loadSystemConfigs();
  }, []);

  const loadSystemConfigs = async () => {
    try {
      setLoading(true);
      const data = await fetchSystemConfigs();
      setConfigs(data);
    } catch (error) {
      console.error('Failed to load system configs:', error);
      message.error('加载系统配置失败');
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async (values: any) => {
    try {
      await createSystemConfig(values);
      message.success('系统配置创建成功');
      form.resetFields();
      loadSystemConfigs();
    } catch (error) {
      console.error('Failed to create system config:', error);
      message.error('创建系统配置失败');
    }
  };

  const handleUpdate = async (key: string, values: any) => {
    try {
      await updateSystemConfig(key, values);
      message.success('系统配置更新成功');
      setEditingKey(null);
      loadSystemConfigs();
    } catch (error) {
      console.error('Failed to update system config:', error);
      message.error('更新系统配置失败');
    }
  };

  const handleDelete = async (key: string) => {
    Modal.confirm({
      title: '确认删除',
      content: `确定要删除配置项 "${key}" 吗？`,
      okText: '确认',
      cancelText: '取消',
      onOk: async () => {
        try {
          await deleteSystemConfig(key);
          message.success('系统配置已删除');
          loadSystemConfigs();
        } catch (error) {
          console.error('Failed to delete system config:', error);
          message.error('删除系统配置失败');
        }
      },
    });
  };

  const columns = [
    {
      title: '配置键',
      dataIndex: 'key',
      key: 'key',
      ellipsis: true,
    },
    {
      title: '值',
      dataIndex: 'value',
      key: 'value',
      render: (text: any) => (
        <div style={{ maxWidth: '200px', overflow: 'hidden', textOverflow: 'ellipsis' }}>
          {typeof text === 'object' ? JSON.stringify(text) : text}
        </div>
      ),
    },
    {
      title: '描述',
      dataIndex: 'description',
      key: 'description',
      ellipsis: true,
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (text: string) => new Date(text).toLocaleString(),
    },
    {
      title: '更新时间',
      dataIndex: 'updated_at',
      key: 'updated_at',
      render: (text: string) => new Date(text).toLocaleString(),
    },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: SystemConfig) => (
        <Space size="middle">
          <Button 
            icon={<EditOutlined />} 
            size="small"
            onClick={() => {
              setEditingKey(record.key);
              form.setFieldsValue({
                key: record.key,
                value: record.value,
                description: record.description,
              });
            }}
          >
            编辑
          </Button>
          <Button 
            icon={<DeleteOutlined />} 
            size="small"
            danger
            onClick={() => handleDelete(record.key)}
          >
            删除
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: '16px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h3>系统配置列表</h3>
        <Button 
          type="primary" 
          icon={<PlusOutlined />}
          onClick={() => {
            setEditingKey('new');
            form.resetFields();
          }}
        >
          创建配置
        </Button>
      </div>
      
      {/* 创建/编辑表单 */}
      {editingKey && (
        <div style={{ marginBottom: '24px', padding: '16px', backgroundColor: '#f5f5f5', borderRadius: '8px' }}>
          <Form 
            form={form}
            layout="vertical"
            onFinish={editingKey === 'new' ? handleCreate : (values) => handleUpdate(editingKey, values)}
            initialValues={{ key: '', value: '', description: '' }}
          >
            <Form.Item 
              name="key"
              label="配置键"
              rules={[{ required: true, message: '请输入配置键' }]}
            >
              <Input placeholder="例如: api_timeout" />
            </Form.Item>
            
            <Form.Item 
              name="value"
              label="值"
              rules={[{ required: true, message: '请输入值' }]}
            >
              <Input.TextArea rows={3} placeholder="JSON格式或字符串值" />
            </Form.Item>
            
            <Form.Item 
              name="description"
              label="描述"
            >
              <Input.TextArea rows={2} placeholder="配置项的描述" />
            </Form.Item>
            
            <Form.Item>
              <Space>
                <Button type="primary" htmlType="submit">
                  {editingKey === 'new' ? '创建' : '更新'}
                </Button>
                <Button onClick={() => {
                  setEditingKey(null);
                  form.resetFields();
                }}>
                  取消
                </Button>
              </Space>
            </Form.Item>
          </Form>
        </div>
      )}
      
      <Table 
        columns={columns} 
        dataSource={configs} 
        rowKey="key" 
        loading={loading}
        pagination={{ pageSize: 10 }}
      />
    </div>
  );
};

export default SystemConfigList;