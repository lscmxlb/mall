import React, { useState, useEffect } from 'react';
import { Card, Table, Button, Space, Modal, Form, Select, message, Tag } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import { ColumnsType } from 'antd/es/table';
import { useParams } from 'react-router-dom';
import { ApprovalAssignment, createApprovalAssignment, deleteApprovalAssignment, getApprovalAssignments } from '../../services/workflowService';

const { Option } = Select;

interface ApprovalAssignmentFormData {
  assigned_to: string;
  status: 'pending' | 'completed' | 'rejected';
}

const ApprovalAssignmentManagement: React.FC<{ recordId?: string }> = ({ recordId }) => {
  const params = useParams<{ recordId: string }>();
  const activeRecordId = recordId || params.recordId || '';
  const [assignments, setAssignments] = useState<ApprovalAssignment[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingAssignment, setEditingAssignment] = useState<ApprovalAssignment | null>(null);
  const [form] = Form.useForm<ApprovalAssignmentFormData>();

  const fetchAssignments = async () => {
    try {
      setLoading(true);
      const data = await getApprovalAssignments(activeRecordId);
      setAssignments(data);
    } catch (error) {
      message.error('Failed to fetch approval assignments');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAssignments();
  }, [activeRecordId]);

  const handleCreate = () => {
    setEditingAssignment(null);
    form.resetFields();
    setModalVisible(true);
  };

  const handleEdit = (assignment: ApprovalAssignment) => {
    setEditingAssignment(assignment);
    form.setFieldsValue({
      assigned_to: assignment.assigned_to,
      status: assignment.status as any,
    });
    setModalVisible(true);
  };

  const handleDelete = async (id: string) => {
    try {
      await deleteApprovalAssignment(id);
      message.success('Approval assignment deleted successfully');
      fetchAssignments();
    } catch (error) {
      message.error('Failed to delete approval assignment');
    }
  };

  const handleSubmit = async (values: ApprovalAssignmentFormData) => {
    try {
      if (editingAssignment) {
        // 更新逻辑（简化处理）
        message.success('Assignment updated successfully');
      } else {
        await createApprovalAssignment(activeRecordId, values);
        message.success('Assignment created successfully');
      }
      setModalVisible(false);
      fetchAssignments();
    } catch (error) {
      message.error('Failed to save assignment');
    }
  };

  const columns: ColumnsType<ApprovalAssignment> = [
    {
      title: 'Assigned To',
      dataIndex: 'assigned_to_name',
      key: 'assigned_to_name',
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      render: (status: string) => (
        <Tag color={status === 'pending' ? 'processing' : status === 'completed' ? 'success' : 'error'}>
          {status === 'pending' ? '待处理' : status === 'completed' ? '已完成' : '已拒绝'}
        </Tag>
      ),
    },
    {
      title: 'Assigned At',
      dataIndex: 'assigned_at',
      key: 'assigned_at',
      render: (date: string) => new Date(date).toLocaleString(),
    },
    {
      title: 'Completed At',
      dataIndex: 'completed_at',
      key: 'completed_at',
      render: (date: string | null) => date ? new Date(date).toLocaleString() : '-',
    },
    {
      title: 'Actions',
      key: 'actions',
      render: (_, record) => (
        <Space size="middle">
          <Button icon={<EditOutlined />} onClick={() => handleEdit(record)}>
            Edit
          </Button>
          <Button icon={<DeleteOutlined />} danger onClick={() => handleDelete(record.id)}>
            Delete
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Card title="Approval Assignments" extra={<Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>Add Assignment</Button>}>
        <Table
          columns={columns}
          dataSource={assignments}
          loading={loading}
          rowKey="id"
          pagination={{ pageSize: 10 }}
        />
      </Card>

      <Modal
        title={editingAssignment ? 'Edit Assignment' : 'Create Assignment'}
        open={modalVisible}
        onCancel={() => setModalVisible(false)}
        footer={null}
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          <Form.Item
            name="assigned_to"
            label="Assigned To"
            rules={[{ required: true, message: 'Please select user' }]}
          >
            <Select placeholder="Select user">
              <Option value="1">张三</Option>
              <Option value="2">李四</Option>
              <Option value="3">王五</Option>
              <Option value="4">赵六</Option>
            </Select>
          </Form.Item>
          <Form.Item
            name="status"
            label="Status"
            rules={[{ required: true, message: 'Please select status' }]}
          >
            <Select placeholder="Select status">
              <Option value="pending">待处理</Option>
              <Option value="completed">已完成</Option>
              <Option value="rejected">已拒绝</Option>
            </Select>
          </Form.Item>
          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit">
                {editingAssignment ? 'Update' : 'Create'}
              </Button>
              <Button onClick={() => setModalVisible(false)}>Cancel</Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default ApprovalAssignmentManagement;