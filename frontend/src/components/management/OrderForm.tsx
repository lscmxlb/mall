import React, { useState, useEffect } from 'react';
import { Form, Input, Button, Select, DatePicker, Space, message, Upload } from 'antd';
import { PlusOutlined, UploadOutlined, DollarOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { orderApi, productApi } from '../../services/api';

const { Option } = Select;
const { TextArea } = Input;

interface OrderFormData {
  user_id: number;
  order_type: 'product' | 'service' | 'subscription';
  status: 'pending' | 'confirmed' | 'shipped' | 'delivered' | 'cancelled' | 'refunded';
  total_amount: string;
  discount_amount: string;
  final_amount: string;
  payment_method: string;
  shipping_address: string;
  billing_address: string;
  notes: string;
}

const OrderForm: React.FC = () => {
  const navigate = useNavigate();
  const params = useParams();
  const [form] = Form.useForm();
  const [loading, setLoading] = useState(false);
  const [products, setProducts] = useState<any[]>([]);
  const [users, setUsers] = useState<any[]>([]);
  const [isEditing, setIsEditing] = useState(false);

  // 获取用户和产品数据
  const fetchUsersAndProducts = async () => {
    try {
      // 模拟获取用户数据
      setUsers([
        { id: 1, username: 'admin', email: 'admin@example.com' },
        { id: 2, username: 'user1', email: 'user1@example.com' },
        { id: 3, username: 'user2', email: 'user2@example.com' },
      ]);
      
      // 获取产品列表用于订单项
      const response = await productApi.list({ page_size: 100 });
      setProducts(response.data.results || []);
    } catch (error) {
      console.error('获取用户和产品数据失败:', error);
    }
  };

  // 加载订单详情（编辑模式）
  const loadOrder = async (id: number) => {
    try {
      const response = await orderApi.detail(id);
      const order = response.data;
      
      form.setFieldsValue({
        user_id: order.user.id,
        order_type: order.order_type,
        status: order.status,
        total_amount: order.total_amount.toString(),
        discount_amount: order.discount_amount.toString(),
        final_amount: order.final_amount.toString(),
        payment_method: order.payment_method,
        shipping_address: order.shipping_address,
        billing_address: order.billing_address,
        notes: order.notes,
      });
    } catch (error) {
      console.error('加载订单详情失败:', error);
      message.error('加载订单详情失败');
    }
  };

  // 提交表单
  const onFinish = async (values: OrderFormData) => {
    setLoading(true);
    try {
      const formData = {
        ...values,
        total_amount: parseFloat(values.total_amount),
        discount_amount: parseFloat(values.discount_amount),
        final_amount: parseFloat(values.final_amount),
      };

      if (params.id) {
        // 编辑模式
        await orderApi.update(Number(params.id), formData);
        message.success('订单更新成功');
      } else {
        // 创建模式
        await orderApi.create(formData);
        message.success('订单创建成功');
      }
      
      navigate('/orders');
    } catch (error) {
      console.error('提交订单失败:', error);
      message.error('提交订单失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchUsersAndProducts();
    
    if (params.id) {
      setIsEditing(true);
      loadOrder(Number(params.id));
    }
  }, [params.id]);

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <h2>{isEditing ? '编辑订单' : '新建订单'}</h2>
      </div>

      <Form
        form={form}
        layout="vertical"
        onFinish={onFinish}
        initialValues={{
          order_type: 'product',
          status: 'pending',
          discount_amount: '0',
        }}
      >
        {/* 基本信息 */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
          <Form.Item
            name="user_id"
            label="用户"
            rules={[{ required: true, message: '请选择用户' }]}
          >
            <Select placeholder="请选择用户">
              {users.map(user => (
                <Option key={user.id} value={user.id}>
                  {user.username} ({user.email})
                </Option>
              ))}
            </Select>
          </Form.Item>
          
          <Form.Item
            name="order_type"
            label="订单类型"
            rules={[{ required: true, message: '请选择订单类型' }]}
          >
            <Select placeholder="请选择订单类型">
              <Option value="product">产品订单</Option>
              <Option value="service">服务订单</Option>
              <Option value="subscription">订阅订单</Option>
            </Select>
          </Form.Item>
        </div>

        {/* 状态和金额 */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
          <Form.Item
            name="status"
            label="状态"
            rules={[{ required: true, message: '请选择订单状态' }]}
          >
            <Select placeholder="请选择状态">
              <Option value="pending">待处理</Option>
              <Option value="confirmed">已确认</Option>
              <Option value="shipped">已发货</Option>
              <Option value="delivered">已送达</Option>
              <Option value="cancelled">已取消</Option>
              <Option value="refunded">已退款</Option>
            </Select>
          </Form.Item>
          
          <Form.Item
            name="payment_method"
            label="支付方式"
            rules={[{ required: true, message: '请输入支付方式' }]}
          >
            <Input placeholder="请输入支付方式" />
          </Form.Item>
        </div>

        {/* 金额信息 */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 24, marginBottom: 24 }}>
          <Form.Item
            name="total_amount"
            label="总金额"
            rules={[{ required: true, message: '请输入总金额' }]}
          >
            <Input 
              prefix={<DollarOutlined />}
              type="number"
              step="0.01"
              placeholder="请输入总金额"
            />
          </Form.Item>
          
          <Form.Item
            name="discount_amount"
            label="折扣金额"
          >
            <Input 
              prefix={<DollarOutlined />}
              type="number"
              step="0.01"
              placeholder="请输入折扣金额"
            />
          </Form.Item>
          
          <Form.Item
            name="final_amount"
            label="实付金额"
            rules={[{ required: true, message: '请输入实付金额' }]}
          >
            <Input 
              prefix={<DollarOutlined />}
              type="number"
              step="0.01"
              placeholder="请输入实付金额"
            />
          </Form.Item>
        </div>

        {/* 地址信息 */}
        <div style={{ marginBottom: 24 }}>
          <Form.Item
            name="shipping_address"
            label="收货地址"
            rules={[{ required: true, message: '请输入收货地址' }]}
          >
            <TextArea rows={3} placeholder="请输入收货地址" />
          </Form.Item>
        </div>

        <div style={{ marginBottom: 24 }}>
          <Form.Item
            name="billing_address"
            label="账单地址"
          >
            <TextArea rows={3} placeholder="请输入账单地址" />
          </Form.Item>
        </div>

        {/* 备注 */}
        <Form.Item
          name="notes"
          label="备注"
        >
          <TextArea rows={4} placeholder="请输入订单备注" />
        </Form.Item>

        {/* 操作按钮 */}
        <Form.Item>
          <Space>
            <Button type="primary" htmlType="submit" loading={loading}>
              {isEditing ? '更新订单' : '创建订单'}
            </Button>
            <Button onClick={() => navigate('/orders')}>
              取消
            </Button>
          </Space>
        </Form.Item>
      </Form>
    </div>
  );
};

export default OrderForm;