import React, { useState, useEffect } from 'react';
import { Card, Tabs, Input, Button, Table, Space, Modal, Form, message, Switch, Tag } from 'antd';
import { SearchOutlined, EditOutlined, DeleteOutlined, PlusOutlined, SaveOutlined } from '@ant-design/icons';
import type { ColumnsType } from 'antd/es/table';
import { apiSpecService } from '../../services/apiSpecService';

interface APISpec {
  id: string;
  name: string;
  version: string;
  description: string;
  endpoints: number;
  lastUpdated: string;
  status: 'active' | 'deprecated' | 'draft';
  format: 'OpenAPI' | 'Swagger' | 'GraphQL';
}

const { TabPane } = Tabs;
const { TextArea } = Input;

const APISpecManager: React.FC = () => {
  const [specs, setSpecs] = useState<APISpec[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchText, setSearchText] = useState('');
  const [activeTab, setActiveTab] = useState('list');
  const [selectedSpec, setSelectedSpec] = useState<APISpec | null>(null);
  const [isModalVisible, setIsModalVisible] = useState(false);
  const [specContent, setSpecContent] = useState('');
  const [form] = Form.useForm();

  // Load API specs on component mount
  useEffect(() => {
    loadAPISpecs();
  }, []);

  const loadAPISpecs = async () => {
    try {
      setLoading(true);
      const data = await apiSpecService.getAllSpecs();
      setSpecs(data);
    } catch (error) {
      message.error('Failed to load API specifications');
      console.error(error);
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = (value: string) => {
    setSearchText(value);
  };

  const handleTabChange = (key: string) => {
    setActiveTab(key);
    if (key === 'editor') {
      setSelectedSpec(null);
      setSpecContent('');
    }
  };

  const handleEditSpec = (spec: APISpec) => {
    setSelectedSpec(spec);
    setActiveTab('editor');
    // Load spec content
    apiSpecService.getSpecContent(spec.id).then(content => {
      setSpecContent(content);
    }).catch(error => {
      message.error('Failed to load spec content');
      console.error(error);
    });
  };

  const handleDeleteSpec = async (id: string) => {
    try {
      await apiSpecService.deleteSpec(id);
      message.success('API specification deleted successfully');
      loadAPISpecs();
    } catch (error) {
      message.error('Failed to delete API specification');
      console.error(error);
    }
  };

  const handleCreateSpec = () => {
    setSelectedSpec(null);
    setSpecContent('');
    form.resetFields();
    setIsModalVisible(true);
  };

  const handleModalOk = async () => {
    try {
      const values = await form.validateFields();
      if (selectedSpec) {
        // Update existing spec
        await apiSpecService.updateSpec(selectedSpec.id, {
          ...values,
          content: specContent
        });
        message.success('API specification updated successfully');
      } else {
        // Create new spec
        await apiSpecService.createSpec({
          ...values,
          content: specContent
        });
        message.success('API specification created successfully');
      }
      setIsModalVisible(false);
      loadAPISpecs();
    } catch (error) {
      message.error('Failed to save API specification');
      console.error(error);
    }
  };

  const handleModalCancel = () => {
    setIsModalVisible(false);
  };

  const filteredSpecs = specs.filter(spec =>
    spec.name.toLowerCase().includes(searchText.toLowerCase()) ||
    spec.description.toLowerCase().includes(searchText.toLowerCase()) ||
    spec.version.includes(searchText)
  );

  const columns: ColumnsType<APISpec> = [
    {
      title: 'Name',
      dataIndex: 'name',
      key: 'name',
      sorter: (a, b) => a.name.localeCompare(b.name),
    },
    {
      title: 'Version',
      dataIndex: 'version',
      key: 'version',
      sorter: (a, b) => a.version.localeCompare(b.version),
    },
    {
      title: 'Format',
      dataIndex: 'format',
      key: 'format',
      render: (format: string) => (
        <Tag color={format === 'OpenAPI' ? 'blue' : format === 'Swagger' ? 'green' : 'purple'}>
          {format}
        </Tag>
      ),
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      render: (status: string) => {
        let color = 'default';
        if (status === 'active') color = 'green';
        else if (status === 'deprecated') color = 'red';
        else if (status === 'draft') color = 'orange';
        
        return <Tag color={color}>{status}</Tag>;
      },
    },
    {
      title: 'Endpoints',
      dataIndex: 'endpoints',
      key: 'endpoints',
      sorter: (a, b) => a.endpoints - b.endpoints,
    },
    {
      title: 'Last Updated',
      dataIndex: 'lastUpdated',
      key: 'lastUpdated',
      sorter: (a, b) => new Date(a.lastUpdated).getTime() - new Date(b.lastUpdated).getTime(),
    },
    {
      title: 'Actions',
      key: 'actions',
      render: (_, record) => (
        <Space size="middle">
          <Button 
            icon={<EditOutlined />} 
            onClick={() => handleEditSpec(record)}
            size="small"
          >
            Edit
          </Button>
          <Button 
            icon={<DeleteOutlined />} 
            danger 
            onClick={() => handleDeleteSpec(record.id)}
            size="small"
          >
            Delete
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <Card 
      title="API Specification Manager" 
      extra={
        <Space>
          <Input.Search
            placeholder="Search specifications..."
            allowClear
            onSearch={handleSearch}
            style={{ width: 200 }}
            prefix={<SearchOutlined />}
          />
          <Button 
            type="primary" 
            icon={<PlusOutlined />} 
            onClick={handleCreateSpec}
          >
            New Specification
          </Button>
        </Space>
      }
    >
      <Tabs activeKey={activeTab} onChange={handleTabChange}>
        <TabPane tab="Specifications List" key="list">
          <Table
            columns={columns}
            dataSource={filteredSpecs}
            loading={loading}
            rowKey="id"
            pagination={{ pageSize: 10 }}
          />
        </TabPane>
        <TabPane tab="Specification Editor" key="editor" disabled={!selectedSpec && !isModalVisible}>
          <Card 
            title={selectedSpec ? `Editing: ${selectedSpec.name}` : 'Create New Specification'}
            bordered={false}
          >
            <Form
              form={form}
              layout="vertical"
              initialValues={selectedSpec || {}}
            >
              <Form.Item
                name="name"
                label="Specification Name"
                rules={[{ required: true, message: 'Please enter a name' }]}
              >
                <Input placeholder="Enter specification name" />
              </Form.Item>
              
              <Form.Item
                name="version"
                label="Version"
                rules={[{ required: true, message: 'Please enter a version' }]}
              >
                <Input placeholder="e.g., v1.0.0" />
              </Form.Item>
              
              <Form.Item
                name="format"
                label="Specification Format"
                rules={[{ required: true, message: 'Please select a format' }]}
              >
                <Select>
                  <Select.Option value="OpenAPI">OpenAPI 3.0</Select.Option>
                  <Select.Option value="Swagger">Swagger 2.0</Select.Option>
                  <Select.Option value="GraphQL">GraphQL Schema</Select.Option>
                </Select>
              </Form.Item>
              
              <Form.Item
                name="status"
                label="Status"
                rules={[{ required: true, message: 'Please select a status' }]}
              >
                <Select>
                  <Select.Option value="draft">Draft</Select.Option>
                  <Select.Option value="active">Active</Select.Option>
                  <Select.Option value="deprecated">Deprecated</Select.Option>
                </Select>
              </Form.Item>
              
              <Form.Item
                name="description"
                label="Description"
              >
                <TextArea rows={3} placeholder="Enter description" />
              </Form.Item>
            </Form>
            
            <div style={{ marginTop: 16 }}>
              <h4>Specification Content</h4>
              <TextArea
                value={specContent}
                onChange={(e) => setSpecContent(e.target.value)}
                rows={20}
                placeholder="Enter your API specification in YAML/JSON format"
                style={{ fontFamily: 'monospace', fontSize: 14 }}
              />
            </div>
            
            <Space style={{ marginTop: 16 }}>
              <Button 
                type="primary" 
                icon={<SaveOutlined />} 
                onClick={handleModalOk}
              >
                Save Specification
              </Button>
              <Button onClick={() => setActiveTab('list')}>
                Back to List
              </Button>
            </Space>
          </Card>
        </TabPane>
      </Tabs>

      <Modal
        title="Create New API Specification"
        visible={isModalVisible}
        onOk={handleModalOk}
        onCancel={handleModalCancel}
        okText="Create"
        cancelText="Cancel"
      >
        <Form
          form={form}
          layout="vertical"
        >
          <Form.Item
            name="name"
            label="Specification Name"
            rules={[{ required: true, message: 'Please enter a name' }]}
          >
            <Input placeholder="Enter specification name" />
          </Form.Item>
          
          <Form.Item
            name="version"
            label="Version"
            rules={[{ required: true, message: 'Please enter a version' }]}
          >
            <Input placeholder="e.g., v1.0.0" />
          </Form.Item>
          
          <Form.Item
            name="format"
            label="Specification Format"
            rules={[{ required: true, message: 'Please select a format' }]}
          >
            <Select defaultValue="OpenAPI">
              <Select.Option value="OpenAPI">OpenAPI 3.0</Select.Option>
              <Select.Option value="Swagger">Swagger 2.0</Select.Option>
              <Select.Option value="GraphQL">GraphQL Schema</Select.Option>
            </Select>
          </Form.Item>
          
          <Form.Item
            name="description"
            label="Description"
          >
            <TextArea rows={3} placeholder="Enter description" />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
};

export default APISpecManager;