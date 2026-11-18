import React, { useEffect, useState } from 'react';
import {
  Button, DatePicker, Descriptions, Drawer, Form, Input, InputNumber, Modal, Popconfirm,
  Select, Space, Switch, Table, Tabs, Tag, message,
} from 'antd';
import {
  CheckCircleOutlined, ClockCircleOutlined, DeleteOutlined, EditOutlined, EyeOutlined,
  FileTextOutlined, PauseCircleOutlined, PlayCircleOutlined, PlusOutlined, ReloadOutlined,
  SafetyOutlined, StopOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import {
  CurrencySelect, PartnerSelect, StatusTag, money,
} from '../../components/m3/common';
import { slaApi, subscriptionApi, subscriptionTypeApi } from '../../services/m3Api';

const STATUS_OPTIONS = [
  { label: '生效中', value: 'active' },
  { label: '已暂停', value: 'paused' },
  { label: '已取消', value: 'cancelled' },
  { label: '已到期', value: 'expired' },
];

const DELIVERY_STATUS: Record<string, { label: string; color: string }> = {
  pending: { label: '待交付', color: 'orange' },
  delivered: { label: '已交付', color: 'blue' },
  invoiced: { label: '已开票', color: 'green' },
  cancelled: { label: '已取消', color: 'default' },
};

const SLA_STATE: Record<string, { label: string; color: string }> = {
  none: { label: '未约定', color: 'default' },
  ok: { label: '达标', color: 'green' },
  breached: { label: '违约', color: 'red' },
  pending: { label: '待巡检', color: 'orange' },
};

const SubscriptionManagement: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [keyword, setKeyword] = useState('');
  const [types, setTypes] = useState<any[]>([]);
  const [slaOptions, setSlaOptions] = useState<{ label: string; value: number }[]>([]);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const [deliveries, setDeliveries] = useState<any[]>([]);
  const [deliveryModalOpen, setDeliveryModalOpen] = useState(false);
  const [editingDelivery, setEditingDelivery] = useState<any>(null);
  const [deliveryForm] = Form.useForm();

  const load = async (p = 1, f = filters, q = keyword) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await subscriptionApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载订阅失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load(1);
    subscriptionTypeApi.list({ page_size: 200 })
      .then((res: any) => setTypes((res.data?.results || []).filter((t: any) => t.is_active)))
      .catch(() => {});
    slaApi.list({ page_size: 200, is_active: 'true' })
      .then((res: any) => {
        setSlaOptions((res.data?.results || []).map((row: any) => ({
          label: row.name, value: row.id,
        })));
      })
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({
      start_date: dayjs(),
      quantity: 1,
      auto_renew: true,
    });
    setModalOpen(true);
  };

  const openEdit = (record: any) => {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      quantity: Number(record.quantity),
      end_date: record.end_date ? dayjs(record.end_date) : undefined,
      auto_renew: !!record.auto_renew,
      sla_id: record.sla || undefined,
      note: record.note,
    });
    setModalOpen(true);
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    try {
      if (editing) {
        await subscriptionApi.update(editing.id, {
          quantity: values.quantity,
          end_date: values.end_date ? dayjs(values.end_date).format('YYYY-MM-DD') : null,
          auto_renew: !!values.auto_renew,
          sla_id: values.sla_id ?? null,
          note: values.note || '',
        });
        message.success('订阅已更新');
      } else {
        await subscriptionApi.create({
          partner_id: values.partner_id,
          subscription_type_id: values.subscription_type_id,
          start_date: dayjs(values.start_date).format('YYYY-MM-DD'),
          quantity: values.quantity || 1,
          end_date: values.end_date ? dayjs(values.end_date).format('YYYY-MM-DD') : null,
          auto_renew: values.auto_renew,
          currency_id: values.currency_id || null,
          sla_id: values.sla_id || null,
          note: values.note || '',
        });
        message.success('订阅已创建');
      }
      setModalOpen(false);
      load(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const loadDeliveries = async (subscriptionId: number) => {
    const res = await subscriptionApi.deliveries(subscriptionId);
    setDeliveries(res.data?.results || []);
  };

  const openDetail = async (record: any) => {
    try {
      const res = await subscriptionApi.detail(record.id);
      setDetail(res.data);
      setDetailOpen(true);
      await loadDeliveries(record.id);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const refreshDetail = async (subscriptionId = detail?.id) => {
    if (!subscriptionId) return;
    const res = await subscriptionApi.detail(subscriptionId);
    setDetail(res.data);
    await loadDeliveries(subscriptionId);
  };

  const doAction = async (record: any, action: 'pause' | 'resume' | 'cancel' | 'bill') => {
    try {
      if (action === 'bill') {
        const res = await subscriptionApi.bill(record.id);
        message.success(
          `已开票 ${res.data?.billing?.invoice_no || '（全额抵扣，未开票）'}，`
          + `金额 ${money(res.data?.billing?.total_amount)}`,
        );
      } else {
        await subscriptionApi[action](record.id);
        message.success('操作成功');
      }
      load(page);
      if (detail?.id === record.id) await refreshDetail(record.id);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const doDelete = async (record: any) => {
    try {
      await subscriptionApi.delete(record.id);
      message.success('已删除');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const openDeliveryCreate = () => {
    setEditingDelivery(null);
    deliveryForm.resetFields();
    const start = detail?.next_billing_date ? dayjs(detail.next_billing_date) : dayjs();
    deliveryForm.setFieldsValue({
      period_start: start,
      period_end: start.add(1, 'month').subtract(1, 'day'),
      quantity: Number(detail?.quantity || 1),
    });
    setDeliveryModalOpen(true);
  };

  const openDeliveryEdit = (record: any) => {
    setEditingDelivery(record);
    deliveryForm.resetFields();
    deliveryForm.setFieldsValue({
      period_start: dayjs(record.period_start),
      period_end: dayjs(record.period_end),
      quantity: Number(record.quantity),
      description: record.description,
      downtime_hours: Number(record.downtime_hours || 0),
      sla_id: record.sla || undefined,
    });
    setDeliveryModalOpen(true);
  };

  const submitDelivery = async () => {
    const values = await deliveryForm.validateFields();
    const payload = {
      period_start: dayjs(values.period_start).format('YYYY-MM-DD'),
      period_end: dayjs(values.period_end).format('YYYY-MM-DD'),
      quantity: values.quantity,
      description: values.description || '',
      downtime_hours: values.downtime_hours || 0,
      sla_id: values.sla_id ?? null,
    };
    try {
      if (editingDelivery) {
        await subscriptionApi.updateDelivery(editingDelivery.id, payload);
        message.success('交付记录已更新');
      } else {
        await subscriptionApi.createDelivery(detail.id, payload);
        message.success('交付记录已登记');
      }
      setDeliveryModalOpen(false);
      await refreshDetail();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const doDeliveryAction = async (
    record: any,
    action: 'deliver' | 'respond' | 'resolve' | 'review' | 'cancelDelivery',
  ) => {
    try {
      const res = await subscriptionApi[action](record.id);
      if (action === 'review') {
        message.success(
          `SLA ${res.data?.sla_state_display || ''}，赔付 ${money(res.data?.credit_amount)}`,
        );
      } else {
        message.success('操作成功');
      }
      await refreshDetail();
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const doDeliveryDelete = async (record: any) => {
    try {
      await subscriptionApi.deleteDelivery(record.id);
      message.success('已删除');
      await refreshDetail();
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const deliveryColumns = [
    { title: '#', dataIndex: 'seq', width: 50 },
    {
      title: '服务期', key: 'period', width: 190,
      render: (_: any, r: any) => `${r.period_start} ~ ${r.period_end}`,
    },
    { title: '数量', dataIndex: 'quantity', width: 80 },
    {
      title: '状态', dataIndex: 'status', width: 90,
      render: (v: string) => {
        const meta = DELIVERY_STATUS[v] || { label: v, color: 'default' };
        return <Tag color={meta.color}>{meta.label}</Tag>;
      },
    },
    {
      title: 'SLA', dataIndex: 'sla_state', width: 90,
      render: (v: string, r: any) => {
        const meta = SLA_STATE[v] || { label: v, color: 'default' };
        return <Tag color={meta.color}>{meta.label}{r.sla_name ? ` · ${r.sla_name}` : ''}</Tag>;
      },
    },
    {
      title: '赔付', dataIndex: 'credit_amount', width: 100,
      render: (v: any, r: any) => (
        <span title={r.credit_applied_at ? `已抵扣 ${r.credit_applied_at}` : '未抵扣'}>
          {money(v)}
        </span>
      ),
    },
    { title: '违约原因', dataIndex: 'breach_reason', ellipsis: true },
    {
      title: '操作', key: 'action', width: 330,
      render: (_: any, record: any) => {
        const open = ['pending', 'delivered'].includes(record.status);
        return (
          <Space size={0} wrap>
            <Permission required="sales:delivery:manage">
              {record.status === 'pending' && (
                <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openDeliveryEdit(record)}>
                  编辑
                </Button>
              )}
              {record.status === 'pending' && (
                <Button type="link" size="small" icon={<CheckCircleOutlined />} onClick={() => doDeliveryAction(record, 'deliver')}>
                  交付
                </Button>
              )}
              {open && (
                <Button type="link" size="small" icon={<ClockCircleOutlined />} onClick={() => doDeliveryAction(record, 'respond')}>
                  响应
                </Button>
              )}
              {open && (
                <Button type="link" size="small" icon={<ClockCircleOutlined />} onClick={() => doDeliveryAction(record, 'resolve')}>
                  解决
                </Button>
              )}
              {open && !record.credit_applied_at && (
                <Popconfirm title="按 SLA 判定响应/解决/可用率并计算赔付？" onConfirm={() => doDeliveryAction(record, 'review')}>
                  <Button type="link" size="small" icon={<SafetyOutlined />}>巡检</Button>
                </Popconfirm>
              )}
              {open && (
                <Popconfirm title="取消该交付记录？" onConfirm={() => doDeliveryAction(record, 'cancelDelivery')}>
                  <Button type="link" size="small" icon={<StopOutlined />}>取消</Button>
                </Popconfirm>
              )}
              {record.status === 'pending' && (
                <Popconfirm title="确认删除？" onConfirm={() => doDeliveryDelete(record)}>
                  <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
                </Popconfirm>
              )}
            </Permission>
          </Space>
        );
      },
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>客户订阅</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            起租 → 周期/交付计费开票（生成应收）→ 交付记录按 SLA 判定 → 赔付下次抵扣；
            自动续费由定时任务补计费
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          <Permission required="sales:subscription:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增订阅</Button>
          </Permission>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 240 }}
          placeholder="搜索编号/客户"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={() => load(1)}
        />
        <Select
          allowClear
          style={{ width: 140 }}
          placeholder="状态"
          value={filters.status}
          options={STATUS_OPTIONS}
          onChange={(v) => { const next = { ...filters, status: v }; setFilters(next); load(1, next); }}
        />
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        size="middle"
        pagination={{ current: page, pageSize: 20, total: count, showSizeChanger: false, onChange: (p) => load(p) }}
        columns={[
          { title: '订阅编号', dataIndex: 'code', width: 170 },
          {
            title: '状态', dataIndex: 'status', width: 100,
            render: (v: string, r: any) => <StatusTag status={v} display={r.status_display} />,
          },
          { title: '客户', dataIndex: 'partner_name', width: 170 },
          { title: '订阅类型', dataIndex: 'subscription_type_name', width: 160 },
          {
            title: '计费依据', dataIndex: 'billing_basis', width: 100,
            render: (v: string) => (v === 'delivery' ? '按交付' : '按周期'),
          },
          { title: 'SLA', dataIndex: 'effective_sla_name', width: 130, render: (v: string) => v || '-' },
          { title: '起租日', dataIndex: 'start_date', width: 110 },
          { title: '下次计费', dataIndex: 'next_billing_date', width: 110 },
          { title: '结束日', dataIndex: 'end_date', width: 110, render: (v: string) => v || '-' },
          { title: '数量', dataIndex: 'quantity', width: 80 },
          {
            title: '每期金额', dataIndex: 'period_amount', width: 120,
            render: (v: any) => money(v),
          },
          { title: '币种', dataIndex: 'currency_code', width: 80 },
          {
            title: '自动续费', dataIndex: 'auto_renew', width: 90,
            render: (v: boolean) => (v ? '是' : '否'),
          },
          {
            title: '操作', key: 'action', width: 320,
            render: (_: any, record: any) => (
              <Space size={0} wrap>
                <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
                {['active', 'paused'].includes(record.status) && (
                  <Permission required="sales:subscription:update">
                    <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
                  </Permission>
                )}
                {record.status === 'active' && (
                  <>
                    <Permission required="sales:subscription:bill">
                      <Popconfirm title="为当前周期生成发票？" onConfirm={() => doAction(record, 'bill')}>
                        <Button type="link" size="small" icon={<FileTextOutlined />}>计费</Button>
                      </Popconfirm>
                    </Permission>
                    <Permission required="sales:subscription:update">
                      <Popconfirm title="暂停该订阅？" onConfirm={() => doAction(record, 'pause')}>
                        <Button type="link" size="small" icon={<PauseCircleOutlined />}>暂停</Button>
                      </Popconfirm>
                    </Permission>
                  </>
                )}
                {record.status === 'paused' && (
                  <Permission required="sales:subscription:update">
                    <Popconfirm title="恢复该订阅？" onConfirm={() => doAction(record, 'resume')}>
                      <Button type="link" size="small" icon={<PlayCircleOutlined />}>恢复</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {['active', 'paused'].includes(record.status) && (
                  <Permission required="sales:subscription:cancel">
                    <Popconfirm title="取消该订阅？" onConfirm={() => doAction(record, 'cancel')}>
                      <Button type="link" size="small" icon={<StopOutlined />}>取消</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {!record.last_billed_at && (
                  <Permission required="sales:subscription:delete">
                    <Popconfirm title="确认删除该订阅？" onConfirm={() => doDelete(record)}>
                      <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
                    </Popconfirm>
                  </Permission>
                )}
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title={editing ? '编辑订阅' : '新增订阅'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={submitForm}
        width={640}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          {!editing && (
            <>
              <Form.Item name="partner_id" label="客户" rules={[{ required: true, message: '请选择客户' }]}>
                <PartnerSelect type="customer" />
              </Form.Item>
              <Form.Item
                name="subscription_type_id" label="订阅类型"
                rules={[{ required: true, message: '请选择订阅类型' }]}
              >
                <Select
                  showSearch
                  optionFilterProp="label"
                  options={types.map((t: any) => ({
                    label: `${t.name}（${t.price}/${t.period_count}${t.period_unit_display}）`,
                    value: t.id,
                  }))}
                />
              </Form.Item>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 12px' }}>
                <Form.Item name="start_date" label="起租日期" rules={[{ required: true }]}>
                  <DatePicker style={{ width: '100%' }} />
                </Form.Item>
                <Form.Item name="currency_id" label="币种（留空默认）">
                  <CurrencySelect />
                </Form.Item>
              </div>
            </>
          )}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 12px' }}>
            <Form.Item name="quantity" label="订阅数量">
              <InputNumber min={0} precision={4} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="end_date" label="结束日期（可空）">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
          </div>
          <Form.Item name="sla_id" label="服务级别（留空沿用订阅类型默认）">
            <Select allowClear showSearch optionFilterProp="label" options={slaOptions} />
          </Form.Item>
          <Form.Item name="auto_renew" label="自动续费" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={editingDelivery ? '编辑交付记录' : '登记交付记录'}
        open={deliveryModalOpen}
        onCancel={() => setDeliveryModalOpen(false)}
        onOk={submitDelivery}
        width={620}
        destroyOnClose
      >
        <Form form={deliveryForm} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 12px' }}>
            <Form.Item name="period_start" label="服务期开始" rules={[{ required: true }]}>
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="period_end" label="服务期结束" rules={[{ required: true }]}>
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 12px' }}>
            <Form.Item name="quantity" label="交付数量">
              <InputNumber min={0} precision={4} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="downtime_hours" label="中断时长(小时)">
              <InputNumber min={0} precision={2} style={{ width: '100%' }} />
            </Form.Item>
          </div>
          <Form.Item name="sla_id" label="判定用 SLA（留空沿用订阅类型默认）">
            <Select allowClear showSearch optionFilterProp="label" options={slaOptions} />
          </Form.Item>
          <Form.Item name="description" label="交付内容">
            <Input />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={`订阅 ${detail?.code || ''}`}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={1100}
      >
        {detail && (
          <>
            <Descriptions bordered size="small" column={3} style={{ marginBottom: 16 }}>
              <Descriptions.Item label="状态">
                <StatusTag status={detail.status} display={detail.status_display} />
              </Descriptions.Item>
              <Descriptions.Item label="客户">{detail.partner_name}</Descriptions.Item>
              <Descriptions.Item label="订阅类型">{detail.subscription_type_name}</Descriptions.Item>
              <Descriptions.Item label="计费商品">{detail.product_name}</Descriptions.Item>
              <Descriptions.Item label="周期">
                每 {detail.period_count} {detail.period_unit}
              </Descriptions.Item>
              <Descriptions.Item label="计费依据">{detail.billing_basis_display}</Descriptions.Item>
              <Descriptions.Item label="服务级别">{detail.effective_sla_name || '未约定'}</Descriptions.Item>
              <Descriptions.Item label="数量">{detail.quantity}</Descriptions.Item>
              <Descriptions.Item label="单价">{money(detail.price)}</Descriptions.Item>
              <Descriptions.Item label="每期金额">{money(detail.period_amount)}</Descriptions.Item>
              <Descriptions.Item label="税率">{detail.tax_rate}</Descriptions.Item>
              <Descriptions.Item label="起租日">{detail.start_date}</Descriptions.Item>
              <Descriptions.Item label="下次计费">{detail.next_billing_date}</Descriptions.Item>
              <Descriptions.Item label="结束日">{detail.end_date || '-'}</Descriptions.Item>
              <Descriptions.Item label="自动续费">{detail.auto_renew ? '是' : '否'}</Descriptions.Item>
              <Descriptions.Item label="币种">{detail.currency_code || '-'}</Descriptions.Item>
              <Descriptions.Item label="创建人">{detail.created_by_name || '-'}</Descriptions.Item>
            </Descriptions>
            <Tabs
              items={[
                {
                  key: 'billings',
                  label: `计费台账（${(detail.billings || []).length}）`,
                  children: (
                    <Table
                      rowKey="id"
                      dataSource={detail.billings || []}
                      pagination={false}
                      size="small"
                      columns={[
                        { title: '期次', dataIndex: 'seq', width: 60 },
                        { title: '周期开始', dataIndex: 'period_start', width: 100 },
                        { title: '周期结束', dataIndex: 'period_end', width: 100 },
                        { title: '抵扣前', dataIndex: 'gross_amount', width: 100, render: (v: any) => money(v) },
                        { title: 'SLA 抵扣', dataIndex: 'credit_amount', width: 100, render: (v: any) => money(v) },
                        { title: '不含税', dataIndex: 'amount', width: 100, render: (v: any) => money(v) },
                        { title: '税额', dataIndex: 'tax_amount', width: 90, render: (v: any) => money(v) },
                        { title: '价税合计', dataIndex: 'total_amount', width: 110, render: (v: any) => money(v) },
                        {
                          title: '状态', dataIndex: 'status', width: 90,
                          render: (v: string, r: any) => <StatusTag status={v} display={r.status_display} />,
                        },
                        { title: '发票号', dataIndex: 'invoice_no', width: 160, render: (v: string) => v || '全额抵扣' },
                        { title: '开票时间', dataIndex: 'invoiced_at', width: 150, render: (v: string) => (v ? dayjs(v).format('YYYY-MM-DD HH:mm') : '-') },
                      ]}
                    />
                  ),
                },
                {
                  key: 'deliveries',
                  label: `交付记录（${deliveries.length}）`,
                  children: (
                    <>
                      <Space style={{ marginBottom: 12 }}>
                        <Permission required="sales:delivery:manage">
                          <Button type="primary" size="small" icon={<PlusOutlined />} onClick={openDeliveryCreate}>
                            登记交付
                          </Button>
                        </Permission>
                        <span style={{ color: '#888', fontSize: 12 }}>
                          按交付计费的订阅必须在服务期内登记并标记交付后才能开票；违约赔付在下一次计费时抵扣
                        </span>
                      </Space>
                      <Table
                        rowKey="id"
                        dataSource={deliveries}
                        pagination={false}
                        size="small"
                        columns={deliveryColumns}
                      />
                    </>
                  ),
                },
              ]}
            />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default SubscriptionManagement;
