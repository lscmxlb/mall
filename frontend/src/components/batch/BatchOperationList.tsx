import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Input, Select, DatePicker, Tag, Modal } from 'antd';
import { SearchOutlined, PlusOutlined, EyeOutlined, DeleteOutlined, ReloadOutlined } from '@ant-design/icons';
import { batchApi } from '../services/batchApi';

const { RangePicker } = DatePicker;
const { Option } = Select;

const BatchOperationList = () => {
  const [operations, setOperations] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({
    current: 1,
    pageSize: 20,
    total: 0
  });
  const [filters, setFilters] = useState({
    search: '',
    status: '',
    operationType: ''
  });

  const columns = [
    {
      title: '操作ID',
      dataIndex: 'id',
      key: 'id',
      render: (text: string) => <code>{text.substring(0, 8)}...</code>
    },
    {
      title: '操作类型',
      dataIndex: 'operation_type',
      key: 'operation_type',
      render: (type: string) => {
        const typeMap: Record<string, string> = {
          'delete': '删除',
          'enable': '启用',
          'disable': '禁用',
          'export': '导出',
          'import': '导入'
        };
        return typeMap[type] || type;
      }
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (status: string) => {
        const colorMap: Record<string, string> = {
          'pending': 'blue',
          'processing': 'orange',
          'completed': 'green',
          'failed': 'red'
        };
        const textMap: Record<string, string> = {
          'pending': '待处理',
          'processing': '处理中',
          'completed': '已完成',
          'failed': '失败'
        };
        return <Tag color={colorMap[status]}>{textMap[status]}</Tag>;
      }
    },
    {
      title: '进度',
      dataIndex: 'processed_items',
      key: 'progress',
      render: (_: any, record: any) => (
        <div style={{ display: 'flex', alignItems: 'center' }}>
          <div style={{ width: 120, marginRight: 8 }}>
            {record.processed_items}/{record.total_items}
          </div>
          <div style={{ flex: 1, height: 20, backgroundColor: '#f0f0f0', borderRadius: 4 }}>
            <div 
              style={{ 
                height: '100%', 
                backgroundColor: record.status === 'completed' ? '#52c41a' : 
                               record.status === 'failed' ? '#ff4d4f' : '#1890ff',
                width: `${Math.min(100, (record.processed_items / record.total_items) * 100)}%`,
                borderRadius: 4
              }}
            />
          </div>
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
      render: (text: string) => new Date(text).toLocaleString()
    },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: any) => (
        <Space size="middle">
          <Button icon={<EyeOutlined />} size="small">详情</Button>
          <Button icon={<ReloadOutlined />} size="small" disabled={record.status !== 'completed'}>重新执行</Button>
          <Button icon={<DeleteOutlined />} size="small" danger>删除</Button>
        </Space>
      )
    }
  ];

  const fetchOperations = async () => {
    setLoading(true);
    try {
      const response = await batchApi.list();
      setOperations(response.data.results || response.data);
      setPagination({
        current: response.data.page || 1,
        pageSize: response.data.page_size || 20,
        total: response.data.count || 0
      });
    } catch (error) {
      console.error('获取批量操作列表失败:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOperations();
  }, []);

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>批量操作管理</h2>
        <Button icon={<PlusOutlined />} type="primary">新建批量操作</Button>
      </div>
      
      <div style={{ marginBottom: 16, display: 'flex', gap: 8 }}>
        <Input 
          placeholder="搜索操作ID或描述"
          prefix={<SearchOutlined />}
          value={filters.search}
          onChange={(e) => setFilters({...filters, search: e.target.value})}
        />
        <Select 
          placeholder="状态"
          value={filters.status}
          onChange={(value) => setFilters({...filters, status: value})}
          style={{ width: 120 }}
        >
          <Option value="">全部</Option>
          <Option value="pending">待处理</Option>
          <Option value="processing">处理中</Option>
          <Option value="completed">已完成</Option>
          <Option value="failed">失败</Option>
        </Select>
        <Select 
          placeholder="操作类型"
          value={filters.operationType}
          onChange={(value) => setFilters({...filters, operationType: value})}
          style={{ width: 120 }}
        >
          <Option value="">全部</Option>
          <Option value="delete">删除</Option>
          <Option value="enable">启用</Option>
          <Option value="disable">禁用</Option>
          <Option value="export">导出</Option>
          <Option value="import">导入</Option>
        </Select>
      </div>

      <Table
        columns={columns}
        dataSource={operations}
        rowKey="id"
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

export default BatchOperationList;