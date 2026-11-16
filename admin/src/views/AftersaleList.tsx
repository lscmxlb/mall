import React, { useState, useEffect } from 'react';
import { Table, Button, Tag, Space, message, Select, Modal, Form, Input, Popconfirm } from 'antd';
import { EyeOutlined, StopOutlined, ReloadOutlined } from '@ant-design/icons';
import { aftersaleApi } from '../services/api';
import { useNavigate } from 'react-router-dom';
import type { ColumnsType } from 'antd/es/table';

interface AftersaleItem {
  id: number;
  order_id: number;
  order_number: string;
  user: string;
  user_name: string;
  type: string;
  type_display: string;
  amount: string;
  reason: string;
  status: string;
  status_display: string;
  created_at: string;
}

const statusColors: Record<string, string> = {
  pending: 'orange',
  waiting_return: 'blue',
  reviewing: 'purple',
  completed: 'green',
  cancelled: 'default',
  rejected: 'red',
};

const AftersaleList: React.FC = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<AftersaleItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [auditModal, setAuditModal] = useState(false);
  const [currentRecord, setCurrentRecord] = useState<AftersaleItem | null>(null);
  const [auditForm] = Form.useForm();

  const userStr = localStorage.getItem('user_info');
  const userInfo = userStr ? JSON.parse(userStr) : null;
  const isAdmin = userInfo?.is_staff || userInfo?.is_superuser;

  const fetchData = async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page, page_size: 20, ...filters };
      const res: any = await aftersaleApi.list(params);
      setData(res.data?.results || []);
      setTotal(res.data?.count || 0);
    } catch {
      message.error('获取售后列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, [page, filters]);

  const handleAudit = async (values: any) => {
    if (!currentRecord) return;
    try {
      await aftersaleApi.adminAudit(currentRecord.id, values.action, values.reason);
      message.success('审核成功');
      setAuditModal(false);
      auditForm.resetFields();
      fetchData();
    } catch (err: any) {
      message.error(err.response?.data?.error || '审核失败');
    }
  };

  const handleCancel = async (id: number) => {
    try {
      await aftersaleApi.cancel(id);
      message.success('已取消');
      fetchData();
    } catch {
      message.error('取消失败');
    }
  };

  const columns: ColumnsType<AftersaleItem> = [
    { title: '售后编号', dataIndex: 'id', key: 'id', width: 100 },
    { title: '订单号', dataIndex: 'order_number', key: 'order_number', width: 180 },
    { title: '申请人', dataIndex: 'user_name', key: 'user_name', width: 100 },
    {
      title: '类型',
      dataIndex: 'type_display',
      key: 'type_display',
      width: 100,
      render: (text: string, record: AftersaleItem) => (
        <Tag color={record.type === 'only_refund' ? 'blue' : 'orange'}>{text}</Tag>
      ),
    },
    {
      title: '退款金额',
      dataIndex: 'amount',
      key: 'amount',
      width: 120,
      render: (val: string) => <span style={{ color: '#ff4d4f' }}>¥{val}</span>,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 100,
      render: (val: string, record: AftersaleItem) => (
        <Tag color={statusColors[val] || 'default'}>{record.status_display}</Tag>
      ),
    },
    { title: '申请时间', dataIndex: 'created_at', key: 'created_at', width: 180 },
    {
      title: '操作',
      key: 'action',
      width: 200,
      render: (_, record: AftersaleItem) => (
        <Space>
          <Button size="small" icon={<EyeOutlined />} onClick={() => navigate(`/aftersales/${record.id}`)}>
            查看
          </Button>
          {record.status === 'pending' && (
            <Popconfirm title="确认取消?" onConfirm={() => handleCancel(record.id)}>
              <Button size="small" danger icon={<StopOutlined />}>取消</Button>
            </Popconfirm>
          )}
          {isAdmin && record.status === 'pending' && (
            <Button size="small" type="primary" icon={<ReloadOutlined />} onClick={() => {
              setCurrentRecord(record);
              setAuditModal(true);
            }}>
              审核
            </Button>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <h2 style={{ margin: '0 0 12px 0' }}>售后管理</h2>
        <Space wrap>
          <Select
            placeholder="状态筛选"
            allowClear
            style={{ width: 140 }}
            options={[
              { label: '待审核', value: 'pending' },
              { label: '待退货', value: 'waiting_return' },
              { label: '已完成', value: 'completed' },
              { label: '已拒绝', value: 'rejected' },
              { label: '已取消', value: 'cancelled' },
            ]}
            onChange={(v) => setFilters((f) => ({ ...f, status: v }))}
          />
          <Select
            placeholder="类型筛选"
            allowClear
            style={{ width: 140 }}
            options={[
              { label: '仅退款', value: 'only_refund' },
              { label: '退货退款', value: 'return_refund' },
            ]}
            onChange={(v) => setFilters((f) => ({ ...f, type: v }))}
          />
          <Input.Search
            placeholder="搜索订单号/原因"
            style={{ width: 200 }}
            onSearch={(v) => setFilters((f) => ({ ...f, search: v }))}
          />
        </Space>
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
        title="审核售后申请"
        open={auditModal}
        onCancel={() => { setAuditModal(false); auditForm.resetFields(); }}
        footer={null}
      >
        {currentRecord && (
          <>
            <p>订单号: {currentRecord.order_number}</p>
            <p>类型: {currentRecord.type_display} | 金额: ¥{currentRecord.amount}</p>
            <p>原因: {currentRecord.reason}</p>
            <Form form={auditForm} onFinish={handleAudit} layout="vertical">
              <Form.Item name="action" label="操作" rules={[{ required: true, message: '请选择操作' }]}>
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
          </>
        )}
      </Modal>
    </div>
  );
};

export default AftersaleList;
