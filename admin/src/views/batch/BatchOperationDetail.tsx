import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Button, Card, Descriptions, Tag, Table, Space, message } from 'antd';
import { ArrowLeftOutlined, ReloadOutlined } from '@ant-design/icons';
import { fetchBatchOperation, fetchBatchOperationItems } from '../../services/batchService';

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

interface BatchOperationItem {
  id: number;
  batch_operation: string;
  content_type: string;
  object_id: number;
  content_object: string;
  status: string;
  error_message: string;
  processed_at: string | null;
}

const BatchOperationDetail: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [operation, setOperation] = useState<BatchOperation | null>(null);
  const [items, setItems] = useState<BatchOperationItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadBatchOperation();
  }, [id]);

  const loadBatchOperation = async () => {
    try {
      setLoading(true);
      const opData = await fetchBatchOperation(id!);
      setOperation(opData);
      
      if (opData) {
        const itemsData = await fetchBatchOperationItems(opData.id);
        setItems(itemsData);
      }
    } catch (error) {
      console.error('Failed to load batch operation:', error);
      message.error('加载批量操作详情失败');
    } finally {
      setLoading(false);
    }
  };

  const getStatusTag = (status: string) => {
    const colorMap: Record<string, string> = {
      pending: 'default',
      processing: 'processing',
      completed: 'success',
      failed: 'error',
      success: 'success',
    };
    return <Tag color={colorMap[status] || 'default'}>{status}</Tag>;
  };

  const columns = [
    {
      title: '对象',
      dataIndex: 'content_object',
      key: 'content_object',
      ellipsis: true,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (text: string) => getStatusTag(text),
    },
    {
      title: '处理时间',
      dataIndex: 'processed_at',
      key: 'processed_at',
      render: (text: string | null) => text ? new Date(text).toLocaleString() : '-',
    },
    {
      title: '错误信息',
      dataIndex: 'error_message',
      key: 'error_message',
      ellipsis: true,
    },
  ];

  if (!operation) {
    return <div>加载中...</div>;
  }

  return (
    <div>
      <Button 
        icon={<ArrowLeftOutlined />} 
        onClick={() => navigate('/batch/operations')}
        style={{ marginBottom: '16px' }}
      >
        返回批量操作列表
      </Button>
      
      <Card title={`批量操作详情 - ${operation.id}`} loading={loading}>
        <Descriptions column={2} bordered>
          <Descriptions.Item label="操作类型">{operation.operation_type}</Descriptions.Item>
          <Descriptions.Item label="状态">{getStatusTag(operation.status)}</Descriptions.Item>
          <Descriptions.Item label="描述">{operation.description}</Descriptions.Item>
          <Descriptions.Item label="用户">{operation.user.username}</Descriptions.Item>
          <Descriptions.Item label="总项目数">{operation.total_items}</Descriptions.Item>
          <Descriptions.Item label="已处理">{operation.processed_items}</Descriptions.Item>
          <Descriptions.Item label="失败项目">{operation.failed_items}</Descriptions.Item>
          <Descriptions.Item label="创建时间">
            {new Date(operation.created_at).toLocaleString()}
          </Descriptions.Item>
          <Descriptions.Item label="更新时间">
            {new Date(operation.updated_at).toLocaleString()}
          </Descriptions.Item>
          <Descriptions.Item label="完成时间">
            {operation.completed_at ? new Date(operation.completed_at).toLocaleString() : '-'}
          </Descriptions.Item>
        </Descriptions>
        
        <div style={{ marginTop: '24px' }}>
          <h3>操作项目列表</h3>
          <Table 
            columns={columns} 
            dataSource={items} 
            rowKey="id" 
            loading={loading}
            pagination={{ pageSize: 10 }}
          />
        </div>
      </Card>
    </div>
  );
};

export default BatchOperationDetail;