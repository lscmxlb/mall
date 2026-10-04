import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Modal, Form, Input, Select, Card, Typography, message } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import { ColumnsType } from 'antd/es/table';
import { ApprovalProcess, createApprovalProcess, updateApprovalProcess, deleteApprovalProcess, getApprovalProcesses } from '../../services/workflowService';

const { Title } = Typography;
const { Option } = Select;

interface ApprovalProcessFormData {
  name: string;
  description: string;
  type: string;
  steps: number;
}

const ApprovalProcesses: React.FC = () => {
  const [processes, setProcesses] = useState<ApprovalProcess[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingProcess, setEditingProcess] = useState<ApprovalProcess | null>(null);
  const [form] = Form.useForm<ApprovalProcessFormData>();

  const fetchProcesses = async () => {
    try {
      setLoading(true);
      const data = await getApprovalProcesses();
      setProcesses(data);
    } catch (error) {
      message.error('Failed to fetch approval processes');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProcesses();
  }, []);

  const handleCreate = () => {
    setEditingProcess(null);
    form.resetFields();
    setModalVisible(true);
  };

  const handleEdit = (process: ApprovalProcess) => {
    setEditingProcess(process);
    form.setFieldsValue({
      name: process.name,
      description: process.description,
      type: process.type,
      steps: process.steps,
    });
    setModalVisible(true);
  };

  const handleDelete = async (id: string) => {
    try {
      await deleteApprovalProcess(id);
      message.success('Approval process deleted successfully');
      fetchProcesses();
    } catch (error) {
      message.error('Failed to delete approval process');
    }
  };

  const handleSubmit = async (values: ApprovalProcessFormData) => {
    try {
      if (editingProcess) {
        await updateApprovalProcess(editingProcess.id, values);
        message.success('Approval process updated successfully');
      } else {
        await createApprovalProcess(values);
        message.success('Approval process created successfully');
      }
      setModalVisible(false);
      fetchProcesses();
    } catch (error) {
      message.error('Failed to save approval process');
    }
  };

  const columns: ColumnsType<ApprovalProcess> = [
    {
      title: 'Name',
      dataIndex: 'name',
      key: 'name',
    },
    {
      title: 'Description',
      dataIndex: 'description',
      key: 'description',
    },
    {
      title: 'Type',
      dataIndex: 'type',
      key: 'type',
    },
    {
      title: 'Steps',
      dataIndex: 'steps',
      key: 'steps',
    },
    {
      title: 'Created At',
      dataIndex: 'createdAt',
      key: 'createdAt',
      render: (date: string) => new Date(date).toLocaleString(),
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
      <Card>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
          <Title level={3}>Approval Processes</Title>
          <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>
            Create Process
          </Button>
        </div>
        <Table
          columns={columns}
          dataSource={processes}
          loading={loading}
          rowKey="id"
          pagination={{ pageSize: 10 }}
        />
      </Card>

      <Modal
        title={editingProcess ? 'Edit Approval Process' : 'Create Approval Process'}
        open={modalVisible}
        onCancel={() => setModalVisible(false)}
        footer={null}
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          <Form.Item
            name="name"
            label="Process Name"
            rules={[{ required: true, message: 'Please enter process name' }]}
          >
            <Input placeholder="Enter process name" />
          </Form.Item>
          <Form.Item
            name="description"
            label="Description"
            rules={[{ required: true, message: 'Please enter description' }]}
          >
            <Input.TextArea placeholder="Enter process description" rows={3} />
          </Form.Item>
          <Form.Item
            name="type"
            label="Process Type"
            rules={[{ required: true, message: 'Please select process type' }]}
          >
            <Select placeholder="Select process type">
              <Option value="sequential">Sequential</Option>
              <Option value="parallel">Parallel</Option>
              <Option value="conditional">Conditional</Option>
            </Select>
          </Form.Item>
          <Form.Item
            name="steps"
            label="Number of Steps"
            rules={[{ required: true, message: 'Please enter number of steps' }]}
          >
            <Input type="number" min={1} placeholder="Enter number of steps" />
          </Form.Item>
          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit">
                {editingProcess ? 'Update' : 'Create'}
              </Button>
              <Button onClick={() => setModalVisible(false)}>Cancel</Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default ApprovalProcesses;