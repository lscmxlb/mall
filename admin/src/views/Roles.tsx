import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Modal, message, Input, Form, Select, Switch, Tag } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, SearchOutlined } from '@ant-design/icons';
import { roleApi } from '../services/api';
import Permission from '../components/auth/Permission';

const { Search, TextArea } = Input;

const DATA_SCOPE_OPTIONS = [
  { value: 'self', label: '本人' },
  { value: 'department', label: '本部门' },
  { value: 'department_below', label: '本部门及以下' },
  { value: 'all', label: '全部' },
];

const Roles: React.FC = () => {
  const [roles, setRoles] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchText, setSearchText] = useState('');
  const [editModal, setEditModal] = useState(false);
  const [createModal, setCreateModal] = useState(false);
  const [currentRole, setCurrentRole] = useState<any>(null);
  const [editForm] = Form.useForm();
  const [createForm] = Form.useForm();

  useEffect(() => {
    fetchRoles();
  }, [searchText]);

  const fetchRoles = async () => {
    try {
      setLoading(true);
      const response = await roleApi.list();
      let filteredRoles = response.data.results || response.data;

      if (searchText) {
        const kw = searchText.toLowerCase();
        filteredRoles = filteredRoles.filter((role: any) =>
          (role.name || '').toLowerCase().includes(kw) ||
          (role.role_code || '').toLowerCase().includes(kw) ||
          (role.role_desc || '').toLowerCase().includes(kw)
        );
      }

      setRoles(filteredRoles);
    } catch (error) {
      message.error('获取角色列表失败');
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (roleId: number) => {
    Modal.confirm({
      title: '确认删除',
      content: '确定要删除该角色吗？此操作不可恢复！',
      onOk: async () => {
        try {
          await roleApi.delete(roleId);
          message.success('角色删除成功');
          fetchRoles();
        } catch (error: any) {
          message.error(error.message || '删除角色失败');
        }
      },
    });
  };

  const handleEdit = (record: any) => {
    setCurrentRole(record);
    editForm.setFieldsValue({
      name: record.name,
      role_desc: record.role_desc,
      data_scope: record.data_scope,
      status: record.status,
    });
    setEditModal(true);
  };

  const handleSave = async (values: any) => {
    if (!currentRole) return;
    try {
      await roleApi.update(currentRole.id, values);
      message.success('角色已更新');
      setEditModal(false);
      editForm.resetFields();
      fetchRoles();
    } catch (error: any) {
      message.error(error.message || '更新失败');
    }
  };

  const handleCreate = async (values: any) => {
    try {
      await roleApi.create(values);
      message.success('角色创建成功');
      setCreateModal(false);
      createForm.resetFields();
      fetchRoles();
    } catch (error: any) {
      message.error(error.message || '创建失败');
    }
  };

  const columns = [
    {
      title: '角色编码',
      dataIndex: 'role_code',
      key: 'role_code',
      render: (code: string) => <Tag>{code}</Tag>,
    },
    {
      title: '角色名称',
      dataIndex: 'name',
      key: 'name',
    },
    {
      title: '描述',
      dataIndex: 'role_desc',
      key: 'role_desc',
      ellipsis: true,
    },
    {
      title: '数据范围',
      dataIndex: 'data_scope_label',
      key: 'data_scope_label',
    },
    {
      title: '用户数',
      dataIndex: 'user_count',
      key: 'user_count',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (status: boolean) => status ? <Tag color="green">启用</Tag> : <Tag color="red">停用</Tag>,
    },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: any) => (
        <Space size="middle">
          <Permission required="settings:role:update">
            <Button
              icon={<EditOutlined />}
              size="small"
              onClick={() => handleEdit(record)}
            >
              编辑
            </Button>
          </Permission>
          <Permission required="settings:role:delete">
            <Button
              icon={<DeleteOutlined />}
              size="small"
              danger
              onClick={() => handleDelete(record.id)}
            >
              删除
            </Button>
          </Permission>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2>角色管理</h2>
        <div style={{ display: 'flex', gap: 12 }}>
          <Search
            placeholder="搜索角色名称/编码/描述"
            allowClear
            onChange={(e) => setSearchText(e.target.value)}
            style={{ width: 220 }}
            suffix={<SearchOutlined />}
          />
          <Permission required="settings:role:create">
            <Button
              icon={<PlusOutlined />}
              type="primary"
              onClick={() => setCreateModal(true)}
            >
              新建角色
            </Button>
          </Permission>
        </div>
      </div>

      <Table
        columns={columns}
        dataSource={roles}
        rowKey="id"
        loading={loading}
        pagination={{ pageSize: 10 }}
      />

      <Modal
        title="编辑角色"
        open={editModal}
        onCancel={() => { setEditModal(false); editForm.resetFields(); }}
        footer={null}
      >
        <Form form={editForm} onFinish={handleSave} layout="vertical">
          <Form.Item name="name" label="角色名称" rules={[{ required: true, message: '请输入角色名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item name="role_desc" label="描述">
            <TextArea rows={3} />
          </Form.Item>
          <Form.Item name="data_scope" label="数据范围" rules={[{ required: true, message: '请选择数据范围' }]}>
            <Select options={DATA_SCOPE_OPTIONS} />
          </Form.Item>
          <Form.Item name="status" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit">保存</Button>
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="新建角色"
        open={createModal}
        onCancel={() => { setCreateModal(false); createForm.resetFields(); }}
        footer={null}
      >
        <Form
          form={createForm}
          onFinish={handleCreate}
          layout="vertical"
          initialValues={{ data_scope: 'self', status: true }}
        >
          <Form.Item
            name="role_code"
            label="角色编码"
            rules={[
              { required: true, message: '请输入角色编码' },
              { pattern: /^[a-z][a-z0-9_]*$/, message: '仅支持小写字母/数字/下划线，且以字母开头' },
            ]}
          >
            <Input placeholder="如 warehouse_admin" />
          </Form.Item>
          <Form.Item name="name" label="角色名称" rules={[{ required: true, message: '请输入角色名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item name="role_desc" label="描述">
            <TextArea rows={3} />
          </Form.Item>
          <Form.Item name="data_scope" label="数据范围" rules={[{ required: true, message: '请选择数据范围' }]}>
            <Select options={DATA_SCOPE_OPTIONS} />
          </Form.Item>
          <Form.Item name="status" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit">创建</Button>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default Roles;
