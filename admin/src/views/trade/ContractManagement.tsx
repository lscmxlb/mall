import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, DatePicker, Descriptions, Divider, Drawer, Form, Input, InputNumber, Modal,
  Popconfirm, Select, Space, Table, Tabs, Tag, message,
} from 'antd';
import {
  CheckCircleOutlined, CloseCircleOutlined, DeleteOutlined, EditOutlined, EyeOutlined,
  LockOutlined, PlusOutlined, ReloadOutlined, RocketOutlined, SendOutlined, StopOutlined,
} from '@ant-design/icons';
import dayjs, { Dayjs } from 'dayjs';
import Permission from '../../components/auth/Permission';
import {
  CurrencySelect, PartnerSelect, UserSelect, money,
} from '../../components/m3/common';
import { tradeApi } from '../../services/tradeApi';

const STATUS: Record<string, { label: string; color: string }> = {
  draft: { label: '草稿', color: 'default' },
  pending_approval: { label: '审批中', color: 'processing' },
  active: { label: '已生效', color: 'green' },
  executing: { label: '执行中', color: 'blue' },
  completed: { label: '已完成', color: 'cyan' },
  closed: { label: '已关闭', color: 'default' },
  terminated: { label: '已终止', color: 'red' },
};

const NODE_STATUS: Record<string, { label: string; color: string }> = {
  pending: { label: '待收', color: 'orange' },
  paid: { label: '已收', color: 'green' },
  waived: { label: '已免除', color: 'default' },
};

const DEPOSIT_STATUS: Record<string, { label: string; color: string }> = {
  pending: { label: '待收付', color: 'orange' },
  received: { label: '已收付', color: 'green' },
  applied: { label: '已转货款', color: 'blue' },
  refunded: { label: '已退还', color: 'purple' },
  waived: { label: '已免除', color: 'default' },
};

const fmt = (value?: Dayjs | null) => (value ? value.format('YYYY-MM-DD') : null);
const day = (value?: string | null) => (value ? dayjs(value) : undefined);

const ContractManagement: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [keyword, setKeyword] = useState('');
  const [meta, setMeta] = useState<any>({});

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [prices, setPrices] = useState<any>(null);

  const [nodeOpen, setNodeOpen] = useState(false);
  const [nodeForm] = Form.useForm();
  const [depositOpen, setDepositOpen] = useState(false);
  const [depositForm] = Form.useForm();
  const [lockOpen, setLockOpen] = useState(false);
  const [lockForm] = Form.useForm();

  const skuOptions = useMemo(
    () => (meta.skus || []).map((s: any) => ({
      label: `${s.code} ${s.name}`, value: s.id,
    })),
    [meta],
  );
  const uomOptions = useMemo(
    () => (meta.uoms || []).map((u: any) => ({
      label: `${u.symbol} ${u.name}`, value: u.id,
    })),
    [meta],
  );
  const indexOptions = useMemo(
    () => (meta.indexes || []).map((i: any) => ({
      label: `${i.code} ${i.name}`, value: i.id,
    })),
    [meta],
  );

  const loadMeta = async () => {
    try {
      const res = await tradeApi.meta();
      setMeta(res.data || {});
    } catch (e: any) {
      message.error(e?.message || '加载基础资料失败');
    }
  };

  const load = async (p = 1, f = filters, q = keyword) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await tradeApi.contracts(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载合同失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMeta();
    load(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({
      contract_type: 'spot',
      sign_date: dayjs(),
      pricing_mode: 'fixed',
      tolerance_pct: 0,
      premium: 0,
      deposit_required: false,
      delivery_mode: 'road',
      freight_bearer: 'buyer',
      lines: [{ qty: 1, fixed_price: 0 }],
    });
    setModalOpen(true);
  };

  const openEdit = async (record: any) => {
    try {
      const res = await tradeApi.contract(record.id);
      const data = res.data;
      setEditing(data);
      form.resetFields();
      form.setFieldsValue({
        ...data,
        sign_date: day(data.sign_date),
        valid_from: day(data.valid_from),
        valid_to: day(data.valid_to),
        price_index_id: data.price_index || undefined,
        payment_term_id: data.payment_term || undefined,
        owner_id: data.owner || undefined,
        lines: (data.lines || []).map((line: any) => ({
          ...line,
          sku_id: line.sku,
          uom_id: line.uom,
          price_index_id: line.price_index || undefined,
        })),
      });
      setModalOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载合同失败');
    }
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    const payload: Record<string, any> = {
      partner_id: values.partner_id,
      contract_type: values.contract_type,
      sign_date: fmt(values.sign_date),
      valid_from: fmt(values.valid_from),
      valid_to: fmt(values.valid_to),
      currency_id: values.currency_id,
      uom_id: values.uom_id,
      total_qty: values.total_qty ?? 0,
      tolerance_pct: values.tolerance_pct ?? 0,
      min_order_qty: values.min_order_qty ?? 0,
      order_multiple: values.order_multiple ?? 0,
      pricing_mode: values.pricing_mode,
      price_index_id: values.price_index_id ?? null,
      premium: values.premium ?? 0,
      payment_term_id: values.payment_term_id ?? null,
      deposit_required: !!values.deposit_required,
      deposit_amount: values.deposit_amount ?? 0,
      delivery_mode: values.delivery_mode,
      freight_bearer: values.freight_bearer,
      load_place: values.load_place || '',
      unload_place: values.unload_place || '',
      quality_standard: values.quality_standard || '',
      owner_id: values.owner_id ?? null,
      conversion_rate: values.conversion_rate ?? 1,
      note: values.note || '',
      lines: (values.lines || []).map((line: any) => ({
        sku_id: line.sku_id,
        uom_id: line.uom_id,
        qty: line.qty,
        pricing_mode: line.pricing_mode || '',
        price_index_id: line.price_index_id ?? null,
        premium: line.premium ?? 0,
        fixed_price: line.fixed_price ?? 0,
        quality_standard: line.quality_standard || '',
        delivery_period: line.delivery_period || '',
        tolerance_pct: line.tolerance_pct ?? null,
        min_order_qty: line.min_order_qty ?? null,
        order_multiple: line.order_multiple ?? null,
      })),
    };
    try {
      if (editing) {
        await tradeApi.updateContract(editing.id, payload);
        message.success('合同已更新');
      } else {
        await tradeApi.createContract(payload);
        message.success('合同已创建');
      }
      setModalOpen(false);
      load(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const openDetail = async (record: any) => {
    setDetailOpen(true);
    setDetailLoading(true);
    setPrices(null);
    try {
      const res = await tradeApi.contract(record.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    } finally {
      setDetailLoading(false);
    }
  };

  const refreshDetail = async () => {
    if (!detail) return;
    const res = await tradeApi.contract(detail.id);
    setDetail(res.data);
  };

  const runAction = async (action: string, label: string) => {
    if (!detail) return;
    try {
      const res = await tradeApi.contractAction(detail.id, action);
      setDetail(res.data);
      message.success(`${label}成功`);
      load(page);
    } catch (e: any) {
      message.error(e?.message || `${label}失败`);
    }
  };

  const removeContract = async (record: any) => {
    try {
      await tradeApi.deleteContract(record.id);
      message.success('合同已删除');
      load(1);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const loadPrices = async () => {
    if (!detail) return;
    try {
      const res = await tradeApi.prices(detail.id);
      setPrices(res.data);
    } catch (e: any) {
      message.error(e?.message || '价格计算失败');
    }
  };

  const submitNode = async () => {
    const values = await nodeForm.validateFields();
    if (!detail) return;
    try {
      const existingRes = await tradeApi.paymentNodes(detail.id);
      const existing = (existingRes.data || []).map((row: any) => ({
        trigger: row.trigger, ratio: row.ratio, amount: row.amount,
        due_days: row.due_days, due_date: row.due_date, note: row.note,
      }));
      await tradeApi.setPaymentNodes(detail.id, [
        ...existing,
        {
          trigger: values.trigger, ratio: values.ratio ?? 0,
          amount: values.amount ?? 0, due_days: values.due_days ?? 0,
          due_date: fmt(values.due_date), note: values.note || '',
        },
      ]);
      message.success('付款节点已保存');
      setNodeOpen(false);
      nodeForm.resetFields();
      refreshDetail();
    } catch (e: any) {
      message.error(e?.message || '保存付款节点失败');
    }
  };

  const submitDeposit = async () => {
    const values = await depositForm.validateFields();
    if (!detail) return;
    try {
      await tradeApi.createDeposit(detail.id, {
        amount: values.amount,
        direction: values.direction || 'receive',
        due_date: fmt(values.due_date),
        note: values.note || '',
      });
      message.success('定金已登记');
      setDepositOpen(false);
      depositForm.resetFields();
      refreshDetail();
    } catch (e: any) {
      message.error(e?.message || '登记定金失败');
    }
  };

  const submitLock = async () => {
    const values = await lockForm.validateFields();
    if (!detail) return;
    try {
      await tradeApi.lockPrice(detail.id, {
        lock_date: fmt(values.lock_date) || dayjs().format('YYYY-MM-DD'),
        lock_price: values.lock_price,
        contract_line_id: values.contract_line_id ?? null,
        reason: values.reason || '',
      });
      message.success('锁价已记录');
      setLockOpen(false);
      lockForm.resetFields();
      refreshDetail();
    } catch (e: any) {
      message.error(e?.message || '锁价失败');
    }
  };

  const nodeAction = async (node: any, action: string, label: string) => {
    try {
      await tradeApi.paymentNodeAction(node.id, action);
      message.success(`${label}成功`);
      refreshDetail();
    } catch (e: any) {
      message.error(e?.message || `${label}失败`);
    }
  };

  const depositAction = async (row: any, action: string, label: string) => {
    try {
      await tradeApi.depositAction(row.id, action);
      message.success(`${label}成功`);
      refreshDetail();
    } catch (e: any) {
      message.error(e?.message || `${label}失败`);
    }
  };

  const columns = [
    { title: '合同编号', dataIndex: 'doc_no', width: 150 },
    { title: '客户', dataIndex: 'partner_name', ellipsis: true },
    {
      title: '类型', dataIndex: 'contract_type_display', width: 100,
    },
    { title: '签订日期', dataIndex: 'sign_date', width: 110 },
    { title: '定价', dataIndex: 'pricing_mode_display', width: 120 },
    {
      title: '总量', dataIndex: 'total_qty', width: 120, align: 'right' as const,
      render: (v: any, row: any) => `${money(v)} ${row.uom_symbol || ''}`,
    },
    {
      title: '预估金额', dataIndex: 'total_amount', width: 140, align: 'right' as const,
      render: (v: any, row: any) => `${row.currency_code || ''} ${money(v)}`,
    },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: string, row: any) => (
        <Tag color={STATUS[v]?.color || 'default'}>{row.status_display || STATUS[v]?.label || v}</Tag>
      ),
    },
    {
      title: '操作', width: 190, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Space size={4}>
          <Button size="small" icon={<EyeOutlined />} onClick={() => openDetail(row)}>查看</Button>
          {row.status === 'draft' && (
            <Permission required="trade:contract:update">
              <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(row)}>编辑</Button>
            </Permission>
          )}
          {row.status === 'draft' && (
            <Permission required="trade:contract:delete">
              <Popconfirm title="删除该草稿合同？" onConfirm={() => removeContract(row)}>
                <Button size="small" danger icon={<DeleteOutlined />} />
              </Popconfirm>
            </Permission>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 12 }} wrap>
        <Input.Search
          allowClear
          placeholder="合同号/客户/装卸地"
          style={{ width: 240 }}
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={() => load(1)}
        />
        <Select
          allowClear placeholder="状态" style={{ width: 140 }}
          options={Object.entries(STATUS).map(([value, v]) => ({ value, label: v.label }))}
          onChange={(value) => {
            const next = { ...filters, status: value };
            setFilters(next); load(1, next);
          }}
        />
        <Select
          allowClear placeholder="合同类型" style={{ width: 130 }}
          options={(meta.contract_types || []).map((t: any) => ({
            value: t.value, label: t.label,
          }))}
          onChange={(value) => {
            const next = { ...filters, contract_type: value };
            setFilters(next); load(1, next);
          }}
        />
        <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
        <Permission required="trade:contract:create">
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建合同</Button>
        </Permission>
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        columns={columns}
        dataSource={rows}
        scroll={{ x: 1200 }}
        pagination={{
          current: page, total: count, pageSize: 20, showTotal: (t) => `共 ${t} 条`,
          onChange: (p) => load(p),
        }}
      />

      <Modal
        title={editing ? `编辑合同 ${editing.doc_no}` : '新建大宗合同'}
        open={modalOpen}
        width={1100}
        onCancel={() => setModalOpen(false)}
        onOk={submitForm}
        okText="保存"
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Divider orientation="left">合同条款</Divider>
          <Space style={{ width: '100%' }} size={12} wrap>
            <Form.Item name="partner_id" label="客户" rules={[{ required: true }]} style={{ width: 260 }}>
              <PartnerSelect type="customer" />
            </Form.Item>
            <Form.Item name="contract_type" label="合同类型" rules={[{ required: true }]} style={{ width: 150 }}>
              <Select options={(meta.contract_types || []).map((t: any) => ({
                value: t.value, label: t.label,
              }))} />
            </Form.Item>
            <Form.Item name="sign_date" label="签订日期" rules={[{ required: true }]} style={{ width: 150 }}>
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="valid_from" label="生效日期" style={{ width: 150 }}>
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="valid_to" label="失效日期" style={{ width: 150 }}>
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="currency_id" label="币种" rules={[{ required: true }]} style={{ width: 150 }}>
              <CurrencySelect />
            </Form.Item>
            <Form.Item name="uom_id" label="计量单位" rules={[{ required: true }]} style={{ width: 150 }}>
              <Select options={uomOptions} showSearch optionFilterProp="label" />
            </Form.Item>
            <Form.Item name="total_qty" label="合同总量" style={{ width: 140 }}>
              <InputNumber min={0} precision={4} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="tolerance_pct" label="溢短装(%)" style={{ width: 120 }}>
              <InputNumber min={0} max={100} precision={4} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="min_order_qty" label="最小提货量" style={{ width: 140 }}>
              <InputNumber min={0} precision={4} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="order_multiple" label="提货倍数" style={{ width: 140 }}>
              <InputNumber min={0} precision={4} style={{ width: '100%' }} />
            </Form.Item>
          </Space>

          <Divider orientation="left">定价</Divider>
          <Space style={{ width: '100%' }} size={12} wrap>
            <Form.Item name="pricing_mode" label="定价模式" rules={[{ required: true }]} style={{ width: 170 }}>
              <Select options={(meta.pricing_modes || []).map((t: any) => ({
                value: t.value, label: t.label,
              }))} />
            </Form.Item>
            <Form.Item name="price_index_id" label="基准价指数" style={{ width: 240 }}>
              <Select allowClear showSearch optionFilterProp="label" options={indexOptions} />
            </Form.Item>
            <Form.Item name="premium" label="升贴水" style={{ width: 140 }}>
              <InputNumber precision={6} style={{ width: '100%' }} />
            </Form.Item>
          </Space>

          <Divider orientation="left">付款与运输</Divider>
          <Space style={{ width: '100%' }} size={12} wrap>
            <Form.Item name="payment_term_id" label="账期" style={{ width: 170 }}>
              <Select allowClear options={(meta.payment_terms || []).map((t: any) => ({
                value: t.id, label: t.name,
              }))} />
            </Form.Item>
            <Form.Item name="deposit_required" label="需缴定金" style={{ width: 90 }}>
              <Select options={[{ value: true, label: '是' }, { value: false, label: '否' }]} />
            </Form.Item>
            <Form.Item name="deposit_amount" label="定金金额" style={{ width: 140 }}>
              <InputNumber min={0} precision={4} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="delivery_mode" label="运输方式" style={{ width: 130 }}>
              <Select options={(meta.delivery_modes || []).map((t: any) => ({
                value: t.value, label: t.label,
              }))} />
            </Form.Item>
            <Form.Item name="freight_bearer" label="运费承担" style={{ width: 150 }}>
              <Select options={(meta.freight_bearers || []).map((t: any) => ({
                value: t.value, label: t.label,
              }))} />
            </Form.Item>
            <Form.Item name="load_place" label="装货地" style={{ width: 180 }}>
              <Input />
            </Form.Item>
            <Form.Item name="unload_place" label="卸货地" style={{ width: 180 }}>
              <Input />
            </Form.Item>
            <Form.Item name="quality_standard" label="质量标准" style={{ width: 200 }}>
              <Input placeholder="如 GB/T 31356-2014" />
            </Form.Item>
            <Form.Item name="owner_id" label="负责人" style={{ width: 200 }}>
              <UserSelect />
            </Form.Item>
            <Form.Item name="note" label="备注" style={{ width: 300 }}>
              <Input />
            </Form.Item>
          </Space>

          <Divider orientation="left">合同明细</Divider>
          <Form.List name="lines">
            {(fields, { add, remove }) => (
              <div>
                {fields.map((field) => (
                  <Space key={field.key} align="baseline" wrap style={{ marginBottom: 8 }}>
                    <Form.Item
                      {...field} name={[field.name, 'sku_id']}
                      rules={[{ required: true }]} style={{ width: 230, marginBottom: 0 }}
                    >
                      <Select placeholder="物料" showSearch optionFilterProp="label" options={skuOptions} />
                    </Form.Item>
                    <Form.Item {...field} name={[field.name, 'qty']} rules={[{ required: true }]} style={{ width: 110, marginBottom: 0 }}>
                      <InputNumber min={0} precision={4} placeholder="数量" style={{ width: '100%' }} />
                    </Form.Item>
                    <Form.Item {...field} name={[field.name, 'uom_id']} style={{ width: 110, marginBottom: 0 }}>
                      <Select allowClear placeholder="单位" showSearch optionFilterProp="label" options={uomOptions} />
                    </Form.Item>
                    <Form.Item {...field} name={[field.name, 'pricing_mode']} style={{ width: 120, marginBottom: 0 }}>
                      <Select allowClear placeholder="定价覆盖" options={(meta.pricing_modes || []).map((t: any) => ({
                        value: t.value, label: t.label,
                      }))} />
                    </Form.Item>
                    <Form.Item {...field} name={[field.name, 'price_index_id']} style={{ width: 150, marginBottom: 0 }}>
                      <Select allowClear placeholder="指数" showSearch optionFilterProp="label" options={indexOptions} />
                    </Form.Item>
                    <Form.Item {...field} name={[field.name, 'premium']} style={{ width: 100, marginBottom: 0 }}>
                      <InputNumber placeholder="升贴水" precision={6} style={{ width: '100%' }} />
                    </Form.Item>
                    <Form.Item {...field} name={[field.name, 'fixed_price']} style={{ width: 110, marginBottom: 0 }}>
                      <InputNumber placeholder="固定价" min={0} precision={6} style={{ width: '100%' }} />
                    </Form.Item>
                    <Form.Item {...field} name={[field.name, 'quality_standard']} style={{ width: 140, marginBottom: 0 }}>
                      <Input placeholder="质量标准" />
                    </Form.Item>
                    <Form.Item {...field} name={[field.name, 'delivery_period']} style={{ width: 110, marginBottom: 0 }}>
                      <Input placeholder="交付期" />
                    </Form.Item>
                    <Button danger type="text" icon={<DeleteOutlined />} onClick={() => remove(field.name)} />
                  </Space>
                ))}
                <Button type="dashed" block icon={<PlusOutlined />} onClick={() => add({ qty: 1 })}>
                  增加明细行
                </Button>
              </div>
            )}
          </Form.List>
        </Form>
      </Modal>

      <Drawer
        title={detail ? `合同 ${detail.doc_no}` : '合同详情'}
        open={detailOpen}
        width={1000}
        onClose={() => setDetailOpen(false)}
        loading={detailLoading}
      >
        {detail && (
          <>
            <Descriptions size="small" column={3} bordered style={{ marginBottom: 12 }}>
              <Descriptions.Item label="客户">{detail.partner_name}</Descriptions.Item>
              <Descriptions.Item label="状态">
                <Tag color={STATUS[detail.status]?.color}>{detail.status_display}</Tag>
              </Descriptions.Item>
              <Descriptions.Item label="类型">{detail.contract_type_display}</Descriptions.Item>
              <Descriptions.Item label="签订">{detail.sign_date}</Descriptions.Item>
              <Descriptions.Item label="有效期">
                {detail.valid_from || '-'} ~ {detail.valid_to || '-'}
              </Descriptions.Item>
              <Descriptions.Item label="定价">
                {detail.pricing_mode_display}{detail.price_index_code ? ` / ${detail.price_index_code}` : ''}
              </Descriptions.Item>
              <Descriptions.Item label="总量">{money(detail.total_qty)} {detail.uom_symbol}</Descriptions.Item>
              <Descriptions.Item label="预估金额">{detail.currency_code} {money(detail.total_amount)}</Descriptions.Item>
              <Descriptions.Item label="溢短装">{detail.tolerance_pct}%</Descriptions.Item>
              <Descriptions.Item label="运输">
                {detail.delivery_mode_display} / {detail.freight_bearer_display}
              </Descriptions.Item>
              <Descriptions.Item label="装卸地">
                {detail.load_place || '-'} → {detail.unload_place || '-'}
              </Descriptions.Item>
              <Descriptions.Item label="质量标准">{detail.quality_standard || '-'}</Descriptions.Item>
              <Descriptions.Item label="负责人">{detail.owner_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="备注" span={2}>{detail.note || '-'}</Descriptions.Item>
            </Descriptions>

            <Space style={{ marginBottom: 12 }} wrap>
              {detail.status === 'draft' && (
                <Permission required="trade:contract:status">
                  <Button type="primary" icon={<SendOutlined />} onClick={() => runAction('submit', '提交')}>
                    提交审批/生效
                  </Button>
                </Permission>
              )}
              {detail.status === 'pending_approval' && (
                <Permission required="trade:contract:status">
                  <Button icon={<RocketOutlined />} onClick={() => runAction('activate', '生效')}>手动生效</Button>
                </Permission>
              )}
              {detail.status === 'active' && (
                <Permission required="trade:contract:status">
                  <Button icon={<RocketOutlined />} onClick={() => runAction('execute', '开始执行')}>开始执行</Button>
                </Permission>
              )}
              {(detail.status === 'active' || detail.status === 'executing') && (
                <Permission required="trade:contract:status">
                  <Button icon={<CheckCircleOutlined />} onClick={() => runAction('complete', '完成')}>完成合同</Button>
                </Permission>
              )}
              {detail.status === 'completed' && (
                <Permission required="trade:contract:status">
                  <Button icon={<CloseCircleOutlined />} onClick={() => runAction('close', '关闭')}>关闭合同</Button>
                </Permission>
              )}
              {['draft', 'pending_approval', 'active', 'executing'].includes(detail.status) && (
                <Permission required="trade:contract:status">
                  <Popconfirm title="终止后不可恢复，确认？" onConfirm={() => runAction('terminate', '终止')}>
                    <Button danger icon={<StopOutlined />}>终止合同</Button>
                  </Popconfirm>
                </Permission>
              )}
              <Button icon={<ReloadOutlined />} onClick={refreshDetail}>刷新</Button>
            </Space>

            <Tabs
              items={[
                {
                  key: 'lines',
                  label: `明细（${(detail.lines || []).length}）`,
                  children: (
                    <Table
                      rowKey="id"
                      size="small"
                      pagination={false}
                      dataSource={detail.lines || []}
                      columns={[
                        { title: '行号', dataIndex: 'line_no', width: 60 },
                        { title: '物料', render: (_, r: any) => `${r.sku_code} ${r.sku_name}` },
                        { title: '数量', dataIndex: 'qty', align: 'right', render: (v, r: any) => `${money(v)} ${r.uom_symbol}` },
                        { title: '基本数量', dataIndex: 'qty_base', align: 'right', render: money },
                        { title: '定价', dataIndex: 'pricing_mode_display', width: 110 },
                        { title: '固定价', dataIndex: 'fixed_price', align: 'right', render: money },
                        { title: '升贴水', dataIndex: 'premium', align: 'right', render: money },
                        { title: '金额', dataIndex: 'amount', align: 'right', render: money },
                        { title: '质量标准', dataIndex: 'quality_standard' },
                      ]}
                    />
                  ),
                },
                {
                  key: 'payments',
                  label: `付款节点（${(detail.payment_nodes || []).length}）`,
                  children: (
                    <>
                      <Permission required="trade:payment:manage">
                        <Button
                          size="small" type="primary" icon={<PlusOutlined />}
                          style={{ marginBottom: 8 }}
                          onClick={() => { nodeForm.resetFields(); nodeForm.setFieldsValue({ trigger: 'sign', ratio: 0 }); setNodeOpen(true); }}
                        >
                          新增一期
                        </Button>
                      </Permission>
                      <Table
                        rowKey="id" size="small" pagination={false}
                        dataSource={detail.payment_nodes || []}
                        columns={[
                          { title: '期次', dataIndex: 'seq', width: 60 },
                          { title: '触发', dataIndex: 'trigger_display' },
                          { title: '比例', dataIndex: 'ratio', align: 'right', render: (v) => `${v}%` },
                          { title: '金额', dataIndex: 'amount', align: 'right', render: money },
                          { title: '到期日', dataIndex: 'due_date' },
                          { title: '状态', dataIndex: 'status', render: (v, r: any) => <Tag color={NODE_STATUS[v]?.color}>{r.status_display}</Tag> },
                          {
                            title: '操作', width: 160,
                            render: (_, r: any) => r.status === 'pending' ? (
                              <Space size={4}>
                                <Permission required="trade:payment:manage">
                                  <Button size="small" onClick={() => nodeAction(r, 'pay', '确认收款')}>确认收款</Button>
                                  <Button size="small" onClick={() => nodeAction(r, 'waive', '免除')}>免除</Button>
                                </Permission>
                              </Space>
                            ) : '-',
                          },
                        ]}
                      />
                    </>
                  ),
                },
                {
                  key: 'deposits',
                  label: `定金（${(detail.deposits || []).length}）`,
                  children: (
                    <>
                      <Permission required="trade:payment:manage">
                        <Button
                          size="small" type="primary" icon={<PlusOutlined />}
                          style={{ marginBottom: 8 }}
                          onClick={() => { depositForm.resetFields(); depositForm.setFieldsValue({ direction: 'receive' }); setDepositOpen(true); }}
                        >
                          登记定金
                        </Button>
                      </Permission>
                      <Table
                        rowKey="id" size="small" pagination={false}
                        dataSource={detail.deposits || []}
                        columns={[
                          { title: '方向', dataIndex: 'direction_display', width: 80 },
                          { title: '金额', dataIndex: 'amount', align: 'right', render: money },
                          { title: '约定日期', dataIndex: 'due_date' },
                          { title: '状态', dataIndex: 'status', render: (v, r: any) => <Tag color={DEPOSIT_STATUS[v]?.color}>{r.status_display}</Tag> },
                          { title: '收付款单', dataIndex: 'payment_no' },
                          {
                            title: '操作', width: 220,
                            render: (_, r: any) => (
                              <Space size={4}>
                                <Permission required="trade:payment:manage">
                                  {r.status === 'pending' && (
                                    <>
                                      <Button size="small" onClick={() => depositAction(r, 'receive', '确认收付')}>确认收付</Button>
                                      <Button size="small" onClick={() => depositAction(r, 'waive', '免除')}>免除</Button>
                                    </>
                                  )}
                                  {r.status === 'received' && (
                                    <>
                                      <Button size="small" onClick={() => depositAction(r, 'apply', '转货款')}>转货款</Button>
                                      <Button size="small" onClick={() => depositAction(r, 'refund', '退还')}>退还</Button>
                                    </>
                                  )}
                                </Permission>
                              </Space>
                            ),
                          },
                        ]}
                      />
                    </>
                  ),
                },
                {
                  key: 'locks',
                  label: `锁价（${(detail.price_locks || []).length}）`,
                  children: (
                    <>
                      <Permission required="trade:contract:status">
                        <Button
                          size="small" type="primary" icon={<LockOutlined />}
                          style={{ marginBottom: 8 }}
                          onClick={() => { lockForm.resetFields(); lockForm.setFieldsValue({ lock_date: dayjs() }); setLockOpen(true); }}
                        >
                          新增锁价
                        </Button>
                      </Permission>
                      <Table
                        rowKey="id" size="small" pagination={false}
                        dataSource={detail.price_locks || []}
                        columns={[
                          { title: '日期', dataIndex: 'lock_date', width: 110 },
                          { title: '适用行', dataIndex: 'line_no', render: (v) => (v ? `行 ${v}` : '整单') },
                          { title: '锁定单价', dataIndex: 'lock_price', align: 'right', render: money },
                          { title: '锁价人', dataIndex: 'locked_by_name' },
                          { title: '原因', dataIndex: 'reason' },
                        ]}
                      />
                    </>
                  ),
                },
                {
                  key: 'prices',
                  label: '价格试算',
                  children: (
                    <>
                      <Button size="small" type="primary" onClick={loadPrices} style={{ marginBottom: 8 }}>
                        按当前条款试算
                      </Button>
                      {prices && (
                        <>
                          <Table
                            rowKey="line_id" size="small" pagination={false}
                            dataSource={prices.lines || []}
                            columns={[
                              { title: '行号', dataIndex: 'line_no', width: 60 },
                              { title: '物料', dataIndex: 'product_name' },
                              { title: '数量', dataIndex: 'qty', align: 'right' },
                              { title: '模式', dataIndex: 'mode', width: 90 },
                              { title: '单价', dataIndex: 'unit_price', align: 'right', render: money },
                              { title: '依据', dataIndex: 'basis' },
                              { title: '样本数', dataIndex: 'quote_count', width: 80 },
                              { title: '金额', dataIndex: 'amount', align: 'right', render: money },
                            ]}
                          />
                          <div style={{ marginTop: 8, textAlign: 'right' }}>
                            合计：<strong>{money(prices.total_amount)}</strong>
                          </div>
                        </>
                      )}
                    </>
                  ),
                },
              ]}
            />
          </>
        )}
      </Drawer>

      <Modal
        title="新增付款节点" open={nodeOpen} onCancel={() => setNodeOpen(false)} onOk={submitNode}
        okText="保存" destroyOnClose
      >
        <Form form={nodeForm} layout="vertical">
          <Form.Item name="trigger" label="触发节点" rules={[{ required: true }]}>
            <Select options={(meta.payment_triggers || []).map((t: any) => ({
              value: t.value, label: t.label,
            }))} />
          </Form.Item>
          <Space>
            <Form.Item name="ratio" label="比例(%)">
              <InputNumber min={0} max={100} precision={4} />
            </Form.Item>
            <Form.Item name="amount" label="金额（留空按比例）">
              <InputNumber min={0} precision={4} />
            </Form.Item>
            <Form.Item name="due_days" label="账期(天)">
              <InputNumber min={0} precision={0} />
            </Form.Item>
          </Space>
          <Form.Item name="due_date" label="到期日">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="note" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>

      <Modal
        title="登记定金" open={depositOpen} onCancel={() => setDepositOpen(false)} onOk={submitDeposit}
        okText="保存" destroyOnClose
      >
        <Form form={depositForm} layout="vertical">
          <Form.Item name="direction" label="方向" rules={[{ required: true }]}>
            <Select options={[{ value: 'receive', label: '收取' }, { value: 'pay', label: '支付' }]} />
          </Form.Item>
          <Form.Item name="amount" label="金额" rules={[{ required: true }]}>
            <InputNumber min={0} precision={4} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="due_date" label="约定日期">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="note" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>

      <Modal
        title="新增锁价" open={lockOpen} onCancel={() => setLockOpen(false)} onOk={submitLock}
        okText="保存" destroyOnClose
      >
        <Form form={lockForm} layout="vertical">
          <Form.Item name="lock_date" label="锁价日期" rules={[{ required: true }]}>
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="lock_price" label="锁定单价" rules={[{ required: true }]}>
            <InputNumber min={0} precision={6} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="contract_line_id" label="适用行（留空整单）">
            <Select
              allowClear
              options={(detail?.lines || []).map((line: any) => ({
                value: line.id,
                label: `行 ${line.line_no} ${line.sku_code || ''}`,
              }))}
            />
          </Form.Item>
          <Form.Item name="reason" label="原因"><Input /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default ContractManagement;