import React, { useState, useEffect } from 'react';
import { Card, Tabs, Table, Button, Space, Tag, message, Modal, Descriptions } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { 
  CheckCircleOutlined, 
  CloseCircleOutlined, 
  ClockCircleOutlined,
  EyeOutlined,
  CommentOutlined
} from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import RichTextEditor from '../../components/workflow/RichTextEditor';

interface ApprovalItem {
  id: string;
  title: string;
  type: string;
  applicant: string;
  department: string;
  status: 'pending' | 'approved' | 'rejected' | 'cancelled';
  priority: 'low' | 'medium' | 'high';
  createdAt: string;
  updatedAt: string;
  description: string;
}

const { TabPane } = Tabs;

const ApprovalCenter: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'pending' | 'processed'>('pending');
  const [pendingApprovals, setPendingApprovals] = useState<ApprovalItem[]>([]);
  const [processedApprovals, setProcessedApprovals] = useState<ApprovalItem[]>([]);
  const [selectedApproval, setSelectedApproval] = useState<ApprovalItem | null>(null);
  const [isDetailModalVisible, setIsDetailModalVisible] = useState(false);
  const [comment, setComment] = useState('');
  const navigate = useNavigate();

  // 模拟数据加载
  useEffect(() => {
    // 待审批列表
    const mockPending: ApprovalItem[] = [
      {
        id: '1',
        title: '2024年Q1预算申请',
        type: '财务审批',
        applicant: '张三',
        department: '技术部',
        status: 'pending',
        priority: 'high',
        createdAt: '2024-03-08 14:30',
        updatedAt: '2024-03-08 14:30',
        description: '申请2024年第一季度项目预算，总金额50万元'
      },
      {
        id: '2',
        title: '新员工入职审批',
        type: '人事审批',
        applicant: '李四',
        department: 'HR',
        status: 'pending',
        priority: 'medium',
        createdAt: '2024-03-09 09:15',
        updatedAt: '2024-03-09 09:15',
        description: '新员工王五入职审批，职位：前端开发工程师'
      }
    ];

    // 已处理列表
    const mockProcessed: ApprovalItem[] = [
      {
        id: '3',
        title: '服务器采购申请',
        type: 'IT设备审批',
        applicant: '赵六',
        department: '运维部',
        status: 'approved',
        priority: 'medium',
        createdAt: '2024-03-05 11:20',
        updatedAt: '2024-03-06 15:45',
        description: '采购3台Dell服务器，用于新项目部署'
      },
      {
        id: '4',
        title: '差旅费用报销',
        type: '财务审批',
        applicant: '钱七',
        department: '市场部',
        status: 'rejected',
        priority: 'low',
        createdAt: '2024-03-04 16:30',
        updatedAt: '2024-03-07 10:20',
        description: '上海出差费用报销，总额8500元'
      }
    ];

    setPendingApprovals(mockPending);
    setProcessedApprovals(mockProcessed);
  }, []);

  const handleViewDetail = (approval: ApprovalItem) => {
    setSelectedApproval(approval);
    setIsDetailModalVisible(true);
  };

  const handleApprove = async (id: string) => {
    try {
      // 这里应该调用API
      message.success('审批通过成功');
      // 刷新列表
      setPendingApprovals(pendingApprovals.filter(item => item.id !== id));
    } catch (error) {
      message.error('审批操作失败');
    }
  };

  const handleReject = async (id: string) => {
    try {
      // 这里应该调用API
      message.success('审批拒绝成功');
      // 刷新列表
      setPendingApprovals(pendingApprovals.filter(item => item.id !== id));
    } catch (error) {
      message.error('审批操作失败');
    }
  };

  const getStatusTag = (status: string) => {
    switch (status) {
      case 'pending':
        return <Tag icon={<ClockCircleOutlined />} color="processing">待审批</Tag>;
      case 'approved':
        return <Tag icon={<CheckCircleOutlined />} color="success">已通过</Tag>;
      case 'rejected':
        return <Tag icon={<CloseCircleOutlined />} color="error">已拒绝</Tag>;
      case 'cancelled':
        return <Tag color="default">已取消</Tag>;
      default:
        return <Tag>{status}</Tag>;
    }
  };

  const getPriorityTag = (priority: string) => {
    switch (priority) {
      case 'high':
        return <Tag color="red">高</Tag>;
      case 'medium':
        return <Tag color="orange">中</Tag>;
      case 'low':
        return <Tag color="blue">低</Tag>;
      default:
        return <Tag>{priority}</Tag>;
    }
  };

  const pendingColumns: ColumnsType<ApprovalItem> = [
    {
      title: '标题',
      dataIndex: 'title',
      key: 'title',
      render: (text, record) => (
        <a onClick={() => handleViewDetail(record)}>{text}</a>
      )
    },
    {
      title: '类型',
      dataIndex: 'type',
      key: 'type'
    },
    {
      title: '申请人',
      dataIndex: 'applicant',
      key: 'applicant'
    },
    {
      title: '部门',
      dataIndex: 'department',
      key: 'department'
    },
    {
      title: '优先级',
      dataIndex: 'priority',
      key: 'priority',
      render: (_, record) => getPriorityTag(record.priority)
    },
    {
      title: '创建时间',
      dataIndex: 'createdAt',
      key: 'createdAt'
    },
    {
      title: '操作',
      key: 'action',
      render: (_, record) => (
        <Space size="middle">
          <Button 
            type="primary" 
            size="small"
            icon={<CheckCircleOutlined />}
            onClick={() => handleApprove(record.id)}
          >
            通过
          </Button>
          <Button 
            type="primary" 
            danger 
            size="small"
            icon={<CloseCircleOutlined />}
            onClick={() => handleReject(record.id)}
          >
            拒绝
          </Button>
          <Button 
            icon={<EyeOutlined />}
            size="small"
            onClick={() => handleViewDetail(record)}
          >
            查看
          </Button>
        </Space>
      )
    }
  ];

  const processedColumns: ColumnsType<ApprovalItem> = [
    {
      title: '标题',
      dataIndex: 'title',
      key: 'title',
      render: (text, record) => (
        <a onClick={() => handleViewDetail(record)}>{text}</a>
      )
    },
    {
      title: '类型',
      dataIndex: 'type',
      key: 'type'
    },
    {
      title: '申请人',
      dataIndex: 'applicant',
      key: 'applicant'
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (_, record) => getStatusTag(record.status)
    },
    {
      title: '处理时间',
      dataIndex: 'updatedAt',
      key: 'updatedAt'
    },
    {
      title: '操作',
      key: 'action',
      render: (_, record) => (
        <Button 
          icon={<EyeOutlined />}
          size="small"
          onClick={() => handleViewDetail(record)}
        >
          查看详情
        </Button>
      )
    }
  ];

  const handleDetailModalOk = () => {
    setIsDetailModalVisible(false);
    setSelectedApproval(null);
    setComment('');
  };

  const handleDetailModalCancel = () => {
    setIsDetailModalVisible(false);
    setSelectedApproval(null);
    setComment('');
  };

  return (
    <div>
      <Card title="审批中心" style={{ margin: '16px 0' }}>
        <Tabs 
          activeKey={activeTab} 
          onChange={(key) => setActiveTab(key as 'pending' | 'processed')}
        >
          <TabPane tab="待审批" key="pending">
            <Table 
              columns={pendingColumns} 
              dataSource={pendingApprovals} 
              rowKey="id"
              pagination={{ pageSize: 10 }}
            />
          </TabPane>
          <TabPane tab="已处理" key="processed">
            <Table 
              columns={processedColumns} 
              dataSource={processedApprovals} 
              rowKey="id"
              pagination={{ pageSize: 10 }}
            />
          </TabPane>
        </Tabs>
      </Card>

      {/* 审批详情模态框 */}
      <Modal
        title="审批详情"
        open={isDetailModalVisible}
        onOk={handleDetailModalOk}
        onCancel={handleDetailModalCancel}
        width={800}
        footer={[
          selectedApproval?.status === 'pending' && (
            <Space key="actions">
              <Button 
                key="reject" 
                danger 
                onClick={() => {
                  if (selectedApproval) {
                    handleReject(selectedApproval.id);
                    handleDetailModalOk();
                  }
                }}
              >
                拒绝
              </Button>
              <Button 
                key="approve" 
                type="primary" 
                onClick={() => {
                  if (selectedApproval) {
                    handleApprove(selectedApproval.id);
                    handleDetailModalOk();
                  }
                }}
              >
                通过
              </Button>
            </Space>
          ),
          <Button key="close" onClick={handleDetailModalCancel}>
            关闭
          </Button>
        ].filter(Boolean)}
      >
        {selectedApproval && (
          <div>
            <Descriptions column={2} bordered>
              <Descriptions.Item label="标题">{selectedApproval.title}</Descriptions.Item>
              <Descriptions.Item label="类型">{selectedApproval.type}</Descriptions.Item>
              <Descriptions.Item label="申请人">{selectedApproval.applicant}</Descriptions.Item>
              <Descriptions.Item label="部门">{selectedApproval.department}</Descriptions.Item>
              <Descriptions.Item label="状态">{getStatusTag(selectedApproval.status)}</Descriptions.Item>
              <Descriptions.Item label="优先级">{getPriorityTag(selectedApproval.priority)}</Descriptions.Item>
              <Descriptions.Item label="创建时间">{selectedApproval.createdAt}</Descriptions.Item>
              <Descriptions.Item label="更新时间">{selectedApproval.updatedAt}</Descriptions.Item>
            </Descriptions>
            
            <div style={{ marginTop: '16px' }}>
              <h4>申请描述</h4>
              <div style={{ padding: '8px', backgroundColor: '#f5f5f5', borderRadius: '4px' }}>
                {selectedApproval.description}
              </div>
            </div>

            {selectedApproval.status === 'pending' && (
              <div style={{ marginTop: '16px' }}>
                <h4>审批意见</h4>
                <RichTextEditor 
                  value={comment} 
                  onChange={setComment} 
                  placeholder="请输入审批意见..." 
                />
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
};

export default ApprovalCenter;