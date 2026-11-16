import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, InputNumber, message, Popconfirm, Tag, Select, Switch } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import { storeApi } from '../../services/api';

const { Option } = Select;

const StoreManagement: React.FC = () => {
  const [stores, setStores] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingItem, setEditingItem] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await storeApi.listAdmin();
      setStores(res.data?.results || []);
    } catch (e) {
      message.error('加载失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(); }, []);

  const handleSubmit = async () => {
    const values = await form.validateFields();
    try {
      if (editingItem) {
        await storeApi.update(editingItem.id, values);
        message.success('门店已更新');
      } else {
        await storeApi.create(values);
        message.success('门店已创建');
      }
      setModalVisible(false);
      form.resetFields();
      fetchData();
    } catch (e) {
      message.error('操作失败');
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await storeApi.delete(id);
      message.success('已删除');
      fetchData();
    } catch (e) {
      message.error('删除失败');
    }
  };

  const statusMap: Record<string, string> = { open: '营业中', closed: '已停业', maintenance: '装修中' };
  const statusColor: Record<string, string> = { open: 'green', closed: 'red', maintenance: 'orange' };

  const columns = [
    { title: '门店名称', dataIndex: 'name', key: 'name' },
    { title: '编码', dataIndex: 'code', key: 'code' },
    { title: '电话', dataIndex: 'phone', key: 'phone' },
    { title: '地址', dataIndex: 'address', key: 'address', ellipsis: true, render: (_: any, r: any) => `${r.province}${r.city}${r.district}${r.address}` },
    { title: '营业状态', dataIndex: 'status', key: 'status', render: (v: string) => <Tag color={statusColor[v]}>{statusMap[v] || v}</Tag> },
    { title: '自提', dataIndex: 'is_pickup_point', key: 'is_pickup_point', render: (v: boolean) => v ? <Tag color="blue">支持</Tag> : '不支持' },
    {
      title: '操作', key: 'action',
      render: (_: any, record: any) => (
        <>
          <Button type="link" icon={<EditOutlined />} onClick={() => { setEditingItem(record); form.setFieldsValue(record); setModalVisible(true); }} />
          <Popconfirm title="确认删除?" onConfirm={() => handleDelete(record.id)}>
            <Button type="link" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>门店管理</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditingItem(null); form.resetFields(); setModalVisible(true); }}>
          新增门店
        </Button>
      </div>
      <Table columns={columns} dataSource={stores} rowKey="id" loading={loading} />
      <Modal title={editingItem ? '编辑门店' : '新增门店'} open={modalVisible} onOk={handleSubmit} onCancel={() => setModalVisible(false)}>
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="门店名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="code" label="门店编码" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="phone" label="联系电话" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="province" label="省份" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="city" label="城市" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="district" label="区县" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="address" label="详细地址" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="business_hours" label="营业时间" initialValue="09:00-21:00"><Input /></Form.Item>
          <Form.Item name="status" label="营业状态" initialValue="open">
            <Select><Option value="open">营业中</Option><Option value="closed">已停业</Option><Option value="maintenance">装修中</Option></Select>
          </Form.Item>
          <Form.Item name="manager" label="店长"><Input /></Form.Item>
          <Form.Item name="is_pickup_point" label="支持自提" valuePropName="checked" initialValue={true}><Switch /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default StoreManagement;
