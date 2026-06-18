import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Input, Tag } from 'antd';
import { SearchOutlined, PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import { systemConfigApi } from '../services/batchApi';

const SystemConfigList = () => {
  const [configs, setConfigs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({
    current: 1,
    pageSize: 20,
    total: 0
  });
  const [search, setSearch] = useState('');

  const columns = [
    {
      title: '配置键',
      dataIndex: 'key',
      key: 'key',
      render: (text: string) => <code>{text}</code>
    },
    {
      title: '配置值',
      dataIndex: 'value',
      key: 'value',
      render: (value: any) => (
        <div style={{ maxWidth: 300, overflow: 'hidden', textOverflow: 'ellipsis' }}>
          {typeof value === 'object' ? JSON.stringify(value).substring(0, 50) + '...' : String(value)}
        </div>
      )
    },
    {
      title: '描述',
      dataIndex: 'description',
      key: 'description',
      ellipsis: true
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (text: string) => new Date(text).toLocaleDateString()
    },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: any) => (
        <Space size="middle">
          <Button icon={<EditOutlined />} size="small">编辑</Button>
          <Button icon={<DeleteOutlined />} size="small" danger>删除</Button>
        </Space>
      )
    }
  ];

  const fetchConfigs = async () => {
    setLoading(true);
    try {
      const response = await systemConfigApi.list();
      setConfigs(response.data.results || response.data);
      setPagination({
        current: response.data.page || 1,
        pageSize: response.data.page_size || 20,
        total: response.data.count || 0
      });
    } catch (error) {
      console.error('获取系统配置失败:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchConfigs();
  }, []);

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>系统配置管理</h2>
        <Button icon={<PlusOutlined />} type="primary">新建配置</Button>
      </div>
      
      <div style={{ marginBottom: 16 }}>
        <Input 
          placeholder="搜索配置键"
          prefix={<SearchOutlined />}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      <Table
        columns={columns}
        dataSource={configs}
        rowKey="key"
        loading={loading}
        pagination={{
          current: pagination.current,
          pageSize: pagination.pageSize,
          total: pagination.total,
          showSizeChanger: true,
          showTotal: total => `共 ${total} 条`
        }}
      />
    </div>
  );
};

export default SystemConfigList;