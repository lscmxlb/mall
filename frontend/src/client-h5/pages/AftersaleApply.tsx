import React, { useState } from 'react';
import { Form, Input, Picker, Button, Toast, TextArea } from 'antd-mobile';
import { useNavigate, useParams } from 'react-router-dom';
import { message } from 'antd';
import { reviewApi } from '../api/review';

const typeOptions = [
  { label: '仅退款', value: 'only_refund' },
  { label: '退货退款', value: 'return_refund' },
];

export default function AftersaleApplyPage() {
  const navigate = useNavigate();
  const { orderId } = useParams<{ orderId: string }>();
  const [submitting, setSubmitting] = useState(false);
  const [images, setImages] = useState<string[]>([]);

  const handleSubmit = async (values: any) => {
    setSubmitting(true);
    try {
      await reviewApi.apply({
        order_id: parseInt(orderId || values.order_id),
        type: values.type,
        amount: parseFloat(values.amount),
        reason: values.reason,
        images: images.length > 0 ? images : undefined,
      });
      Toast.show({ icon: 'success', content: '申请已提交' });
      navigate('/h5/aftersale');
    } catch (err: any) {
      message.error(err.message || '申请失败');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="h5-page h5-aftersale-apply">
      <div className="h5-detail-header">
        <span onClick={() => navigate(-1)} style={{ fontSize: 20, cursor: 'pointer' }}>←</span>
        <span>申请售后</span>
        <div style={{ width: 20 }} />
      </div>

      <Form
        layout="horizontal"
        initialValues={{ order_id: orderId, type: 'only_refund' }}
        onFinish={handleSubmit}
        footer={
          <Button block type="submit" color="primary" loading={submitting}>
            提交申请
          </Button>
        }
      >
        <Form.Item
          name="order_id"
          label="订单号"
          rules={[{ required: true, message: '请输入订单号' }]}
        >
          <Input placeholder="订单ID" disabled={!!orderId} />
        </Form.Item>
        <Form.Item
          name="type"
          label="售后类型"
          rules={[{ required: true }]}
        >
          <Picker columns={[typeOptions.map((t) => ({ label: t.label, value: t.value }))]} />
        </Form.Item>
        <Form.Item
          name="amount"
          label="退款金额"
          rules={[{ required: true, message: '请输入退款金额' }]}
        >
          <Input type="number" placeholder="退款金额" />
        </Form.Item>
        <Form.Item
          name="reason"
          label="申请原因"
          rules={[{ required: true, message: '请输入申请原因' }]}
        >
          <TextArea placeholder="请描述问题" rows={3} maxLength={200} showCount />
        </Form.Item>
        <Form.Item name="images" label="凭证图片">
          <Input placeholder="图片URL，多个用逗号分隔" />
        </Form.Item>
      </Form>
    </div>
  );
}
