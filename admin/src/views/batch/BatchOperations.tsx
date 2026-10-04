import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, Table, Space, Tag, message, Modal } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, EyeOutlined } from '@ant-design/icons';
import { fetchBatchOperations, deleteBatchOperation } from '../../services/batchService';

interface BatchOperation {
  id: string;
  user: { id: number; username: string };
  operation_type: string;
  status: string;
  total_items: number;
  processed_items: number;
  failed_items: number;
  description: string;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

const BatchOperations: React.FC = () => {
  const [operations, setOperations] = useState<BatchOperation[]>([]);
  const [loading, setLoading] = useState(true);
  const [confirmLoading, setConfirmLoading] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    loadBatchOperations();
  }, []);

  const loadBatchOperations = async () => {
    try {
      setLoading(true);
      const data = await fetchBatchOperations();
      setOperations(data);
    } catch (error) {
      console.error('Failed to load batch operations:', error);
      message.error('加载批量操作失败');
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id: string) => {
    Modal.confirm({
      title: '确认删除',
      content: '确定要删除此批量操作吗？',
      okText: '确认',
      cancelText: '取消',
      onOk: async () => {
        try {
          setConfirmLoading(true);
          await deleteBatchOperation(id);
          message.success('批量操作已删除');
          loadBatchOperations();
        } catch (error) {
          console.error('Failed to delete batch operation:', error);
          message.error('删除批量操作失败');
        } finally {
          setConfirmLoading(false);
        }
      },
    });
  };

  const getStatusTag = (status: string) => {
    const colorMap: Record<string, string> = {
      pending: 'default',
      processing: 'processing',
      completed: 'success',
      failed: 'error',
    };
    return <Tag color={colorMap[status] || 'default'}>{status}</Tag>;
  };

  const columns = [
    {
      title: '操作类型',
      dataIndex: 'operation_type',
      key: 'operation_type',
      render: (text: string) => text,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (text: string) => getStatusTag(text),
    },
    {
      title: '描述',
      dataIndex: 'description',
      key: 'description',
      ellipsis: true,
    },
    {
      title: '用户',
      dataIndex: ['user', 'username'],
      key: 'user',
    },
    {
      title: '进度',
      key: 'progress',
      render: (_: any, record: BatchOperation) => (
        <div>
          <div>{record.processed_items}/{record.total_items}</div>
          <div style={{ width: '100%', height: '8px', backgroundColor: '#f0f0f0', borderRadius: '4px' }}>
            <div 
              style={{ 
                width: `${record.total_items > 0 ? (record.processed_items / record.total_items) * 100 : 0}%`,
                height: '100%',
                backgroundColor: record.status === 'completed' ? '#52c41a' : 
                               record.status === 'failed' ? '#ff4d4f' : '#1890ff',
                borderRadius: '4px'
              }}
            />
          </div>
        </div>
      ),
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (text: string) => new Date(text).toLocaleString(),
    },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: BatchOperation) => (
        <Space size="middle">
          <Button 
            icon={<EyeOutlined />} 
            size="small"
            onClick={() => navigate(`/batch/operations/${record.id}`)}
          >
            详情
          </Button>
          <Button 
            icon={<EditOutlined />} 
            size="small"
            onClick={() => navigate(`/batch/operations/${record.id}/edit`)}
          >
            编辑
          </Button>
          <Button 
            icon={<DeleteOutlined />} 
            size="small"
            danger
            onClick={() => handleDelete(record.id)}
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
        <h2>批量操作管理</h2>
        <Button 
          type="primary" 
          icon={<PlusOutlined />}
          onClick={() => navigate('/batch/operations/create')}
        >
          创建批量操作
        </Button>
      </div>
      
      <Table 
        columns={columns} 
        dataSource={operations} 
        rowKey="id" 
        loading={loading}
        pagination={{ pageSize: 10 }}
      />
    </div>
  );
};

export default BatchOperations;