import React, { useEffect, useState } from 'react';
import {
  Table, Button, Drawer, Descriptions, Input, InputNumber, Select, Space, Tag, Modal, Form,
  DatePicker, message,
} from 'antd';
import { EyeOutlined, MoneyCollectOutlined, ReloadOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { partnerApi, paymentApi, receivableApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const { Option } = Select;

const STATUS_META: Record<string, { label: string; color: string }> = {
  unpaid: { label: '未收款', color: 'error' },
  partial: { label: '部分收款', color: 'warning' },
  paid: { label: '已收清', color: 'success' },
};

const ReceivableManagement: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const [filters, setFilters] = useState<{ status?: string; partner_id?: number; q?: string }>({});
  const [customers, setCustomers] = useState<any[]>([]);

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
      const res = await receivableApi.list(params);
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
    partnerApi.list({ is_active: 'true', page_size: 200 })
      .then((res) => setCustomers(res.data?.results || []))
      .catch(() => { /* 下拉失败不阻塞 */ });
  }, []);

  const openDetail = async (record: any) => {
    setDetailVisible(true);
    try {
      const res = await receivableApi.detail(record.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const openReceive = (record: any) => {
    setPayTarget(record);
    payForm.resetFields();
    payForm.setFieldsValue({
      amount: Number(record.outstanding),
      method: 'bank',
      doc_date: dayjs(),
    });
    setPayVisible(true);
  };

  const handleReceive = async () => {
    const values = await payForm.validateFields();
    try {
      await paymentApi.create({
        direction: 'receive',
        partner: payTarget.partner,
        amount: values.amount,
        method: values.method,
        doc_date: values.doc_date ? values.doc_date.format('YYYY-MM-DD') : undefined,
        note: values.note || '',
        allocations: [{ receivable: payTarget.id, amount: values.amount }],
      });
      message.success('收款已登记');
      setPayVisible(false);
      fetchData(page);
      if (detailVisible && detail?.id === payTarget.id) openDetail(payTarget);
    } catch (e: any) {
      message.error(e?.message || '收款失败');
    }
  };

  const columns = [
    { title: '应收单号', dataIndex: 'code', key: 'code', width: 170 },
    { title: '客户', dataIndex: 'partner_name', key: 'partner_name' },
    { title: '销售发票', dataIndex: 'invoice_no', key: 'invoice_no', render: (v: string) => v || '-' },
    { title: '应收金额', dataIndex: 'amount', key: 'amount', render: (v: string) => `¥${v}` },
    { title: '已收', dataIndex: 'received_amount', key: 'received_amount', render: (v: string) => `¥${v}` },
    { title: '未收', dataIndex: 'outstanding', key: 'outstanding', render: (v: string) => <b>¥{v}</b> },
    { title: '状态', dataIndex: 'status', key: 'status', render: (v: string, r: any) => (
      <Tag color={(STATUS_META[v] || {}).color || 'default'}>{r.status_display || v}</Tag>
    )},
    { title: '到期日', dataIndex: 'due_date', key: 'due_date', render: (v: string) => v || '-' },
    {
      title: '操作', key: 'action', width: 180,
      render: (_: any, record: any) => (
        <Space>
          <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
          {record.status !== 'paid' && (
            <Permission required="finance:payment:create">
              <Button type="link" size="small" icon={<MoneyCollectOutlined />} onClick={() => openReceive(record)}>收款</Button>
            </Permission>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>应收账款</h2>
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
          placeholder="客户"
          allowClear
          showSearch
          optionFilterProp="children"
          value={filters.partner_id}
          onChange={(v) => setFilters({ ...filters, partner_id: v })}
        >
          {customers.map((s) => <Option key={s.id} value={s.id}>{s.name}</Option>)}
        </Select>
        <Input
          style={{ width: 200 }}
          placeholder="应收单号 / 客户名称"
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
        title={detail ? `应收单 ${detail.code}` : '应收单详情'}
        open={detailVisible}
        onClose={() => setDetailVisible(false)}
        width={720}
      >
        {detail && (
          <>
            <Descriptions column={2} bordered size="small">
              <Descriptions.Item label="单号">{detail.code}</Descriptions.Item>
              <Descriptions.Item label="状态">{detail.status_display}</Descriptions.Item>
              <Descriptions.Item label="客户">{detail.partner_name}</Descriptions.Item>
              <Descriptions.Item label="销售发票">{detail.invoice_no || '-'}</Descriptions.Item>
              <Descriptions.Item label="应收金额">¥{detail.amount}</Descriptions.Item>
              <Descriptions.Item label="已收 / 未收">¥{detail.received_amount} / ¥{detail.outstanding}</Descriptions.Item>
              <Descriptions.Item label="到期日">{detail.due_date || '-'}</Descriptions.Item>
              <Descriptions.Item label="创建时间">{dayjs(detail.created_at).format('YYYY-MM-DD HH:mm')}</Descriptions.Item>
              <Descriptions.Item label="备注" span={2}>{detail.note || '-'}</Descriptions.Item>
            </Descriptions>

            <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>收款流水</div>
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={detail.receipts || []}
              columns={[
                { title: '单号', dataIndex: 'payment_doc_no', key: 'payment_doc_no' },
                { title: '金额', dataIndex: 'amount', key: 'amount', render: (v: string) => `¥${v}` },
                { title: '方式', dataIndex: 'method_display', key: 'method_display' },
                { title: '收款日期', dataIndex: 'paid_at', key: 'paid_at' },
                { title: '经办人', dataIndex: 'operator_name', key: 'operator_name', render: (v: string) => v || '-' },
              ]}
            />

            {detail.status !== 'paid' && (
              <Permission required="finance:payment:create">
                <Button
                  type="primary"
                  style={{ marginTop: 16 }}
                  icon={<MoneyCollectOutlined />}
                  onClick={() => openReceive(detail)}
                >
                  收款登记
                </Button>
              </Permission>
            )}
          </>
        )}
      </Drawer>

      <Modal
        title={`收款登记 ${payTarget?.code || ''}`}
        open={payVisible}
        onOk={handleReceive}
        onCancel={() => setPayVisible(false)}
        okText="确认收款"
      >
        {payTarget && (
          <div style={{ color: '#666', marginBottom: 12 }}>未收金额：¥{payTarget.outstanding}</div>
        )}
        <Form form={payForm} layout="vertical">
          <Form.Item name="amount" label="收款金额" rules={[{ required: true, message: '请输入收款金额' }]}>
            <InputNumber
              min={0.01}
              precision={2}
              max={payTarget ? Number(payTarget.outstanding) : undefined}
              style={{ width: '100%' }}
            />
          </Form.Item>
          <Form.Item name="method" label="收款方式" initialValue="bank">
            <Select>
              <Option value="bank">银行转账</Option>
              <Option value="cash">现金</Option>
              <Option value="other">其他</Option>
            </Select>
          </Form.Item>
          <Form.Item name="doc_date" label="收款日期">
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

export default ReceivableManagement;
