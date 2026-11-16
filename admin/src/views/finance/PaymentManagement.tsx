import React, { useEffect, useState } from 'react';
import {
  Table, Button, Drawer, Descriptions, Input, InputNumber, Select, Space, Tag, Modal, Form,
  DatePicker, Popconfirm, message,
} from 'antd';
import { EyeOutlined, PlusOutlined, ReloadOutlined, RollbackOutlined, SwapOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { partnerApi, paymentApi, receivableApi, payableApi, bankAccountApi, fundApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const { Option } = Select;

const STATUS_META: Record<string, { label: string; color: string }> = {
  DR: { label: '草稿', color: 'default' },
  CO: { label: '已完成', color: 'success' },
  RE: { label: '已冲销', color: 'error' },
};

const POSTED_META: Record<string, string> = {
  Y: '已过账',
  N: '未过账',
  e: '过账失败',
};

const PaymentManagement: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const [filters, setFilters] = useState<{ direction?: string; partner_id?: number; doc_status?: string }>({});
  const [partners, setPartners] = useState<any[]>([]);
  const [bankAccounts, setBankAccounts] = useState<any[]>([]);
  const [funds, setFunds] = useState<any[]>([]);

  const [detailVisible, setDetailVisible] = useState(false);
  const [detail, setDetail] = useState<any>(null);

  const [createVisible, setCreateVisible] = useState(false);
  const [createForm] = Form.useForm();
  const [targets, setTargets] = useState<any[]>([]);

  const [allocateVisible, setAllocateVisible] = useState(false);
  const [allocateTarget, setAllocateTarget] = useState<any>(null);
  const [allocateForm] = Form.useForm();
  const [allocateOptions, setAllocateOptions] = useState<any[]>([]);

  const fetchData = async (p = 1, f = filters) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (f.direction) params.direction = f.direction;
      if (f.partner_id) params.partner_id = f.partner_id;
      if (f.doc_status) params.doc_status = f.doc_status;
      const res = await paymentApi.list(params);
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
      .then((res) => setPartners(res.data?.results || []))
      .catch(() => { /* 下拉失败不阻塞 */ });
    bankAccountApi.list({ is_active: 'true', page_size: 200 })
      .then((res) => setBankAccounts(res.data?.results || []))
      .catch(() => { /* 下拉失败不阻塞 */ });
    fundApi.list({ status: 'active', page_size: 200 })
      .then((res) => setFunds(res.data?.results || []))
      .catch(() => { /* 无基金权限时不阻塞 */ });
  }, []);

  const loadTargets = async (direction?: string, partnerId?: number) => {
    if (!direction || !partnerId) {
      setTargets([]);
      return;
    }
    try {
      if (direction === 'receive') {
        const res = await receivableApi.list({ partner_id: partnerId, page_size: 100 });
        setTargets((res.data?.results || []).filter((r: any) => r.status !== 'paid'));
      } else {
        const res = await payableApi.list({ partner_id: partnerId, page_size: 100 });
        setTargets((res.data?.results || []).filter((r: any) => r.status !== 'paid'));
      }
    } catch {
      setTargets([]);
    }
  };

  const openCreate = () => {
    createForm.resetFields();
    createForm.setFieldsValue({ direction: 'receive', method: 'bank', doc_date: dayjs() });
    setTargets([]);
    setCreateVisible(true);
  };

  const handleCreate = async () => {
    const values = await createForm.validateFields();
    const allocations = values.target
      ? [{ [values.direction === 'receive' ? 'receivable' : 'payable']: values.target, amount: values.amount }]
      : [];
    try {
      const res = await paymentApi.create({
        direction: values.direction,
        partner: values.partner,
        amount: values.amount,
        method: values.method,
        bank_account: values.bank_account ?? null,
        fund: values.fund ?? null,
        doc_date: values.doc_date ? values.doc_date.format('YYYY-MM-DD') : undefined,
        note: values.note || '',
        allocations,
      });
      if (res.data?.posted === 'e') {
        message.warning(`已登记，但过账失败：${res.data?.posting_note || '请稍后补偿'}`);
      } else {
        message.success('收付款已登记');
      }
      setCreateVisible(false);
      fetchData(page);
    } catch (e: any) {
      message.error(e?.message || '登记失败');
    }
  };

  const openDetail = async (record: any) => {
    setDetailVisible(true);
    try {
      const res = await paymentApi.detail(record.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const openAllocate = async (record: any) => {
    setAllocateTarget(record);
    allocateForm.resetFields();
    allocateForm.setFieldsValue({ amount: Number(record.unallocated_amount) });
    try {
      if (record.direction === 'receive') {
        const res = await receivableApi.list({ partner_id: record.partner, page_size: 100 });
        setAllocateOptions((res.data?.results || []).filter((r: any) => r.status !== 'paid'));
      } else {
        const res = await payableApi.list({ partner_id: record.partner, page_size: 100 });
        setAllocateOptions((res.data?.results || []).filter((r: any) => r.status !== 'paid'));
      }
    } catch {
      setAllocateOptions([]);
    }
    setAllocateVisible(true);
  };

  const handleAllocate = async () => {
    const values = await allocateForm.validateFields();
    try {
      await paymentApi.allocate(allocateTarget.id, {
        allocations: [{
          [allocateTarget.direction === 'receive' ? 'receivable' : 'payable']: values.target,
          amount: values.amount,
        }],
      });
      message.success('核销完成');
      setAllocateVisible(false);
      fetchData(page);
      if (detailVisible && detail?.id === allocateTarget.id) openDetail(allocateTarget);
    } catch (e: any) {
      message.error(e?.message || '核销失败');
    }
  };

  const handleReverse = async (record: any) => {
    try {
      await paymentApi.reverse(record.id);
      message.success('已冲销');
      fetchData(page);
    } catch (e: any) {
      message.error(e?.message || '冲销失败');
    }
  };

  const columns = [
    { title: '单号', dataIndex: 'doc_no', key: 'doc_no', width: 170 },
    {
      title: '方向', dataIndex: 'direction', key: 'direction', width: 80,
      render: (v: string, r: any) => <Tag color={v === 'receive' ? 'green' : 'blue'}>{r.direction_display}</Tag>,
    },
    { title: '往来单位', dataIndex: 'partner_name', key: 'partner_name' },
    { title: '日期', dataIndex: 'doc_date', key: 'doc_date', width: 110 },
    { title: '金额', dataIndex: 'amount', key: 'amount', render: (v: string) => `¥${v}` },
    { title: '已核销', dataIndex: 'allocated_amount', key: 'allocated_amount', render: (v: string) => `¥${v}` },
    {
      title: '状态', dataIndex: 'doc_status', key: 'doc_status',
      render: (v: string, r: any) => (
        <>
          <Tag color={(STATUS_META[v] || {}).color || 'default'}>{r.status_display || v}</Tag>
          <Tag color={r.posted === 'Y' ? 'success' : 'warning'}>{POSTED_META[r.posted] || r.posted}</Tag>
        </>
      ),
    },
    {
      title: '操作', key: 'action', width: 240,
      render: (_: any, record: any) => (
        <Space>
          <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
          {record.doc_status === 'CO' && Number(record.unallocated_amount) > 0 && (
            <Permission required="finance:payment:allocate">
              <Button type="link" size="small" icon={<SwapOutlined />} onClick={() => openAllocate(record)}>核销</Button>
            </Permission>
          )}
          {record.doc_status === 'CO' && (
            <Permission required="finance:payment:reverse">
              <Popconfirm title="确认冲销该收付款？" onConfirm={() => handleReverse(record)}>
                <Button type="link" size="small" danger icon={<RollbackOutlined />}>冲销</Button>
              </Popconfirm>
            </Permission>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>收付款</h2>
        <Permission required="finance:payment:create">
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>登记收付款</Button>
        </Permission>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          style={{ width: 130 }}
          placeholder="方向"
          allowClear
          value={filters.direction}
          onChange={(v) => setFilters({ ...filters, direction: v })}
        >
          <Option value="receive">收款</Option>
          <Option value="pay">付款</Option>
        </Select>
        <Select
          style={{ width: 200 }}
          placeholder="往来单位"
          allowClear
          showSearch
          optionFilterProp="children"
          value={filters.partner_id}
          onChange={(v) => setFilters({ ...filters, partner_id: v })}
        >
          {partners.map((s) => <Option key={s.id} value={s.id}>{s.name}</Option>)}
        </Select>
        <Select
          style={{ width: 140 }}
          placeholder="单据状态"
          allowClear
          value={filters.doc_status}
          onChange={(v) => setFilters({ ...filters, doc_status: v })}
        >
          {Object.entries(STATUS_META).map(([k, m]) => <Option key={k} value={k}>{m.label}</Option>)}
        </Select>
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
        title={detail ? `收付款 ${detail.doc_no}` : '收付款详情'}
        open={detailVisible}
        onClose={() => setDetailVisible(false)}
        width={720}
      >
        {detail && (
          <>
            <Descriptions column={2} bordered size="small">
              <Descriptions.Item label="单号">{detail.doc_no}</Descriptions.Item>
              <Descriptions.Item label="方向">{detail.direction_display}</Descriptions.Item>
              <Descriptions.Item label="往来单位">{detail.partner_name}</Descriptions.Item>
              <Descriptions.Item label="日期">{detail.doc_date}</Descriptions.Item>
              <Descriptions.Item label="金额">¥{detail.amount}</Descriptions.Item>
              <Descriptions.Item label="结算方式">{detail.method_display}</Descriptions.Item>
              <Descriptions.Item label="银行账户">{detail.bank_account_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="专款基金">{detail.fund_code || '-'}</Descriptions.Item>
              <Descriptions.Item label="已核销 / 未核销">¥{detail.allocated_amount} / ¥{detail.unallocated_amount}</Descriptions.Item>
              <Descriptions.Item label="状态">
                {detail.status_display}（{POSTED_META[detail.posted] || detail.posted}）
              </Descriptions.Item>
              <Descriptions.Item label="外部流水号" span={2}>{detail.reference || '-'}</Descriptions.Item>
              <Descriptions.Item label="备注" span={2}>{detail.note || '-'}</Descriptions.Item>
              {detail.posting_note && (
                <Descriptions.Item label="过账备注" span={2}>{detail.posting_note}</Descriptions.Item>
              )}
            </Descriptions>

            <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>核销明细</div>
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={detail.allocations || []}
              columns={[
                {
                  title: '核销对象', key: 'target',
                  render: (_: any, r: any) => r.receivable_code || r.payable_code || '-',
                },
                { title: '核销金额', dataIndex: 'amount', key: 'amount', render: (v: string) => `¥${v}` },
                { title: '折扣', dataIndex: 'discount_amount', key: 'discount_amount', render: (v: string) => `¥${v}` },
              ]}
            />
          </>
        )}
      </Drawer>

      <Modal
        title="登记收付款"
        open={createVisible}
        onOk={handleCreate}
        onCancel={() => setCreateVisible(false)}
        okText="登记并过账"
        width={560}
      >
        <Form
          form={createForm}
          layout="vertical"
          onValuesChange={(changed) => {
            if ('direction' in changed || 'partner' in changed) {
              const values = createForm.getFieldsValue();
              createForm.setFieldsValue({ target: undefined });
              loadTargets(values.direction, values.partner);
            }
          }}
        >
          <Form.Item name="direction" label="方向" rules={[{ required: true }]}>
            <Select>
              <Option value="receive">收款</Option>
              <Option value="pay">付款</Option>
            </Select>
          </Form.Item>
          <Form.Item name="partner" label="往来单位" rules={[{ required: true, message: '请选择往来单位' }]}>
            <Select showSearch optionFilterProp="children">
              {partners.map((p) => <Option key={p.id} value={p.id}>{p.name}</Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="amount" label="金额" rules={[{ required: true, message: '请输入金额' }]}>
            <InputNumber min={0.01} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="method" label="结算方式" initialValue="bank">
            <Select>
              <Option value="bank">银行转账</Option>
              <Option value="cash">现金</Option>
              <Option value="other">其他</Option>
            </Select>
          </Form.Item>
          <Form.Item
            noStyle
            shouldUpdate={(prev, cur) => prev.method !== cur.method}
          >
            {({ getFieldValue }) => getFieldValue('method') === 'bank' && (
              <Form.Item name="bank_account" label="银行账户（用于对账）">
                <Select allowClear showSearch optionFilterProp="children" placeholder="选择收付款对应的银行账户">
                  {bankAccounts.map((a) => (
                    <Option key={a.id} value={a.id}>
                      {a.name}{a.account_no ? `（${a.account_no}）` : ''}
                    </Option>
                  ))}
                </Select>
              </Form.Item>
            )}
          </Form.Item>
          <Form.Item name="doc_date" label="业务日期">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item
            noStyle
            shouldUpdate={(prev, cur) => prev.direction !== cur.direction}
          >
            {({ getFieldValue }) => getFieldValue('direction') === 'pay' && funds.length > 0 && (
              <Form.Item name="fund" label="专款基金（可选）" extra="占用基金余额受币种、期间、往来单位与组织限制">
                <Select allowClear showSearch optionFilterProp="children" placeholder="选择专款基金">
                  {funds.map((fund) => (
                    <Option key={fund.id} value={fund.id}>
                      {fund.code} {fund.name}（余额 {fund.remaining}）
                    </Option>
                  ))}
                </Select>
              </Form.Item>
            )}
          </Form.Item>
          <Form.Item name="target" label="核销单据（留空即预收/预付）">
            <Select allowClear placeholder="选择尚未结清的应收/应付单">
              {targets.map((t) => (
                <Option key={t.id} value={t.id}>{t.code}（未结 ¥{t.outstanding}）</Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`后续核销 ${allocateTarget?.doc_no || ''}`}
        open={allocateVisible}
        onOk={handleAllocate}
        onCancel={() => setAllocateVisible(false)}
        okText="确认核销"
      >
        {allocateTarget && (
          <div style={{ color: '#666', marginBottom: 12 }}>
            未核销金额：¥{allocateTarget.unallocated_amount}
          </div>
        )}
        <Form form={allocateForm} layout="vertical">
          <Form.Item name="target" label="核销单据" rules={[{ required: true, message: '请选择单据' }]}>
            <Select showSearch optionFilterProp="children">
              {allocateOptions.map((t) => (
                <Option key={t.id} value={t.id}>{t.code}（未结 ¥{t.outstanding}）</Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="amount" label="核销金额" rules={[{ required: true, message: '请输入金额' }]}>
            <InputNumber min={0.01} precision={2} style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default PaymentManagement;
