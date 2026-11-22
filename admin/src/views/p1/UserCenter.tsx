import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, message, Tag, Tabs, Descriptions, Popconfirm } from 'antd';
import { PlusOutlined, DeleteOutlined } from '@ant-design/icons';
import { userP1Api } from '../../services/api';

const UserCenter: React.FC = () => {
  const [balance, setBalance] = useState({ total: 0, locked: 0 });
  const [integralLogs, setIntegralLogs] = useState<any[]>([]);
  const [addresses, setAddresses] = useState<any[]>([]);
  const [platforms, setPlatforms] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [addressModal, setAddressModal] = useState(false);
  const [editingAddress, setEditingAddress] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const [bal, logs, addrs, plats] = await Promise.all([
        userP1Api.getIntegralBalance(),
        userP1Api.getIntegralLogs({ page: 1, page_size: 20 }),
        userP1Api.getAddresses(),
        userP1Api.getPlatforms(),
      ]);
      setBalance(bal.data || bal);
      setIntegralLogs(logs.results || []);
      setAddresses(addrs.results || []);
      setPlatforms(plats.results || []);
    } catch (e) {
      message.error('加载失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(); }, []);

  const handleAddressSubmit = async () => {
    const values = await form.validateFields();
    try {
      if (editingAddress) {
        await userP1Api.updateAddress(editingAddress.id, values);
        message.success('地址已更新');
      } else {
        await userP1Api.createAddress(values);
        message.success('地址已创建');
      }
      setAddressModal(false);
      form.resetFields();
      fetchData();
    } catch (e) {
      message.error('操作失败');
    }
  };

  const handleDeleteAddress = async (id: number) => {
    try {
      await userP1Api.deleteAddress(id);
      message.success('地址已删除');
      fetchData();
    } catch (e) {
      message.error('删除失败');
    }
  };

  const handleUnbindPlatform = async (platform: string) => {
    try {
      await userP1Api.unbindPlatform({ platform });
      message.success('已解绑');
      fetchData();
    } catch (e) {
      message.error('解绑失败');
    }
  };

  const integralColumns = [
    { title: '类型', dataIndex: 'type_display', key: 'type_display' },
    { title: '来源', dataIndex: 'source_display', key: 'source_display' },
    { title: '数量', dataIndex: 'amount', key: 'amount', render: (v: number) => <Tag color={v >= 0 ? 'green' : 'red'}>{v >= 0 ? '+' : ''}{v}</Tag> },
    { title: '余额', dataIndex: 'balance', key: 'balance' },
    { title: '备注', dataIndex: 'reason', key: 'reason', ellipsis: true, render: (v: string) => v || '-' },
    { title: '时间', dataIndex: 'created_at', key: 'created_at' },
  ];

  const addressColumns = [
    { title: '收货人', dataIndex: 'name', key: 'name' },
    { title: '电话', dataIndex: 'phone', key: 'phone' },
    { title: '地址', dataIndex: 'detail', key: 'detail', render: (_: any, r: any) => `${r.province}${r.city}${r.district}${r.detail}` },
    { title: '默认', dataIndex: 'is_default', key: 'is_default', render: (v: boolean) => v ? <Tag color="blue">默认</Tag> : '-' },
    {
      title: '操作', key: 'action',
      render: (_: any, record: any) => (
        <>
          <Button type="link" onClick={() => { setEditingAddress(record); form.setFieldsValue(record); setAddressModal(true); }}>编辑</Button>
          <Popconfirm title="确认删除?" onConfirm={() => handleDeleteAddress(record.id)}>
            <Button type="link" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </>
      ),
    },
  ];

  const platformColumns = [
    { title: '平台', dataIndex: 'platform_display', key: 'platform_display' },
    { title: '昵称', dataIndex: 'nickname', key: 'nickname', render: (v: string) => v || '-' },
    { title: '状态', dataIndex: 'is_bound', key: 'is_bound', render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '已绑定' : '已解绑'}</Tag> },
    { title: '绑定时间', dataIndex: 'bound_at', key: 'bound_at' },
    {
      title: '操作', key: 'action',
      render: (_: any, record: any) => record.is_bound ? (
        <Popconfirm title="确认解绑?" onConfirm={() => handleUnbindPlatform(record.platform)}>
          <Button type="link" danger>解绑</Button>
        </Popconfirm>
      ) : null,
    },
  ];

  return (
    <div>
      <h2>个人中心</h2>
      <Descriptions bordered style={{ marginBottom: 24 }} column={2}>
        <Descriptions.Item label="积分余额">{balance.total}</Descriptions.Item>
        <Descriptions.Item label="锁定积分">{balance.locked}</Descriptions.Item>
      </Descriptions>
      <Tabs
        items={[
          { key: 'integral', label: '积分日志', children: <Table columns={integralColumns} dataSource={integralLogs} rowKey="id" loading={loading} pagination={{ pageSize: 20 }} /> },
          {
            key: 'address', label: '收货地址', children: (
              <div>
                <Button type="primary" icon={<PlusOutlined />} style={{ marginBottom: 16 }}
                  onClick={() => { setEditingAddress(null); form.resetFields(); setAddressModal(true); }}>
                  新增地址
                </Button>
                <Table columns={addressColumns} dataSource={addresses} rowKey="id" loading={loading} />
              </div>
            ),
          },
          { key: 'platform', label: '平台绑定', children: <Table columns={platformColumns} dataSource={platforms} rowKey="id" loading={loading} /> },
        ]}
      />
      <Modal title={editingAddress ? '编辑地址' : '新增地址'} open={addressModal} onOk={handleAddressSubmit} onCancel={() => setAddressModal(false)}>
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="收货人" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="phone" label="联系电话" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="province" label="省份" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="city" label="城市" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="district" label="区县" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="detail" label="详细地址" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="postal_code" label="邮编"><Input /></Form.Item>
          <Form.Item name="is_default" label="设为默认" valuePropName="checked" initialValue={false}><Input type="checkbox" /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default UserCenter;
