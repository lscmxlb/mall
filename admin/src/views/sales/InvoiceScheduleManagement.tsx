import React, { useEffect, useState } from 'react';
import {
  Alert, Button, Checkbox, DatePicker, Divider, Form, Input, InputNumber, Modal,
  Popconfirm, Select, Space, Table, Tag, Typography, message,
} from 'antd';
import {
  FileAddOutlined, PlusOutlined, ReloadOutlined, SettingOutlined,
  ThunderboltOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { useLocation } from 'react-router-dom';
import Permission from '../../components/auth/Permission';
import { StatusTag, money } from '../../components/m3/common';
import { invoiceScheduleApi, salesOrderApi } from '../../services/m3Api';

const { Text } = Typography;

const STATUS_OPTIONS = [
  { label: '计划中', value: 'planned' },
  { label: '已开票', value: 'invoiced' },
  { label: '被阻塞', value: 'blocked' },
  { label: '已取消', value: 'skipped' },
];

const BASIS_OPTIONS = [
  { label: '按比例', value: 'percent' },
  { label: '按里程碑（明细行）', value: 'milestone' },
];

const describeLinePlan = (row: any, items: any[]) => {
  const plan = row.line_plan || [];
  if (!plan.length) return row.line_plan_display || '-';
  // 台账列表并未预取订单明细，优先用后端给的 line_plan_display，避免显示成「行 7 ×3」
  if (row.line_plan_display) return row.line_plan_display;
  return plan.map((entry: any) => {
    const item = items.find((i: any) => i.id === Number(entry.item_id));
    const name = item ? (item.product_title || item.sku_code) : `行${entry.item_id}`;
    return `${name} ×${Number(entry.quantity)}`;
  }).join('，');
};

const InvoiceScheduleManagement: React.FC = () => {
  const location = useLocation();
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [openOnly, setOpenOnly] = useState(false);

  const [orders, setOrders] = useState<any[]>([]);
  const [orderItems, setOrderItems] = useState<Record<number, any[]>>({});

  const [editOpen, setEditOpen] = useState(false);
  const [editOrder, setEditOrder] = useState<any>(null);
  const [editItems, setEditItems] = useState<any[]>([]);
  const [editForm] = Form.useForm();

  const load = async (f = filters, open = openOnly) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { ...f };
      if (open) params.open = '1';
      const res = await invoiceScheduleApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
    } catch (e: any) {
      message.error(e?.message || '加载开票计划失败');
    } finally {
      setLoading(false);
    }
  };

  const loadOrders = async () => {
    try {
      const res = await salesOrderApi.list({ page_size: 200 });
      setOrders(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载销售订单失败');
    }
  };

  useEffect(() => {
    const preset = new URLSearchParams(location.search).get('order');
    if (preset) {
      const next = { order: Number(preset) };
      setFilters(next);
      load(next);
      openMaintain(Number(preset));
    } else {
      load();
    }
    loadOrders();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const itemsOf = (orderId: number) => orderItems[orderId] || [];

  const fetchItems = async (orderId: number) => {
    if (orderItems[orderId]) return orderItems[orderId];
    try {
      const res = await salesOrderApi.detail(orderId);
      const items = res.data?.items || [];
      setOrderItems((prev) => ({ ...prev, [orderId]: items }));
      return items;
    } catch (e: any) {
      message.error(e?.message || '加载订单明细失败');
      return [];
    }
  };

  const openMaintain = async (orderId?: number) => {
    editForm.resetFields();
    const target = orderId || editOrder || undefined;
    editForm.setFieldsValue({ order: target, replace: true });
    setEditOrder(target || null);
    setEditItems([]);
    setEditOpen(true);
    if (!target) return;
    const items = await fetchItems(target);
    setEditItems(items);
    try {
      const res = await invoiceScheduleApi.forOrder(target);
      const existing = (res.data?.results || []).filter(
        (r: any) => r.status === 'planned' || r.status === 'blocked',
      );
      editForm.setFieldsValue({
        rows: (existing.length ? existing : [{ basis: 'percent', percent: 100 }]).map((r: any) => ({
          planned_date: r.planned_date ? dayjs(r.planned_date) : undefined,
          title: r.title,
          basis: r.basis,
          percent: r.percent ? Number(r.percent) : undefined,
          line_plan: (r.line_plan || []).reduce(
            (acc: any, entry: any) => {
              acc[entry.item_id] = Number(entry.quantity);
              return acc;
            },
            {} as Record<string, number>,
          ),
          note: r.note,
        })),
      });
    } catch (e: any) {
      message.error(e?.message || '加载已有计划失败');
    }
  };

  const submitMaintain = async () => {
    const values = await editForm.validateFields();
    const payload = {
      replace: values.replace !== false,
      rows: (values.rows || []).map((row: any) => ({
        planned_date: row.planned_date ? dayjs(row.planned_date).format('YYYY-MM-DD') : null,
        title: row.title || '',
        note: row.note || '',
        basis: row.basis,
        ...(row.basis === 'percent'
          ? { percent: row.percent }
          : {
            line_plan: Object.entries(row.line_plan || {})
              .filter(([, qty]) => Number(qty) > 0)
              .map(([itemId, qty]) => ({ item_id: Number(itemId), quantity: String(qty) })),
          }),
      })),
    };
    try {
      await invoiceScheduleApi.setForOrder(values.order, payload);
      message.success('开票计划已保存');
      setEditOpen(false);
      load();
    } catch (e: any) {
      message.error(e?.message || '保存开票计划失败');
    }
  };

  const doGenerate = async (row: any) => {
    try {
      const res = await invoiceScheduleApi.generate(row.id);
      message.success(`第 ${row.seq} 期已开票 ${res.data?.doc_no || ''}`);
      load();
    } catch (e: any) {
      message.error(e?.message || '开票失败');
      load();
    }
  };

  const doSkip = async (row: any) => {
    try {
      await invoiceScheduleApi.skip(row.id);
      message.success(`第 ${row.seq} 期已取消`);
      load();
    } catch (e: any) {
      message.error(e?.message || '取消失败');
    }
  };

  const doGenerateDue = async () => {
    try {
      const res = await invoiceScheduleApi.generateDue();
      const d = res.data || {};
      Modal.info({
        title: `到期开票完成（基准日 ${d.as_of || '-'}）`,
        content: (
          <div>
            <p>成功出票 {d.generated || 0} 张：{(d.invoices || []).join('、') || '无'}</p>
            <p>因未交付被阻塞 {d.blocked || 0} 期，其他失败 {d.failed || 0} 期。</p>
            {(d.messages || []).length > 0 && (
              <ul style={{ paddingLeft: 18, marginTop: 8 }}>
                {(d.messages as string[]).map((m) => <li key={m}>{m}</li>)}
              </ul>
            )}
            <Text type="secondary">尚有 {d.pending || 0} 期未到计划日期。</Text>
          </div>
        ),
      });
      load();
    } catch (e: any) {
      message.error(e?.message || '批量开票失败');
    }
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>分期开票计划</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            按合同约定把一张销售订单拆成多期开票：支持按比例与按里程碑（交付数量），到期由定时任务或本页批量出票
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load()}>刷新</Button>
          <Permission required="sales:schedule:manage">
            <Button icon={<SettingOutlined />} onClick={() => openMaintain()}>维护计划</Button>
          </Permission>
          <Permission required="sales:schedule:generate">
            <Popconfirm title="对所有已到计划日期且未开票的计划出票？" onConfirm={doGenerateDue}>
              <Button type="primary" icon={<ThunderboltOutlined />}>到期批量开票</Button>
            </Popconfirm>
          </Permission>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          allowClear
          showSearch
          optionFilterProp="label"
          style={{ width: 260 }}
          placeholder="按销售订单筛选"
          value={filters.order}
          options={orders.map((o: any) => ({ label: `${o.code}（${o.partner_name}）`, value: o.id }))}
          onChange={(v) => { const next = { ...filters, order: v }; setFilters(next); load(next); }}
        />
        <Select
          allowClear
          style={{ width: 140 }}
          placeholder="状态"
          value={filters.status}
          options={STATUS_OPTIONS}
          onChange={(v) => { const next = { ...filters, status: v }; setFilters(next); load(next); }}
        />
        <DatePicker
          style={{ width: 160 }}
          placeholder="计划日期不晚于"
          value={filters.due_before ? dayjs(filters.due_before) : undefined}
          onChange={(d) => {
            const next = { ...filters, due_before: d ? d.format('YYYY-MM-DD') : undefined };
            setFilters(next);
            load(next);
          }}
        />
        <Checkbox
          checked={openOnly}
          onChange={(e) => { setOpenOnly(e.target.checked); load(filters, e.target.checked); }}
        >
          仅看未完成
        </Checkbox>
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        size="middle"
        pagination={{ pageSize: 20, total: count, showSizeChanger: false }}
        columns={[
          {
            title: '销售订单', dataIndex: 'order_code', width: 160,
            render: (v: string, r: any) => (
              <a onClick={() => openMaintain(r.order)}>{v}</a>
            ),
          },
          { title: '期次', dataIndex: 'seq', width: 70, render: (v: number) => `第 ${v} 期` },
          { title: '计划日期', dataIndex: 'planned_date', width: 120 },
          { title: '标题', dataIndex: 'title', width: 140, render: (v: string) => v || '-' },
          { title: '依据', dataIndex: 'basis_display', width: 100 },
          {
            title: '比例/里程碑', key: 'plan', width: 220,
            render: (_: any, r: any) => (r.basis === 'percent'
              ? <Text>{Number(r.percent || 0)}%</Text>
              : <Text>{describeLinePlan(r, itemsOf(r.order))}</Text>),
          },
          {
            title: '状态', dataIndex: 'status', width: 100,
            render: (v: string, r: any) => <StatusTag status={v} display={r.status_display} />,
          },
          {
            title: '发票', dataIndex: 'invoice_no', width: 150,
            render: (v: string) => (v ? <Tag color="purple">{v}</Tag> : '-'),
          },
          { title: '备注', dataIndex: 'note', ellipsis: true, render: (v: string) => v || '-' },
          {
            title: '操作', key: 'action', width: 190,
            render: (_: any, record: any) => (
              <Space size={0} wrap>
                {record.status !== 'invoiced' && record.status !== 'skipped' && (
                  <>
                    <Permission required="sales:schedule:manage">
                      <Button type="link" size="small" icon={<FileAddOutlined />} onClick={() => doGenerate(record)}>
                        开票
                      </Button>
                    </Permission>
                    <Permission required="sales:schedule:manage">
                      <Popconfirm title="取消该期计划？" onConfirm={() => doSkip(record)}>
                        <Button type="link" size="small" danger>取消本期</Button>
                      </Popconfirm>
                    </Permission>
                  </>
                )}
                {record.status === 'invoiced' && <Text type="secondary">已开票</Text>}
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title="维护分期开票计划"
        open={editOpen}
        onCancel={() => setEditOpen(false)}
        onOk={submitMaintain}
        width={1100}
        destroyOnClose
      >
        <Form form={editForm} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '0 12px' }}>
            <Form.Item name="order" label="销售订单" rules={[{ required: true, message: '请选择销售订单' }]}>
              <Select
                showSearch
                optionFilterProp="label"
                placeholder="选择要约定开票节奏的订单"
                options={orders.map((o: any) => ({
                  label: `${o.code}（${o.partner_name}，${money(o.total_amount)}）`,
                  value: o.id,
                }))}
                onChange={async (v: number) => {
                  setEditOrder(v);
                  const items = await fetchItems(v);
                  setEditItems(items);
                  editForm.setFieldsValue({ rows: [{ basis: 'percent', percent: 100 }] });
                }}
              />
            </Form.Item>
            <Form.Item name="replace" valuePropName="checked" label=" " tooltip="关闭后保留旧计划，新增行接续期次">
              <Checkbox>替换未完成的旧计划</Checkbox>
            </Form.Item>
          </div>

          {editItems.length > 0 && (
            <Alert
              type="info"
              showIcon
              style={{ marginBottom: 12 }}
              message="订单明细"
              description={editItems.map((i: any) => (
                <Tag key={i.id}>
                  {i.product_title || i.sku_code} ×{Number(i.quantity)}（已开 {Number(i.invoiced_quantity || 0)}）
                </Tag>
              ))}
            />
          )}

          <Form.List name="rows">
            {(fields, { add, remove }) => (
              <>
                {fields.map((field) => (
                  <div key={field.key}>
                    <Divider orientation="left" plain style={{ margin: '8px 0' }}>
                      第 {field.name + 1} 期
                    </Divider>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr auto', gap: '0 12px' }}>
                      <Form.Item
                        name={[field.name, 'planned_date']}
                        label="计划开票日期"
                        rules={[{ required: true, message: '请选择日期' }]}
                      >
                        <DatePicker style={{ width: '100%' }} />
                      </Form.Item>
                      <Form.Item name={[field.name, 'title']} label="标题">
                        <Input placeholder="如：预付款 30%" />
                      </Form.Item>
                      <Form.Item
                        name={[field.name, 'basis']}
                        label="开票依据"
                        rules={[{ required: true, message: '请选择依据' }]}
                        initialValue="percent"
                      >
                        <Select options={BASIS_OPTIONS} />
                      </Form.Item>
                      <Form.Item shouldUpdate noStyle>
                        {() => {
                          const basis = editForm.getFieldValue(['rows', field.name, 'basis']);
                          if (basis === 'milestone') {
                            return (
                              <Form.Item label="里程碑数量" required>
                                {editItems.length === 0 ? (
                                  <Text type="secondary">请先选择订单</Text>
                                ) : (
                                  <Space direction="vertical" size={2}>
                                    {editItems.map((i: any) => (
                                      <Space key={i.id} size={6}>
                                        <Text style={{ fontSize: 12 }}>
                                          {i.product_title || i.sku_code}（≤{Number(i.quantity)}）
                                        </Text>
                                        <Form.Item
                                          name={[field.name, 'line_plan', String(i.id)]}
                                          noStyle
                                        >
                                          <InputNumber min={0} step="0.0001" style={{ width: 110 }} size="small" />
                                        </Form.Item>
                                      </Space>
                                    ))}
                                  </Space>
                                )}
                              </Form.Item>
                            );
                          }
                          return (
                            <Form.Item
                              name={[field.name, 'percent']}
                              label="开票比例(%)"
                              rules={[{ required: true, message: '请输入比例' }]}
                            >
                              <InputNumber min={0} max={100} style={{ width: '100%' }} />
                            </Form.Item>
                          );
                        }}
                      </Form.Item>
                      <Form.Item label=" ">
                        <Button danger type="text" onClick={() => remove(field.name)}>删除</Button>
                      </Form.Item>
                    </div>
                    <Form.Item name={[field.name, 'note']} label="备注">
                      <Input />
                    </Form.Item>
                  </div>
                ))}
                <Button
                  block
                  type="dashed"
                  icon={<PlusOutlined />}
                  style={{ marginTop: 8 }}
                  onClick={() => add({ basis: 'percent' })}
                >
                  新增一期
                </Button>
              </>
            )}
          </Form.List>
        </Form>
      </Modal>
    </div>
  );
};

export default InvoiceScheduleManagement;
