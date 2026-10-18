import React, { useState, useEffect } from 'react';
import { Table, Button, Input, InputNumber, Tag, Space, message, Popconfirm, Modal, Form, Select } from 'antd';
import { UserOutlined, EditOutlined, StopOutlined, CheckOutlined, TrophyOutlined } from '@ant-design/icons';
import { adminApi, integralAdjustApi } from '../services/api';
import type { ColumnsType } from 'antd/es/table';

interface UserInfo {
  id: number;
  username: string;
  name: string;
  email: string;
  phone: string;
  nickname: string;
  gender: string;
  city: string;
  address: string;
  is_active: boolean;
  is_staff: boolean;
  is_superuser: boolean;
  last_login: string;
  date_joined: string;
}

const AdminUserManagement: React.FC = () => {
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<UserInfo[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [editModal, setEditModal] = useState(false);
  const [integralModal, setIntegralModal] = useState(false);
  const [currentUser, setCurrentUser] = useState<UserInfo | null>(null);
  const [editForm] = Form.useForm();
  const [integralForm] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page, page_size: 20 };
      if (search) params.search = search;
      const res: any = await adminApi.listUsers(params);
      setData(res.data?.results || res.results || []);
      setTotal(res.data?.count || res.count || 0);
    } catch {
      message.error('获取用户列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, [page, search]);

  const handleToggleStatus = async (id: number) => {
    try {
      await adminApi.toggleStatus(id);
      message.success('状态已更新');
      fetchData();
    } catch {
      message.error('操作失败');
    }
  };

  const handleEdit = (record: UserInfo) => {
    setCurrentUser(record);
    editForm.setFieldsValue(record);
    setEditModal(true);
  };

  const handleSave = async (values: any) => {
    if (!currentUser) return;
    try {
      await adminApi.updateUser(currentUser.id, values);
      message.success('用户信息已更新');
      setEditModal(false);
      editForm.resetFields();
      fetchData();
    } catch {
      message.error('更新失败');
    }
  };

  const handleOpenIntegral = (record: UserInfo) => {
    setCurrentUser(record);
    integralForm.resetFields();
    setIntegralModal(true);
  };

  const handleAdjustIntegral = async (values: any) => {
    if (!currentUser) return;
    try {
      await integralAdjustApi.adjust(currentUser.id, values);
      message.success('积分调整成功');
      setIntegralModal(false);
      integralForm.resetFields();
    } catch {
      message.error('积分调整失败');
    }
  };

  const columns: ColumnsType<UserInfo> = [
    { title: '用户名', dataIndex: 'username', key: 'username', width: 120 },
    { title: '姓名', dataIndex: 'name', key: 'name', width: 100 },
    { title: '昵称', dataIndex: 'nickname', key: 'nickname', width: 100 },
    { title: '性别', dataIndex: 'gender', key: 'gender', width: 70,
      render: (val: string) => ({ male: '男', female: '女', other: '其他' }[val] || '-') },
    { title: '城市', dataIndex: 'city', key: 'city', width: 100 },
    { title: '邮箱', dataIndex: 'email', key: 'email', ellipsis: true },
    { title: '电话', dataIndex: 'phone', key: 'phone', width: 130 },
    {
      title: '状态',
      dataIndex: 'is_active',
      key: 'is_active',
      width: 90,
      render: (val: boolean) => (
        <Tag color={val ? 'green' : 'red'}>{val ? '启用' : '禁用'}</Tag>
      ),
    },
    {
      title: '角色',
      key: 'role',
      width: 120,
      render: (_, record: UserInfo) => (
        <Space>
          {record.is_superuser && <Tag color="red">超级管理员</Tag>}
          {record.is_staff && !record.is_superuser && <Tag color="blue">管理员</Tag>}
          {!record.is_staff && <Tag>普通用户</Tag>}
        </Space>
      ),
    },
    { title: '最后登录', dataIndex: 'last_login', key: 'last_login', width: 170 },
    {
      title: '操作',
      key: 'action',
      width: 240,
      render: (_, record: UserInfo) => (
        <Space>
          <Button size="small" icon={<EditOutlined />} onClick={() => handleEdit(record)}>编辑</Button>
          <Button size="small" icon={<TrophyOutlined />} onClick={() => handleOpenIntegral(record)}>积分</Button>
          <Popconfirm title={record.is_active ? '确认禁用?' : '确认启用?'} onConfirm={() => handleToggleStatus(record.id)}>
            <Button size="small" danger={record.is_active} icon={record.is_active ? <StopOutlined /> : <CheckOutlined />}>
              {record.is_active ? '禁用' : '启用'}
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <h2 style={{ margin: '0 0 12px 0' }}><UserOutlined /> 用户管理</h2>
        <Input.Search
          placeholder="搜索用户名/姓名/邮箱/电话"
          style={{ width: 300 }}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          onSearch={setSearch}
          allowClear
        />
      </div>

      <Table
        rowKey="id"
        columns={columns}
        dataSource={data}
        loading={loading}
        pagination={{
          current: page,
          pageSize: 20,
          total,
          onChange: (p) => setPage(p),
          showTotal: (t) => `共 ${t} 条`,
        }}
      />

      <Modal
        title="编辑用户信息"
        open={editModal}
        onCancel={() => { setEditModal(false); editForm.resetFields(); }}
        footer={null}
      >
        <Form form={editForm} onFinish={handleSave} layout="vertical">
          <Form.Item name="name" label="姓名" rules={[{ required: true, message: '请输入姓名' }]}>
            <Input />
          </Form.Item>
          <Form.Item name="nickname" label="昵称">
            <Input />
          </Form.Item>
          <Form.Item name="gender" label="性别">
            <Select allowClear placeholder="请选择性别">
              <Select.Option value="male">男</Select.Option>
              <Select.Option value="female">女</Select.Option>
              <Select.Option value="other">其他</Select.Option>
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
          <Form.Item name="is_staff" label="管理员" valuePropName="checked">
            <Select>
              <Select.Option value={true}>是</Select.Option>
              <Select.Option value={false}>否</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit">保存</Button>
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`调整积分 - ${currentUser?.username || ''}`}
        open={integralModal}
        onCancel={() => { setIntegralModal(false); integralForm.resetFields(); }}
        footer={null}
      >
        <Form form={integralForm} onFinish={handleAdjustIntegral} layout="vertical">
          <Form.Item name="amount" label="调整数量（正数增加，负数减少）" rules={[{ required: true, message: '请输入调整数量' }]}>
            <InputNumber style={{ width: '100%' }} precision={0} />
          </Form.Item>
          <Form.Item name="reason" label="原因">
            <Input placeholder="管理员调整" />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit">确认调整</Button>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default AdminUserManagement;
