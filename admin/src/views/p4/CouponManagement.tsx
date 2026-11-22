import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, DatePicker, InputNumber, Select, Tag, Space, message, Popconfirm } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import { couponApi } from '../../services/api';
import dayjs from 'dayjs';

const { TextArea } = Input;

const CouponManagement: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await couponApi.listCouponsAdmin();
      setData(res.data?.results || []);
    } catch { message.error('获取数据失败'); }
    finally { setLoading(false); }
  };

  useEffect(() => { fetchData(); }, []);

  const handleSave = async (values: any) => {
    const data = {
      ...values,
      start_at: values.start_at?.toISOString(),
      end_at: values.end_at?.toISOString(),
    };
    try {
      if (editing) {
        await couponApi.updateCoupon(editing.id, data);
        message.success('更新成功');
      } else {
        await couponApi.createCoupon(data);
        message.success('创建成功');
      }
      setModalVisible(false);
      form.resetFields();
      fetchData();
    } catch { message.error('保存失败'); }
  };

  const handleDelete = async (id: number) => {
    try {
      await couponApi.deleteCoupon(id);
      message.success('删除成功');
      fetchData();
    } catch { message.error('删除失败'); }
  };

  const statusMap: Record<string, { color: string; text: string }> = {
    active: { color: 'success', text: '启用' },
    inactive: { color: 'default', text: '停用' },
    expired: { color: 'error', text: '已过期' },
  };

  const typeMap: Record<string, string> = {
    discount: '满减券',
    percentage: '折扣券',
    free_shipping: '包邮券',
  };

  const columns = [
    { title: '优惠券名称', dataIndex: 'name', key: 'name' },
    { title: '券码', dataIndex: 'code', key: 'code', width: 120 },
    {
      title: '类型', dataIndex: 'type', key: 'type', width: 100,
      render: (t: string) => typeMap[t] || t,
    },
    { title: '优惠值', dataIndex: 'value', key: 'value', width: 80, render: (v: string, r: any) => r.type === 'percentage' ? `${Number(v) * 100}%` : `¥${v}` },
    { title: '使用门槛', dataIndex: 'min_order_amount', key: 'min_order_amount', width: 100, render: (v: string) => Number(v) > 0 ? `满¥${v}` : '无门槛' },
    { title: '领取/总量', dataIndex: 'used_count', key: 'used_count', width: 100, render: (v: string, r: any) => `${v}/${r.total_count || '不限'}` },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 80,
      render: (s: string) => <Tag color={statusMap[s]?.color}>{statusMap[s]?.text}</Tag>,
    },
    { title: '有效期', dataIndex: 'start_at', key: 'period', width: 180, render: (_: any, r: any) => `${dayjs(r.start_at).format('MM/DD')} ~ ${dayjs(r.end_at).format('MM/DD')}` },
    {
      title: '操作', key: 'action', width: 150,
      render: (_: any, r: any) => (
        <Space>
          <Button size="small" icon={<EditOutlined />} onClick={() => { setEditing(r); form.setFieldsValue({ ...r, start_at: dayjs(r.start_at), end_at: dayjs(r.end_at) }); setModalVisible(true); }}>编辑</Button>
          <Popconfirm title="确认删除?" onConfirm={() => handleDelete(r.id)}>
            <Button size="small" danger icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <h2>优惠券管理</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditing(null); form.resetFields(); setModalVisible(true); }}>
          创建优惠券
        </Button>
      </div>
      <Table columns={columns} dataSource={data} rowKey="id" loading={loading} />
      <Modal title={editing ? '编辑优惠券' : '创建优惠券'} open={modalVisible} onCancel={() => setModalVisible(false)}
        onOk={() => form.submit()} width={600}>
        <Form form={form} layout="vertical" onFinish={handleSave}>
          <Form.Item name="name" label="优惠券名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="券码" rules={[{ required: true }]}>
            <Input placeholder="如: SAVE100" />
          </Form.Item>
          <Form.Item name="type" label="类型" rules={[{ required: true }]}>
            <Select options={[
              { label: '满减券', value: 'discount' },
              { label: '折扣券', value: 'percentage' },
              { label: '包邮券', value: 'free_shipping' },
            ]} />
          </Form.Item>
          <Form.Item name="value" label="优惠值" rules={[{ required: true }]} tooltip="满减券填金额，折扣券填比例(0-1)">
            <InputNumber min={0} step={0.01} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="min_order_amount" label="使用门槛" initialValue={0}>
            <InputNumber min={0} step={0.01} style={{ width: '100%' }} addonBefore="满¥" />
          </Form.Item>
          <Form.Item name="max_discount" label="最大优惠金额(折扣券)">
            <InputNumber min={0} step={0.01} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="total_count" label="发行总量" initialValue={0} tooltip="0表示不限制">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="start_at" label="生效时间" rules={[{ required: true }]}>
            <DatePicker showTime style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="end_at" label="失效时间" rules={[{ required: true }]}>
            <DatePicker showTime style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="description" label="使用说明">
            <TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default CouponManagement;
