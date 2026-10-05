import React, { useState, useEffect } from 'react';
import {
  Table, Button, Modal, Form, Input, InputNumber, message, Tag, Select, Space,
  Drawer, Descriptions, DatePicker,
} from 'antd';
import { ReloadOutlined, EyeOutlined, MoneyCollectOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { payableApi, partnerApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const { Option } = Select;

const STATUS_META: Record<string, { label: string; color: string }> = {
  unpaid: { label: '未付款', color: 'error' },
  partial: { label: '部分付款', color: 'warning' },
  paid: { label: '已付清', color: 'success' },
};

const METHOD_OPTIONS = [
  { value: 'bank', label: '银行转账' },
  { value: 'cash', label: '现金' },
  { value: 'other', label: '其他' },
];

const PayableManagement: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const [filters, setFilters] = useState<{ status?: string; partner_id?: number; q?: string }>({});
  const [suppliers, setSuppliers] = useState<any[]>([]);

  const [detailVisible, setDetailVisible] = useState(false);
  const [detail, setDetail] = useState<any>(null);

  const [payVisible, setPayVisible] = useState(false);
  const [payTarget, setPayTarget] = useState<any>(null);
  const [payForm] = Form.useForm();

  const fetchData = async (p = 1, f = filters) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (f.status) params.status = f.status;
      if (f.partner_id) params.partner_id = f.partner_id;
      if (f.q) params.q = f.q;
      const res = await payableApi.list(params);
      setData(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载失败');
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchData(1);
    partnerApi.list({ type: 'supplier', is_active: 'true', page_size: 200 })
      .then((res) => setSuppliers(res.data?.results || []))
      .catch(() => { /* 下拉失败不阻塞 */ });
  }, []);

  const openDetail = async (record: any) => {
    setDetailVisible(true);
    try {
      const res = await payableApi.detail(record.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const openPay = (record: any) => {
    setPayTarget(record);
    payForm.resetFields();
    payForm.setFieldsValue({
      amount: Number(record.outstanding),
      method: 'bank',
      paid_at: dayjs(),
    });
    setPayVisible(true);
  };

  const handlePay = async () => {
    const values = await payForm.validateFields();
    try {
      await payableApi.pay(payTarget.id, {
        amount: values.amount,
        method: values.method,
        paid_at: values.paid_at ? values.paid_at.format('YYYY-MM-DD') : undefined,
        note: values.note || '',
      });
      message.success('付款已登记');
      setPayVisible(false);
      fetchData(page);
      if (detailVisible && detail?.id === payTarget.id) openDetail(payTarget);
    } catch (e: any) {
      message.error(e?.message || '付款失败');
    }
  };

  const columns = [
    { title: '应付单号', dataIndex: 'code', key: 'code', width: 170 },
    { title: '供应商', dataIndex: 'partner_name', key: 'partner_name' },
    { title: '采购单', dataIndex: 'purchase_code', key: 'purchase_code', render: (v: string) => v || '-' },
    { title: '应付金额', dataIndex: 'amount', key: 'amount', render: (v: string) => `¥${v}` },
    { title: '已付', dataIndex: 'paid_amount', key: 'paid_amount', render: (v: string) => `¥${v}` },
    { title: '未付', dataIndex: 'outstanding', key: 'outstanding', render: (v: string) => <b>¥{v}</b> },
    { title: '状态', dataIndex: 'status', key: 'status', render: (v: string, r: any) => {
      const meta = STATUS_META[v] || { label: r.status_display, color: 'default' };
      return <Tag color={meta.color}>{r.status_display || meta.label}</Tag>;
    }},
    { title: '到期日', dataIndex: 'due_date', key: 'due_date', render: (v: string) => v || '-' },
    {
      title: '操作', key: 'action', width: 180,
      render: (_: any, record: any) => (
        <Space>
          <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
          {record.status !== 'paid' && (
            <Permission required="finance:payable:pay">
              <Button type="link" size="small" icon={<MoneyCollectOutlined />} onClick={() => openPay(record)}>付款</Button>
            </Permission>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>应付管理</h2>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          style={{ width: 140 }}
          placeholder="状态"
          allowClear
          value={filters.status}
          onChange={(v) => setFilters({ ...filters, status: v })}
        >
          {Object.entries(STATUS_META).map(([k, m]) => <Option key={k} value={k}>{m.label}</Option>)}
        </Select>
        <Select
          style={{ width: 200 }}
          placeholder="供应商"
          allowClear
          showSearch
          optionFilterProp="children"
          value={filters.partner_id}
          onChange={(v) => setFilters({ ...filters, partner_id: v })}
        >
          {suppliers.map((s) => <Option key={s.id} value={s.id}>{s.name}</Option>)}
        </Select>
        <Input
          style={{ width: 200 }}
          placeholder="应付单号 / 供应商名称"
          value={filters.q}
          onChange={(e) => setFilters({ ...filters, q: e.target.value })}
          onPressEnter={() => fetchData(1)}
        />
        <Button type="primary" onClick={() => fetchData(1)}>查询</Button>
        <Button icon={<ReloadOutlined />} onClick={() => { setFilters({}); fetchData(1, {}); }}>重置</Button>
      </Space>

      <Table
        columns={columns}
        dataSource={data}
        rowKey="id"
        loading={loading}
        pagination={{ current: page, pageSize: 20, total: count, onChange: (p) => fetchData(p) }}
      />

      <Drawer
        title={detail ? `应付单 ${detail.code}` : '应付单详情'}
        open={detailVisible}
        onClose={() => setDetailVisible(false)}
        width={720}
      >
        {detail && (
          <>
            <Descriptions column={2} bordered size="small">
              <Descriptions.Item label="单号">{detail.code}</Descriptions.Item>
              <Descriptions.Item label="状态">{detail.status_display}</Descriptions.Item>
              <Descriptions.Item label="供应商">{detail.partner_name}</Descriptions.Item>
              <Descriptions.Item label="采购单">{detail.purchase_code || '-'}</Descriptions.Item>
              <Descriptions.Item label="应付金额">¥{detail.amount}</Descriptions.Item>
              <Descriptions.Item label="已付 / 未付">¥{detail.paid_amount} / ¥{detail.outstanding}</Descriptions.Item>
              <Descriptions.Item label="到期日">{detail.due_date || '-'}</Descriptions.Item>
              <Descriptions.Item label="创建时间">{dayjs(detail.created_at).format('YYYY-MM-DD HH:mm')}</Descriptions.Item>
              <Descriptions.Item label="备注" span={2}>{detail.note || '-'}</Descriptions.Item>
            </Descriptions>

            <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>付款流水</div>
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={detail.payments || []}
              columns={[
                { title: '金额', dataIndex: 'amount', key: 'amount', render: (v: string) => `¥${v}` },
                { title: '方式', dataIndex: 'method_display', key: 'method_display' },
                { title: '付款日期', dataIndex: 'paid_at', key: 'paid_at' },
                { title: '经办人', dataIndex: 'operator_name', key: 'operator_name', render: (v: string) => v || '-' },
                { title: '备注', dataIndex: 'note', key: 'note', render: (v: string) => v || '-' },
              ]}
            />

            {detail.status !== 'paid' && (
              <Permission required="finance:payable:pay">
                <Button
                  type="primary"
                  style={{ marginTop: 16 }}
                  icon={<MoneyCollectOutlined />}
                  onClick={() => openPay(detail)}
                >
                  付款登记
                </Button>
              </Permission>
            )}
          </>
        )}
      </Drawer>

      <Modal
        title={`付款登记 ${payTarget?.code || ''}`}
        open={payVisible}
        onOk={handlePay}
        onCancel={() => setPayVisible(false)}
        okText="确认付款"
      >
        {payTarget && (
          <div style={{ color: '#666', marginBottom: 12 }}>
            未付金额：¥{payTarget.outstanding}
          </div>
        )}
        <Form form={payForm} layout="vertical">
          <Form.Item name="amount" label="付款金额" rules={[{ required: true, message: '请输入付款金额' }]}>
            <InputNumber min={0.01} precision={2} max={payTarget ? Number(payTarget.outstanding) : undefined} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="method" label="付款方式" initialValue="bank">
            <Select>
              {METHOD_OPTIONS.map((m) => <Option key={m.value} value={m.value}>{m.label}</Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="paid_at" label="付款日期">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default PayableManagement;
