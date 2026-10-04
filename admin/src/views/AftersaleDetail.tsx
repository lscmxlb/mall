import React, { useState, useEffect } from 'react';
import { Card, Descriptions, Tag, Button, Timeline, message, Space, Modal, Form, Input, Select } from 'antd';
import { ArrowLeftOutlined, CheckCircleOutlined, CloseCircleOutlined } from '@ant-design/icons';
import { aftersaleApi } from '../services/api';
import { useNavigate, useParams } from 'react-router-dom';

const statusColors: Record<string, string> = {
  pending: 'orange',
  waiting_return: 'blue',
  reviewing: 'purple',
  completed: 'green',
  cancelled: 'default',
  rejected: 'red',
};

const AftersaleDetail: React.FC = () => {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const [loading, setLoading] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const [auditModal, setAuditModal] = useState(false);
  const [auditForm] = Form.useForm();

  const userStr = localStorage.getItem('user_info');
  const userInfo = userStr ? JSON.parse(userStr) : null;
  const isAdmin = userInfo?.is_staff || userInfo?.is_superuser;

  const fetchDetail = async () => {
    if (!id) return;
    setLoading(true);
    try {
      const res = await aftersaleApi.detail(parseInt(id));
      setDetail(res);
    } catch {
      message.error('获取售后详情失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchDetail(); }, [id]);

  const handleAudit = async (values: any) => {
    if (!id || !detail) return;
    try {
      await aftersaleApi.adminAudit(parseInt(id), values.action, values.reason);
      message.success('审核成功');
      setAuditModal(false);
      auditForm.resetFields();
      fetchDetail();
    } catch (err: any) {
      message.error(err.response?.data?.error || '审核失败');
    }
  };

  const handleConfirmReturn = async () => {
    if (!id) return;
    try {
      await aftersaleApi.confirmReturn(parseInt(id));
      message.success('退货已确认');
      fetchDetail();
    } catch (err: any) {
      message.error(err.response?.data?.error || '确认失败');
    }
  };

  if (!detail) return <Card loading={loading} />;

  return (
    <div>
      <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/aftersales')} style={{ marginBottom: 16 }}>
        返回列表
      </Button>

      <Card title="售后信息" style={{ marginBottom: 16 }}>
        <Descriptions column={2} bordered>
          <Descriptions.Item label="售后编号">{detail.id}</Descriptions.Item>
          <Descriptions.Item label="订单号">{detail.order.order_number}</Descriptions.Item>
          <Descriptions.Item label="申请人">{detail.user_name}</Descriptions.Item>
          <Descriptions.Item label="类型">
            <Tag color={detail.type === 'only_refund' ? 'blue' : 'orange'}>
              {detail.type_display}
            </Tag>
          </Descriptions.Item>
          <Descriptions.Item label="退款金额">
            <span style={{ color: '#ff4d4f', fontWeight: 600 }}>¥{detail.amount}</span>
          </Descriptions.Item>
          <Descriptions.Item label="状态">
            <Tag color={statusColors[detail.status] || 'default'}>{detail.status_display}</Tag>
          </Descriptions.Item>
          <Descriptions.Item label="申请原因" span={2}>{detail.reason}</Descriptions.Item>
          <Descriptions.Item label="申请时间">{detail.created_at}</Descriptions.Item>
          <Descriptions.Item label="更新时间">{detail.updated_at}</Descriptions.Item>
          {detail.handled_by && (
            <>
              <Descriptions.Item label="处理人">{detail.handled_by}</Descriptions.Item>
              <Descriptions.Item label="处理时间">{detail.handled_at}</Descriptions.Item>
            </>
          )}
        </Descriptions>
      </Card>

      <Card title="订单信息" style={{ marginBottom: 16 }}>
        <Descriptions column={2} bordered>
          <Descriptions.Item label="订单号">{detail.order.order_number}</Descriptions.Item>
          <Descriptions.Item label="订单状态">{detail.order.status}</Descriptions.Item>
          <Descriptions.Item label="实付金额">¥{detail.order.final_amount}</Descriptions.Item>
          <Descriptions.Item label="下单时间">{detail.order.created_at}</Descriptions.Item>
        </Descriptions>
      </Card>

      <Card title="状态历史">
        <Timeline
          items={detail.status_history.map((h: any) => ({
            color: statusColors[h.to_status] || 'gray',
            children: (
              <div>
                <div style={{ fontWeight: 500 }}>
                  {h.from_status} → {h.to_status}
                </div>
                <div style={{ color: '#999', fontSize: 12 }}>
                  操作人: {h.operator} | {h.created_at}
                </div>
                {h.reason && <div style={{ marginTop: 4 }}>备注: {h.reason}</div>}
              </div>
            ),
          }))}
        />
      </Card>

      {isAdmin && (
        <Card style={{ marginTop: 16 }}>
          <Space>
            {detail.status === 'pending' && (
              <>
                <Button type="primary" icon={<CheckCircleOutlined />} onClick={() => setAuditModal(true)}>
                  批准
                </Button>
                <Button danger icon={<CloseCircleOutlined />} onClick={() => {
                  auditForm.setFieldsValue({ action: 'reject' });
                  setAuditModal(true);
                }}>
                  拒绝
                </Button>
              </>
            )}
            {detail.status === 'waiting_return' && (
              <Button type="primary" onClick={handleConfirmReturn}>
                确认收货
              </Button>
            )}
          </Space>
        </Card>
      )}

      <Modal
        title="审核售后申请"
        open={auditModal}
        onCancel={() => { setAuditModal(false); auditForm.resetFields(); }}
        footer={null}
      >
        <Form form={auditForm} onFinish={handleAudit} layout="vertical" initialValues={{ action: 'approve' }}>
          <Form.Item name="action" label="操作" rules={[{ required: true }]}>
            <Select>
              <Select.Option value="approve">批准</Select.Option>
              <Select.Option value="reject">拒绝</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item name="reason" label="备注">
            <Input.TextArea rows={3} placeholder="请输入审核备注" />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit">提交</Button>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default AftersaleDetail;
