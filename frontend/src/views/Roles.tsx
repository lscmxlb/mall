import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Modal, message, Input, Form } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, SearchOutlined } from '@ant-design/icons';
import { roleApi } from '../services/api';

const { Search, TextArea } = Input;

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

      // 过滤搜索
      if (searchText) {
        filteredRoles = filteredRoles.filter((role: any) =>
          role.name.toLowerCase().includes(searchText.toLowerCase()) ||
          role.description.toLowerCase().includes(searchText.toLowerCase())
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
        } catch (error) {
          message.error('删除角色失败');
        }
      },
    });
  };

  const handleEdit = (record: any) => {
    setCurrentRole(record);
    editForm.setFieldsValue(record);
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
    } catch {
      message.error('更新失败');
    }
  };

  const handleCreate = async (values: any) => {
    try {
      await roleApi.create(values);
      message.success('角色创建成功');
      setCreateModal(false);
      createForm.resetFields();
      fetchRoles();
    } catch {
      message.error('创建失败');
    }
  };

  const columns = [
    {
      title: '角色名称',
      dataIndex: 'name',
      key: 'name',
    },
    {
      title: '描述',
      dataIndex: 'description',
      key: 'description',
      ellipsis: true,
    },
    {
      title: '权限数量',
      dataIndex: 'permissions',
      key: 'permissions',
      render: (permissions: any[]) => permissions?.length || 0,
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (date: string) => date ? new Date(date).toLocaleDateString() : '-',
    },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: any) => (
        <Space size="middle">
          <Button
            icon={<EditOutlined />}
            size="small"
            onClick={() => handleEdit(record)}
          >
            编辑
          </Button>
          <Button
            icon={<DeleteOutlined />}
            size="small"
            danger
            onClick={() => handleDelete(record.id)}
          >
            删除
          </Button>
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
            placeholder="搜索角色名称或描述"
            allowClear
            onChange={(e) => setSearchText(e.target.value)}
            style={{ width: 200 }}
            suffix={<SearchOutlined />}
          />
          <Button
            icon={<PlusOutlined />}
            type="primary"
            onClick={() => setCreateModal(true)}
          >
            新建角色
          </Button>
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
          <Form.Item name="description" label="描述">
            <TextArea rows={3} />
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
        <Form form={createForm} onFinish={handleCreate} layout="vertical">
          <Form.Item name="name" label="角色名称" rules={[{ required: true, message: '请输入角色名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <TextArea rows={3} />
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
