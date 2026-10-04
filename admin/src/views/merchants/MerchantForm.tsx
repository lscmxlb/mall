import React, { useState, useEffect } from 'react';
import { Form, Input, Button, Space, Select, Switch, InputNumber, message, Card, Divider } from 'antd';
import { ArrowLeftOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { merchantApi } from '../../services/merchantApi';

const { TextArea } = Input;

const MerchantForm: React.FC = () => {
  const [form] = Form.useForm();
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const [loading, setLoading] = useState(false);
  const [isEditing] = useState(!!id);
  const [categories, setCategories] = useState<any[]>([]);

  useEffect(() => {
    fetchCategories();
    if (id) loadMerchant(Number(id));
  }, [id]);

  const fetchCategories = async () => {
    try {
      const res = await merchantApi.categories();
      const list = Array.isArray(res.data?.results) ? res.data.results
        : Array.isArray(res.data) ? res.data
        : Array.isArray(res.results) ? res.results
        : [];
      setCategories(list);
    } catch { /* ignore */ }
  };

  const loadMerchant = async (merchantId: number) => {
    try {
      const res = await merchantApi.detail(merchantId);
      const data = res?.data ?? res;
      form.setFieldsValue({
        name: data.name, slug: data.slug, phone: data.phone, description: data.description,
        category: data.category, address: data.address, city: data.city, district: data.district,
        latitude: data.latitude, longitude: data.longitude, service_radius: data.service_radius,
        commission_rate: data.commission_rate ? Number(data.commission_rate) * 100 : undefined,
        is_delivery: data.is_delivery, delivery_fee: data.delivery_fee,
        min_order_amount: data.min_order_amount, status: data.status,
      });
    } catch {
      message.error('加载商户信息失败');
    }
  };

  const onFinish = async (values: any) => {
    setLoading(true);
    try {
      const data = { ...values, commission_rate: values.commission_rate ? values.commission_rate / 100 : undefined };
      if (id) {
        await merchantApi.update(Number(id), data);
        message.success('商户更新成功');
      } else {
        await merchantApi.create(data);
        message.success('商户创建成功');
      }
      navigate('/merchants');
    } catch {
      message.error('提交失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <Button icon={<ArrowLeftOutlined />} style={{ marginBottom: 16 }} onClick={() => navigate('/merchants')}>返回</Button>
      <Card title={isEditing ? '编辑商户' : '新增商户'}>
        <Form form={form} layout="vertical" onFinish={onFinish} initialValues={{ status: 'pending', is_delivery: false }}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
            <Form.Item name="name" label="商户名称" rules={[{ required: true, message: '请输入商户名称' }]}>
              <Input />
            </Form.Item>
            <Form.Item name="slug" label="URL标识" rules={[{ required: true, message: '请输入URL标识' }]}>
              <Input />
            </Form.Item>
            <Form.Item name="phone" label="联系电话">
              <Input />
            </Form.Item>
            <Form.Item name="category" label="商户类目">
              <Select>
                {categories.map(c => <Select.Option key={c.id} value={c.id}>{c.name}</Select.Option>)}
              </Select>
            </Form.Item>
            <Form.Item name="city" label="城市">
              <Input />
            </Form.Item>
            <Form.Item name="district" label="区县">
              <Input />
            </Form.Item>
            <Form.Item name="address" label="详细地址">
              <Input />
            </Form.Item>
            <Form.Item name="status" label="状态">
              <Select>
                <Select.Option value="pending">待审核</Select.Option>
                <Select.Option value="approved">已通过</Select.Option>
                <Select.Option value="suspended">已暂停</Select.Option>
                <Select.Option value="rejected">已拒绝</Select.Option>
              </Select>
            </Form.Item>
            <Form.Item name="commission_rate" label="抽佣比例(%)">
              <InputNumber min={0} max={100} step={0.5} style={{ width: '100%' }} addonAfter="%" />
            </Form.Item>
            <Form.Item name="service_radius" label="服务半径(km)">
              <InputNumber min={0} step={0.5} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="is_delivery" label="支持配送" valuePropName="checked">
              <Switch />
            </Form.Item>
            <Form.Item name="delivery_fee" label="配送费" dependencies={['is_delivery']}>
              <InputNumber min={0} step={0.5} style={{ width: '100%' }} prefix="¥" />
            </Form.Item>
            <Form.Item name="min_order_amount" label="起送金额">
              <InputNumber min={0} step={1} style={{ width: '100%' }} prefix="¥" />
            </Form.Item>
          </div>
          <Divider />
          <Form.Item name="description" label="商户简介">
            <TextArea rows={3} />
          </Form.Item>
          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit" loading={loading}>{isEditing ? '更新' : '创建'}</Button>
              <Button onClick={() => navigate('/merchants')}>取消</Button>
            </Space>
          </Form.Item>
        </Form>
      </Card>
    </div>
  );
};

export default MerchantForm;
