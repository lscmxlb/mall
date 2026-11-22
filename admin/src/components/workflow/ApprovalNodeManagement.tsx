import React, { useState, useEffect } from 'react';
import { Card, Table, Button, Space, Modal, Form, Input, Select, Checkbox, message, Tag } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import { ColumnsType } from 'antd/es/table';
import { useParams } from 'react-router-dom';
import { ApprovalNode, createApprovalNode, updateApprovalNode, deleteApprovalNode, getApprovalNodes } from '../../services/workflowService';

const { Option } = Select;

interface ApprovalNodeFormData {
  name: string;
  order: number;
  node_type: 'user' | 'role' | 'auto' | 'conditional';
  user_id?: string;
  role_id?: string;
  required: boolean;
  timeout_days: number;
  comments_required: boolean;
}

const ApprovalNodeManagement: React.FC<{ flowId?: string }> = ({ flowId }) => {
  const params = useParams<{ flowId: string }>();
  const activeFlowId = flowId || params.flowId || '';
  const [nodes, setNodes] = useState<ApprovalNode[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingNode, setEditingNode] = useState<ApprovalNode | null>(null);
  const [form] = Form.useForm<ApprovalNodeFormData>();

  const fetchNodes = async () => {
    try {
      setLoading(true);
      const data = await getApprovalNodes(activeFlowId);
      setNodes(data);
    } catch (error) {
      message.error('Failed to fetch approval nodes');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchNodes();
  }, [activeFlowId]);

  const handleCreate = () => {
    setEditingNode(null);
    form.resetFields();
    setModalVisible(true);
  };

  const handleEdit = (node: ApprovalNode) => {
    setEditingNode(node);
    form.setFieldsValue({
      name: node.name,
      order: node.order,
      node_type: node.node_type as any,
      user_id: node.user_id?.toString(),
      role_id: node.role_id?.toString(),
      required: node.required,
      timeout_days: node.timeout_days,
      comments_required: node.comments_required,
    });
    setModalVisible(true);
  };

  const handleDelete = async (id: string) => {
    try {
      await deleteApprovalNode(id);
      message.success('Approval node deleted successfully');
      fetchNodes();
    } catch (error) {
      message.error('Failed to delete approval node');
    }
  };

  const handleSubmit = async (values: ApprovalNodeFormData) => {
    try {
      if (editingNode) {
        await updateApprovalNode(editingNode.id, values);
        message.success('Approval node updated successfully');
      } else {
        await createApprovalNode(activeFlowId, values);
        message.success('Approval node created successfully');
      }
      setModalVisible(false);
      fetchNodes();
    } catch (error) {
      message.error('Failed to save approval node');
    }
  };

  const columns: ColumnsType<ApprovalNode> = [
    {
      title: 'Name',
      dataIndex: 'name',
      key: 'name',
    },
    {
      title: 'Order',
      dataIndex: 'order',
      key: 'order',
    },
    {
      title: 'Type',
      dataIndex: 'node_type',
      key: 'node_type',
      render: (type: string) => (
        <Tag color={type === 'user' ? 'blue' : type === 'role' ? 'green' : type === 'auto' ? 'purple' : 'orange'}>
          {type === 'user' ? '指定用户' : type === 'role' ? '角色' : type === 'auto' ? '自动通过' : '条件判断'}
        </Tag>
      ),
    },
    {
      title: 'Required',
      dataIndex: 'required',
      key: 'required',
      render: (required: boolean) => (
        required ? <Tag color="success">是</Tag> : <Tag color="default">否</Tag>
      ),
    },
    {
      title: 'Timeout Days',
      dataIndex: 'timeout_days',
      key: 'timeout_days',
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
      <Card title="Approval Nodes" extra={<Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>Add Node</Button>}>
        <Table
          columns={columns}
          dataSource={nodes}
          loading={loading}
          rowKey="id"
          pagination={{ pageSize: 10 }}
        />
      </Card>

      <Modal
        title={editingNode ? 'Edit Approval Node' : 'Create Approval Node'}
        open={modalVisible}
        onCancel={() => setModalVisible(false)}
        footer={null}
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          <Form.Item
            name="name"
            label="Node Name"
            rules={[{ required: true, message: 'Please enter node name' }]}
          >
            <Input placeholder="Enter node name" />
          </Form.Item>
          <Form.Item
            name="order"
            label="Order"
            rules={[{ required: true, message: 'Please enter order' }]}
          >
            <Input type="number" min={1} placeholder="Enter order number" />
          </Form.Item>
          <Form.Item
            name="node_type"
            label="Node Type"
            rules={[{ required: true, message: 'Please select node type' }]}
          >
            <Select placeholder="Select node type">
              <Option value="user">指定用户</Option>
              <Option value="role">角色</Option>
              <Option value="auto">自动通过</Option>
              <Option value="conditional">条件判断</Option>
            </Select>
          </Form.Item>
          <Form.Item
            name="required"
            valuePropName="checked"
            initialValue={true}
          >
            <Checkbox>Required</Checkbox>
          </Form.Item>
          <Form.Item
            name="timeout_days"
            label="Timeout Days"
            rules={[{ required: true, message: 'Please enter timeout days' }]}
          >
            <Input type="number" min={1} placeholder="Enter timeout days" />
          </Form.Item>
          <Form.Item
            name="comments_required"
            valuePropName="checked"
            initialValue={false}
          >
            <Checkbox>Comments Required</Checkbox>
          </Form.Item>
          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit">
                {editingNode ? 'Update' : 'Create'}
              </Button>
              <Button onClick={() => setModalVisible(false)}>Cancel</Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default ApprovalNodeManagement;