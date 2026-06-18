import React, { useState, useEffect } from 'react';
import { Button, Table, Space, Tag, message, Modal, Form, Input, DatePicker } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, ReloadOutlined } from '@ant-design/icons';
import { fetchCacheEntries, createCacheEntry, deleteCacheEntry } from '../../services/cacheService';

interface CacheEntry {
  key: string;
  value: any;
  expires_at: string | null;
  created_at: string;
  updated_at: string;
}

const CacheManagement: React.FC = () => {
  const [entries, setEntries] = useState<CacheEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [form] = Form.useForm();
  const [confirmLoading, setConfirmLoading] = useState(false);

  useEffect(() => {
    loadCacheEntries();
  }, []);

  const loadCacheEntries = async () => {
    try {
      setLoading(true);
      const data = await fetchCacheEntries();
      setEntries(data);
    } catch (error) {
      console.error('Failed to load cache entries:', error);
      message.error('加载缓存条目失败');
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async (values: any) => {
    try {
      await createCacheEntry(values);
      message.success('缓存条目创建成功');
      form.resetFields();
      loadCacheEntries();
    } catch (error) {
      console.error('Failed to create cache entry:', error);
      message.error('创建缓存条目失败');
    }
  };

  const handleDelete = async (key: string) => {
    Modal.confirm({
      title: '确认删除',
      content: `确定要删除缓存条目 "${key}" 吗？`,
      okText: '确认',
      cancelText: '取消',
      onOk: async () => {
        try {
          setConfirmLoading(true);
          await deleteCacheEntry(key);
          message.success('缓存条目已删除');
          loadCacheEntries();
        } catch (error) {
          console.error('Failed to delete cache entry:', error);
          message.error('删除缓存条目失败');
        } finally {
          setConfirmLoading(false);
        }
      },
    });
  };

  const getStatusTag = (expiresAt: string | null) => {
    if (!expiresAt) {
      return <Tag color="default">永不过期</Tag>;
    }
    const now = new Date();
    const expireDate = new Date(expiresAt);
    if (now > expireDate) {
      return <Tag color="error">已过期</Tag>;
    }
    return <Tag color="processing">有效</Tag>;
  };

  const columns = [
    {
      title: '缓存键',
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
      title: '状态',
      key: 'status',
      render: (_: any, record: CacheEntry) => getStatusTag(record.expires_at),
    },
    {
      title: '过期时间',
      dataIndex: 'expires_at',
      key: 'expires_at',
      render: (text: string | null) => text ? new Date(text).toLocaleString() : '-',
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
      render: (_: any, record: CacheEntry) => (
        <Space size="middle">
          <Button 
            icon={<DeleteOutlined />} 
            size="small"
            danger
            onClick={() => handleDelete(record.key)}
            loading={confirmLoading}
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
        <h2>缓存管理</h2>
        <Button 
          type="primary" 
          icon={<PlusOutlined />}
          onClick={() => {
            form.resetFields();
          }}
        >
          创建缓存条目
        </Button>
      </div>
      
      {/* 创建表单 */}
      <div style={{ marginBottom: '24px', padding: '16px', backgroundColor: '#f5f5f5', borderRadius: '8px' }}>
        <Form 
          form={form}
          layout="vertical"
          onFinish={handleCreate}
          initialValues={{ key: '', value: '', expires_at: null }}
        >
          <Form.Item 
            name="key"
            label="缓存键"
            rules={[{ required: true, message: '请输入缓存键' }]}
          >
            <Input placeholder="例如: user_preferences_123" />
          </Form.Item>
          
          <Form.Item 
            name="value"
            label="值"
            rules={[{ required: true, message: '请输入值' }]}
          >
            <Input.TextArea rows={3} placeholder="JSON格式或字符串值" />
          </Form.Item>
          
          <Form.Item 
            name="expires_at"
            label="过期时间"
          >
            <DatePicker showTime format="YYYY-MM-DD HH:mm:ss" />
          </Form.Item>
          
          <Form.Item>
            <Button type="primary" htmlType="submit">
              创建缓存条目
            </Button>
          </Form.Item>
        </Form>
      </div>
      
      <Table 
        columns={columns} 
        dataSource={entries} 
        rowKey="key" 
        loading={loading}
        pagination={{ pageSize: 10 }}
      />
    </div>
  );
};

export default CacheManagement;