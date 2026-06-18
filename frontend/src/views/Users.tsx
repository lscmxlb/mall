import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Modal, message, Input, Select, Form, Tag } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, SearchOutlined, EnvironmentOutlined } from '@ant-design/icons';
import { userApi, adminApi } from '../services/api';

const { Search } = Input;
const { Option } = Select;

const Users: React.FC = () => {
  const [users, setUsers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchText, setSearchText] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [editModal, setEditModal] = useState(false);
  const [createModal, setCreateModal] = useState(false);
  const [addressModal, setAddressModal] = useState(false);
  const [currentUser, setCurrentUser] = useState<any>(null);
  const [addresses, setAddresses] = useState<any[]>([]);
  const [editForm] = Form.useForm();
  const [createForm] = Form.useForm();
  const [addressForm] = Form.useForm();

  useEffect(() => {
    fetchUsers();
  }, [searchText, statusFilter]);

  const fetchUsers = async () => {
    try {
      setLoading(true);
      const response = await userApi.list();
      let filteredUsers = response.data.results || response.data;

      // 过滤搜索
      if (searchText) {
        filteredUsers = filteredUsers.filter((user: any) =>
          user.username.toLowerCase().includes(searchText.toLowerCase()) ||
          user.name.toLowerCase().includes(searchText.toLowerCase()) ||
          user.email.toLowerCase().includes(searchText.toLowerCase())
        );
      }

      // 过滤状态
      if (statusFilter === 'active') {
        filteredUsers = filteredUsers.filter((user: any) => user.is_active);
      } else if (statusFilter === 'inactive') {
        filteredUsers = filteredUsers.filter((user: any) => !user.is_active);
      }

      setUsers(filteredUsers);
    } catch (error) {
      message.error('获取用户列表失败');
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (userId: number) => {
    Modal.confirm({
      title: '确认删除',
      content: '确定要删除该用户吗？此操作不可恢复！',
      onOk: async () => {
        try {
          await userApi.delete(userId);
          message.success('用户删除成功');
          fetchUsers();
        } catch (error) {
          message.error('删除用户失败');
        }
      },
    });
  };

  const handleEdit = (record: any) => {
    setCurrentUser(record);
    editForm.setFieldsValue(record);
    setEditModal(true);
  };

  const handleSave = async (values: any) => {
    if (!currentUser) return;
    try {
      await userApi.update(currentUser.id, values);
      message.success('用户信息已更新');
      setEditModal(false);
      editForm.resetFields();
      fetchUsers();
    } catch {
      message.error('更新失败');
    }
  };

  const handleCreate = async (values: any) => {
    try {
      await userApi.create(values);
      message.success('用户创建成功');
      setCreateModal(false);
      createForm.resetFields();
      fetchUsers();
    } catch {
      message.error('创建失败');
    }
  };

  const handleOpenAddresses = (record: any) => {
    setCurrentUser(record);
    setAddressModal(true);
    fetchAddresses(record.id);
  };

  const fetchAddresses = async (userId: number) => {
    try {
      const res = await adminApi.listAddresses(userId);
      setAddresses(res.data || []);
    } catch {
      message.error('获取地址列表失败');
    }
  };

  const handleAddAddress = async (values: any) => {
    if (!currentUser) return;
    try {
      await adminApi.createAddress(currentUser.id, values);
      message.success('地址已添加');
      addressForm.resetFields();
      fetchAddresses(currentUser.id);
    } catch {
      message.error('添加地址失败');
    }
  };

  const handleToggleDefault = async (addr: any) => {
    if (!currentUser) return;
    try {
      await adminApi.updateAddress(currentUser.id, addr.id, { is_default: !addr.is_default });
      message.success('已更新默认地址');
      fetchAddresses(currentUser.id);
    } catch {
      message.error('操作失败');
    }
  };

  const handleDeleteAddress = async (addrId: number) => {
    if (!currentUser) return;
    Modal.confirm({
      title: '确认删除',
      content: '确定要删除该地址吗？',
      onOk: async () => {
        try {
          await adminApi.deleteAddress(currentUser.id, addrId);
          message.success('地址已删除');
          fetchAddresses(currentUser.id);
        } catch {
          message.error('删除失败');
        }
      },
    });
  };

  const addressColumns = [
    {
      title: '收货人',
      dataIndex: 'name',
      key: 'name',
      width: 100,
    },
    {
      title: '联系电话',
      dataIndex: 'phone',
      key: 'phone',
      width: 130,
    },
    {
      title: '地址',
      key: 'address',
      render: (_: any, record: any) => `${record.province}${record.city}${record.district}${record.detail}`,
    },
    {
      title: '默认',
      dataIndex: 'is_default',
      key: 'is_default',
      width: 80,
      render: (val: boolean) => val ? <Tag color="green">默认</Tag> : '-',
    },
    {
      title: '操作',
      key: 'action',
      width: 180,
      render: (_: any, record: any) => (
        <Space size="middle">
          <Button size="small" onClick={() => handleToggleDefault(record)}>
            {record.is_default ? '取消默认' : '设为默认'}
          </Button>
          <Button size="small" danger onClick={() => handleDeleteAddress(record.id)}>删除</Button>
        </Space>
      ),
    },
  ];

  const columns = [
    {
      title: '用户名',
      dataIndex: 'username',
      key: 'username',
    },
    {
      title: '姓名',
      dataIndex: 'name',
      key: 'name',
    },
    {
      title: '昵称',
      dataIndex: 'nickname',
      key: 'nickname',
    },
    {
      title: '性别',
      dataIndex: 'gender',
      key: 'gender',
      render: (val: string) => ({ male: '男', female: '女', other: '其他' }[val] || '-'),
    },
    {
      title: '城市',
      dataIndex: 'city',
      key: 'city',
    },
    {
      title: '邮箱',
      dataIndex: 'email',
      key: 'email',
    },
    {
      title: '电话',
      dataIndex: 'phone',
      key: 'phone',
    },
    {
      title: '状态',
      dataIndex: 'is_active',
      key: 'is_active',
      render: (active: boolean) => active ? '启用' : '禁用',
    },
    {
      title: '注册时间',
      dataIndex: 'date_joined',
      key: 'date_joined',
      render: (date: string) => new Date(date).toLocaleDateString(),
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
            icon={<EnvironmentOutlined />}
            size="small"
            onClick={() => handleOpenAddresses(record)}
          >
            地址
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
        <h2>用户管理</h2>
        <div style={{ display: 'flex', gap: 12 }}>
          <Search
            placeholder="搜索用户名、姓名或邮箱"
            allowClear
            onChange={(e) => setSearchText(e.target.value)}
            style={{ width: 200 }}
            suffix={<SearchOutlined />}
          />
          <Select
            value={statusFilter}
            onChange={(value) => setStatusFilter(value)}
            style={{ width: 120 }}
          >
            <Option value="all">全部</Option>
            <Option value="active">启用</Option>
            <Option value="inactive">禁用</Option>
          </Select>
          <Button
            icon={<PlusOutlined />}
            type="primary"
            onClick={() => setCreateModal(true)}
          >
            新建用户
          </Button>
        </div>
      </div>

      <Table
        columns={columns}
        dataSource={users}
        rowKey="id"
        loading={loading}
        pagination={{ pageSize: 10 }}
      />

      <Modal
        title="编辑用户"
        open={editModal}
        onCancel={() => { setEditModal(false); editForm.resetFields(); }}
        footer={null}
      >
        <Form form={editForm} onFinish={handleSave} layout="vertical">
          <Form.Item name="username" label="用户名" rules={[{ required: true, message: '请输入用户名' }]}>
            <Input disabled />
          </Form.Item>
          <Form.Item name="name" label="姓名" rules={[{ required: true, message: '请输入姓名' }]}>
            <Input />
          </Form.Item>
          <Form.Item name="nickname" label="昵称">
            <Input />
          </Form.Item>
          <Form.Item name="gender" label="性别">
            <Select allowClear placeholder="请选择">
              <Option value="male">男</Option>
              <Option value="female">女</Option>
              <Option value="other">其他</Option>
            </Select>
          </Form.Item>
          <Form.Item name="email" label="邮箱">
            <Input />
          </Form.Item>
          <Form.Item name="phone" label="电话">
            <Input />
          </Form.Item>
          <Form.Item name="city" label="城市">
            <Input />
          </Form.Item>
          <Form.Item name="address" label="地址">
            <Input />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit">保存</Button>
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="新建用户"
        open={createModal}
        onCancel={() => { setCreateModal(false); createForm.resetFields(); }}
        footer={null}
      >
        <Form form={createForm} onFinish={handleCreate} layout="vertical">
          <Form.Item name="username" label="用户名" rules={[{ required: true, message: '请输入用户名' }]}>
            <Input />
          </Form.Item>
          <Form.Item name="password" label="密码" rules={[{ required: true, message: '请输入密码' }]}>
            <Input.Password />
          </Form.Item>
          <Form.Item name="name" label="姓名" rules={[{ required: true, message: '请输入姓名' }]}>
            <Input />
          </Form.Item>
          <Form.Item name="nickname" label="昵称">
            <Input />
          </Form.Item>
          <Form.Item name="gender" label="性别">
            <Select allowClear placeholder="请选择">
              <Option value="male">男</Option>
              <Option value="female">女</Option>
              <Option value="other">其他</Option>
            </Select>
          </Form.Item>
          <Form.Item name="email" label="邮箱">
            <Input />
          </Form.Item>
          <Form.Item name="phone" label="电话">
            <Input />
          </Form.Item>
          <Form.Item name="city" label="城市">
            <Input />
          </Form.Item>
          <Form.Item name="address" label="地址">
            <Input />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit">创建</Button>
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`配送地址 - ${currentUser?.username || ''}`}
        open={addressModal}
        onCancel={() => { setAddressModal(false); setAddresses([]); }}
        footer={null}
        width={700}
      >
        <Table
          size="small"
          columns={addressColumns}
          dataSource={addresses}
          rowKey="id"
          pagination={false}
        />
        <Form form={addressForm} onFinish={handleAddAddress} layout="inline" style={{ marginTop: 16 }}>
          <Form.Item name="name" rules={[{ required: true, message: '收货人' }]}>
            <Input placeholder="收货人" style={{ width: 100 }} />
          </Form.Item>
          <Form.Item name="phone" rules={[{ required: true, message: '联系电话' }]}>
            <Input placeholder="联系电话" style={{ width: 120 }} />
          </Form.Item>
          <Form.Item name="province" rules={[{ required: true, message: '省份' }]}>
            <Input placeholder="省份" style={{ width: 100 }} />
          </Form.Item>
          <Form.Item name="city" rules={[{ required: true, message: '城市' }]}>
            <Input placeholder="城市" style={{ width: 100 }} />
          </Form.Item>
          <Form.Item name="district" rules={[{ required: true, message: '区县' }]}>
            <Input placeholder="区县" style={{ width: 100 }} />
          </Form.Item>
          <Form.Item name="detail" rules={[{ required: true, message: '详细地址' }]}>
            <Input placeholder="详细地址" style={{ width: 200 }} />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit" icon={<PlusOutlined />}>添加地址</Button>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default Users;
