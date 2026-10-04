import React, { useState, useEffect } from 'react';
import { Form, Input, Button, Select, Space, message, Table, Tag, Divider } from 'antd';
import { PlusOutlined, DeleteOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { orderApi, productApi } from '../../services/api';
import { apiClient } from '../../services/apiClient';

const { Option } = Select;
const { TextArea } = Input;

interface OrderItemRow {
  key: number;
  product_id?: number;
  sku_id?: number;
  quantity: number;
}

const PAYMENT_METHODS = [
  { value: 'wechat', label: '微信支付' },
  { value: 'alipay', label: '支付宝' },
  { value: 'cod', label: '货到付款' },
  { value: 'bank_transfer', label: '银行转账' },
];

const OrderForm: React.FC = () => {
  const navigate = useNavigate();
  const params = useParams();
  const [form] = Form.useForm();
  const [loading, setLoading] = useState(false);
  const [products, setProducts] = useState<any[]>([]);
  const [channels, setChannels] = useState<any[]>([]);
  const [items, setItems] = useState<OrderItemRow[]>([{ key: 1, quantity: 1 }]);
  const [skuOptions, setSkuOptions] = useState<Record<number, any[]>>({});
  const [isEditing, setIsEditing] = useState(false);
  const [order, setOrder] = useState<any>(null);
  const channelCode = Form.useWatch('channel_code', form);

  // 商品与渠道数据
  const fetchBaseData = async () => {
    try {
      const res = await productApi.list({ page_size: 100, status: 'published' });
      setProducts(res.data.results || []);
    } catch (error) {
      console.error('获取商品列表失败:', error);
    }
    try {
      const res = await orderApi.channels();
      setChannels(res.data.results || []);
    } catch (error) {
      console.error('获取渠道列表失败:', error);
    }
  };

  // 加载订单详情（编辑模式：仅允许改支付方式与备注）
  const loadOrder = async (id: number) => {
    try {
      const response = await orderApi.detail(id);
      const data = response.data;
      setOrder(data);
      form.setFieldsValue({
        payment_method: data.payment_method,
        notes: data.notes,
      });
    } catch (error) {
      console.error('加载订单详情失败:', error);
      message.error('加载订单详情失败');
    }
  };

  const handleProductChange = async (index: number, productId: number) => {
    const next = [...items];
    next[index] = { ...next[index], product_id: productId, sku_id: undefined };
    setItems(next);
    if (skuOptions[productId]) return;
    try {
      const res = await apiClient.get(`/products/${productId}/`);
      const skus = (res.data.skus || []).filter((s: any) => s.is_active);
      setSkuOptions((prev) => ({ ...prev, [productId]: skus }));
      if (skus.length === 1) {
        const after = [...next];
        after[index] = { ...after[index], sku_id: skus[0].id };
        setItems(after);
      }
    } catch (error) {
      console.error('获取商品 SKU 失败:', error);
    }
  };

  const onFinish = async (values: any) => {
    setLoading(true);
    try {
      if (params.id) {
        // 编辑模式：仅备注与支付方式（状态流转走订单操作页）
        await orderApi.update(Number(params.id), {
          payment_method: values.payment_method,
          notes: values.notes || '',
        });
        message.success('订单更新成功');
        navigate('/orders');
        return;
      }

      // 创建模式：渠道下单（sku_id 口径 + receiver 收货信息）
      const validItems = items.filter((i) => i.product_id && i.quantity > 0);
      if (validItems.length === 0) {
        message.error('请至少添加一个商品');
        setLoading(false);
        return;
      }
      const missingSku = validItems.find((i) => !i.sku_id);
      if (missingSku) {
        message.error('存在未选择规格的商品，请先选择 SKU');
        setLoading(false);
        return;
      }

      const receiver = {
        name: values.receiver_name,
        phone: values.receiver_phone,
        province: values.province || '',
        city: values.city || '',
        district: values.district || '',
        detail: values.detail,
      };

      await orderApi.create({
        channel_code: values.channel_code || 'mall',
        order_type: 'product',
        payment_method: values.payment_method || 'cod',
        notes: values.notes || '',
        receiver,
        items: validItems.map((i) => ({
          product_id: i.product_id,
          sku_id: i.sku_id,
          quantity: i.quantity,
        })),
      });
      message.success('订单创建成功');
      navigate('/orders');
    } catch (error: any) {
      console.error('提交订单失败:', error);
      message.error(error.message || '提交订单失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchBaseData();
    if (params.id) {
      setIsEditing(true);
      loadOrder(Number(params.id));
    }
  }, [params.id]);

  const itemColumns = [
    {
      title: '商品',
      key: 'product',
      render: (_: any, row: OrderItemRow) => (
        <Select
          value={row.product_id}
          onChange={(val) => handleProductChange(items.indexOf(row), val)}
          placeholder="选择商品"
          style={{ width: 260 }}
          showSearch
          optionFilterProp="children"
        >
          {products.map((p) => (
            <Option key={p.id} value={p.id}>{p.title}</Option>
          ))}
        </Select>
      ),
    },
    {
      title: 'SKU',
      key: 'sku',
      render: (_: any, row: OrderItemRow) => {
        const skus = row.product_id ? skuOptions[row.product_id] || [] : [];
        return (
          <Select
            value={row.sku_id}
            onChange={(val) => {
              const next = [...items];
              next[items.indexOf(row)] = { ...row, sku_id: val };
              setItems(next);
            }}
            placeholder={row.product_id ? '选择规格' : '先选商品'}
            style={{ width: 220 }}
            disabled={!row.product_id}
          >
            {skus.map((s: any) => (
              <Option key={s.id} value={s.id}>
                {s.spec_display || s.code}（¥{s.price} 库存{s.stock}）
              </Option>
            ))}
          </Select>
        );
      },
    },
    {
      title: '数量',
      key: 'quantity',
      render: (_: any, row: OrderItemRow) => (
        <Input
          type="number"
          min={1}
          value={row.quantity}
          onChange={(e) => {
            const next = [...items];
            next[items.indexOf(row)] = { ...row, quantity: parseInt(e.target.value) || 1 };
            setItems(next);
          }}
          style={{ width: 80 }}
        />
      ),
    },
    {
      title: '',
      key: 'action',
      render: (_: any, row: OrderItemRow) => (
        <Button
          type="text"
          danger
          icon={<DeleteOutlined />}
          disabled={items.length <= 1}
          onClick={() => setItems(items.filter((i) => i !== row))}
        />
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <h2>{isEditing ? '编辑订单' : '新建订单'}</h2>
      </div>

      {isEditing && order ? (
        <div style={{ maxWidth: 640 }}>
          <div style={{ marginBottom: 16, padding: 16, background: '#f5f5f5', borderRadius: 4 }}>
            <div style={{ marginBottom: 8 }}>
              <strong>订单号：</strong>{order.order_number}
              <Tag color="blue" style={{ marginLeft: 12 }}>{order.status_display || order.status}</Tag>
              <Tag color="purple">{order.channel_name || order.channel_code}</Tag>
            </div>
            <div style={{ marginBottom: 8 }}>
              <strong>金额：</strong>总额 ¥{order.total_amount} / 实付 ¥{order.final_amount}
            </div>
            {order.receiver && (
              <div style={{ marginBottom: 8 }}>
                <strong>收货信息：</strong>
                {order.receiver.name} {order.receiver.phone} {order.receiver.full_address}
              </div>
            )}
            <div style={{ color: '#999', fontSize: 12 }}>
              状态流转请到订单详情「订单操作」页执行；此处仅可修改支付方式与备注。
            </div>
          </div>

          <Form form={form} layout="vertical" onFinish={onFinish}>
            <Form.Item name="payment_method" label="支付方式">
              <Select placeholder="请选择支付方式">
                {PAYMENT_METHODS.map((m) => (
                  <Option key={m.value} value={m.value}>{m.label}</Option>
                ))}
              </Select>
            </Form.Item>
            <Form.Item name="notes" label="备注">
              <TextArea rows={3} placeholder="请输入订单备注" />
            </Form.Item>
            <Form.Item>
              <Space>
                <Button type="primary" htmlType="submit" loading={loading}>保存</Button>
                <Button onClick={() => navigate('/orders')}>取消</Button>
              </Space>
            </Form.Item>
          </Form>
        </div>
      ) : (
        <Form
          form={form}
          layout="vertical"
          onFinish={onFinish}
          initialValues={{
            channel_code: 'mall',
            payment_method: 'cod',
          }}
        >
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
            <Form.Item
              name="channel_code"
              label="销售渠道"
              rules={[{ required: true, message: '请选择销售渠道' }]}
            >
              <Select placeholder="请选择销售渠道">
                {channels.map((c) => (
                  <Option key={c.code} value={c.code}>{c.name}（{c.code}）</Option>
                ))}
              </Select>
            </Form.Item>
            <Form.Item
              name="payment_method"
              label="支付方式"
              rules={[{ required: true, message: '请选择支付方式' }]}
            >
              <Select placeholder="请选择支付方式">
                {PAYMENT_METHODS.map((m) => (
                  <Option key={m.value} value={m.value}>{m.label}</Option>
                ))}
              </Select>
            </Form.Item>
          </div>

          <Divider orientation="left">收货信息{channelCode !== 'mall' && '（非商城渠道可选填）'}</Divider>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 24 }}>
            <Form.Item
              name="receiver_name"
              label="收货人"
              rules={channelCode === 'mall' ? [{ required: true, message: '请输入收货人' }] : []}
            >
              <Input placeholder="请输入收货人姓名" />
            </Form.Item>
            <Form.Item
              name="receiver_phone"
              label="联系电话"
              rules={channelCode === 'mall' ? [{ required: true, message: '请输入联系电话' }] : []}
            >
              <Input placeholder="请输入联系电话" />
            </Form.Item>
            <Form.Item name="province" label="省份">
              <Input placeholder="省份" />
            </Form.Item>
            <Form.Item name="city" label="城市">
              <Input placeholder="城市" />
            </Form.Item>
            <Form.Item name="district" label="区县">
              <Input placeholder="区县" />
            </Form.Item>
            <Form.Item
              name="detail"
              label="详细地址"
              rules={channelCode === 'mall' ? [{ required: true, message: '请输入详细地址' }] : []}
            >
              <Input placeholder="详细地址" />
            </Form.Item>
          </div>

          <Divider orientation="left">商品明细</Divider>
          <Table
            columns={itemColumns}
            dataSource={items}
            pagination={false}
            rowKey="key"
            style={{ marginBottom: 12 }}
          />
          <Button
            icon={<PlusOutlined />}
            onClick={() => setItems([...items, { key: Date.now(), quantity: 1 }])}
            style={{ marginBottom: 24 }}
          >
            添加商品
          </Button>

          <Form.Item name="notes" label="备注">
            <TextArea rows={3} placeholder="请输入订单备注" />
          </Form.Item>

          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit" loading={loading}>创建订单</Button>
              <Button onClick={() => navigate('/orders')}>取消</Button>
            </Space>
          </Form.Item>
        </Form>
      )}
    </div>
  );
};

export default OrderForm;
