import React, { useEffect, useState } from 'react';
import {
  Button, DatePicker, Descriptions, Drawer, Form, Input, InputNumber, Modal, Popconfirm,
  Select, Space, Table, Tabs, Timeline, message,
} from 'antd';
import {
  CheckCircleOutlined, DeleteOutlined, EditOutlined, EyeOutlined,
  FileTextOutlined, HistoryOutlined, PlusOutlined, ReloadOutlined, ScheduleOutlined,
  StopOutlined, SwapOutlined,
} from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import {
  CurrencySelect, PartnerSelect, PaymentTermSelect, PriceListSelect, StatusTag,
  UserSelect, money,
} from '../../components/m3/common';
import { useWarehouses } from '../../views/warehouse/common';
import { salesOrderApi } from '../../services/m3Api';
import { uomApi } from '../../services/api';
import SalesLineFields from './SalesLineFields';

const STATUS_OPTIONS = [
  { label: '草稿', value: 'draft' },
  { label: '已确认', value: 'confirmed' },
  { label: '部分出库', value: 'partial_delivered' },
  { label: '已出库', value: 'delivered' },
  { label: '已开票', value: 'invoiced' },
  { label: '已关闭', value: 'closed' },
  { label: '已取消', value: 'cancelled' },
];

const SOURCE_OPTIONS = [
  { label: '手工创建', value: 'manual' },
  { label: '报价单转入', value: 'quotation' },
  { label: '大宗合同（预留）', value: 'trade_contract' },
];

const SalesOrderManagement: React.FC = () => {
  const warehouses = useWarehouses();
  const navigate = useNavigate();
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [keyword, setKeyword] = useState('');
  const [uoms, setUoms] = useState<any[]>([]);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [deliverOpen, setDeliverOpen] = useState(false);
  const [deliverTarget, setDeliverTarget] = useState<any>(null);
  const [deliverForm] = Form.useForm();

  const [invoiceOpen, setInvoiceOpen] = useState(false);
  const [invoiceTarget, setInvoiceTarget] = useState<any>(null);
  const [invoiceForm] = Form.useForm();

  const [logsOpen, setLogsOpen] = useState(false);
  const [logs, setLogs] = useState<any[]>([]);
  const [logsCode, setLogsCode] = useState('');

  const load = async (p = 1, f = filters, q = keyword) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await salesOrderApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载销售订单失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load(1);
    uomApi.list({ is_active: 'true' })
      .then((res: any) => setUoms(res.data?.results || []))
      .catch(() => {});
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({
      order_date: dayjs(),
      source_type: 'manual',
      lines: [{ quantity: 1, unit_price: 0, discount_percent: 0 }],
    });
    setModalOpen(true);
  };

  const openEdit = async (record: any) => {
    try {
      const res = await salesOrderApi.detail(record.id);
      const data = res.data;
      setEditing(data);
      form.resetFields();
      form.setFieldsValue({
        partner_id: data.partner,
        warehouse_id: data.warehouse,
        order_date: data.order_date ? dayjs(data.order_date) : undefined,
        delivery_date: data.delivery_date ? dayjs(data.delivery_date) : undefined,
        currency_id: data.currency,
        conversion_rate: Number(data.conversion_rate || 1),
        price_list_id: data.price_list,
        payment_term_id: data.payment_term,
        salesperson_id: data.salesperson,
        source_type: data.source_type || 'manual',
        note: data.note,
        lines: (data.items || []).map((l: any) => ({
          sku_id: l.sku,
          quantity: Number(l.quantity),
          uom_id: l.uom,
          unit_price: Number(l.unit_price),
          discount_percent: Number(l.discount_percent || 0),
          tax_rate: Number(l.tax_rate || 0),
          description: l.description,
        })),
      });
      setModalOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载销售订单失败');
    }
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    const payload = {
      partner_id: values.partner_id,
      warehouse_id: values.warehouse_id,
      order_date: values.order_date ? dayjs(values.order_date).format('YYYY-MM-DD') : undefined,
      delivery_date: values.delivery_date
        ? dayjs(values.delivery_date).format('YYYY-MM-DD')
        : null,
      currency_id: values.currency_id,
      conversion_rate: values.conversion_rate || 1,
      price_list_id: values.price_list_id || null,
      payment_term_id: values.payment_term_id || null,
      salesperson_id: values.salesperson_id || null,
      source_type: values.source_type || 'manual',
      note: values.note || '',
      lines: (values.lines || []).map((l: any) => ({
        sku_id: l.sku_id,
        quantity: l.quantity,
        unit_price: l.unit_price,
        discount_percent: l.discount_percent || 0,
        tax_rate: l.tax_rate || 0,
        description: l.description || '',
        ...(l.uom_id ? { uom_id: l.uom_id, qty_entered: l.quantity } : {}),
      })),
    };
    try {
      if (editing) {
        await salesOrderApi.update(editing.id, payload);
        message.success('销售订单已更新');
      } else {
        await salesOrderApi.create(payload);
        message.success('销售订单已创建');
      }
      setModalOpen(false);
      load(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const openDetail = async (record: any) => {
    setDetailOpen(true);
    setDetail(null);
    setDetailLoading(true);
    try {
      const res = await salesOrderApi.detail(record.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    } finally {
      setDetailLoading(false);
    }
  };

  const openLogs = async (record: any) => {
    try {
      const res = await salesOrderApi.logs(record.id);
      setLogs(res.data?.results || []);
      setLogsCode(record.code);
      setLogsOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载日志失败');
    }
  };

  const doConfirm = async (record: any) => {
    try {
      const res = await salesOrderApi.confirm(record.id);
      if (res.status === 202) {
        message.info('已提交审批，审批通过后自动确认订单');
      } else {
        message.success('订单已确认');
      }
      load(page);
    } catch (e: any) {
      message.error(e?.message || '确认失败');
    }
  };

  const doClose = async (record: any) => {
    try {
      await salesOrderApi.close(record.id);
      message.success('订单已关闭');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '关闭失败');
    }
  };

  const doCancel = async (record: any) => {
    try {
      await salesOrderApi.cancel(record.id);
      message.success('订单已取消');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '取消失败');
    }
  };

  const doDelete = async (record: any) => {
    try {
      await salesOrderApi.delete(record.id);
      message.success('已删除');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const openDeliver = async (record: any) => {
    try {
      const res = await salesOrderApi.detail(record.id);
      const data = res.data;
      setDeliverTarget(data);
      deliverForm.resetFields();
      deliverForm.setFieldsValue({
        warehouse_id: data.warehouse || warehouses[0]?.id,
        doc_date: dayjs(),
        items: (data.items || [])
          .filter((i: any) => Number(i.undelivered_quantity) > 0)
          .map((i: any) => ({
            item_id: i.id,
            label: `${i.sku_code} ${i.product_title || ''}`.trim(),
            max: Number(i.undelivered_quantity),
            quantity: Number(i.undelivered_quantity),
          })),
      });
      setDeliverOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载明细失败');
    }
  };

  const submitDeliver = async () => {
    const values = await deliverForm.validateFields();
    const items = (values.items || [])
      .filter((i: any) => Number(i.quantity) > 0)
      .map((i: any) => ({ item_id: i.item_id, quantity: i.quantity }));
    if (!items.length) {
      message.warning('请填写至少一行出库数量');
      return;
    }
    try {
      await salesOrderApi.deliver(deliverTarget.id, {
        warehouse_id: values.warehouse_id,
        doc_date: values.doc_date ? dayjs(values.doc_date).format('YYYY-MM-DD') : undefined,
        items,
      });
      message.success('出库完成');
      setDeliverOpen(false);
      load(page);
    } catch (e: any) {
      message.error(e?.message || '出库失败');
    }
  };

  const openInvoice = async (record: any) => {
    try {
      const res = await salesOrderApi.detail(record.id);
      const data = res.data;
      setInvoiceTarget(data);
      invoiceForm.resetFields();
      invoiceForm.setFieldsValue({
        doc_date: dayjs(),
        tax_rate: undefined,
        items: (data.items || [])
          .filter((i: any) => Number(i.uninvoiced_quantity) > 0)
          .map((i: any) => ({
            item_id: i.id,
            label: `${i.sku_code} ${i.product_title || ''}`.trim(),
            max: Number(i.uninvoiced_quantity),
            quantity: Number(i.uninvoiced_quantity),
          })),
      });
      setInvoiceOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载明细失败');
    }
  };

  const submitInvoice = async () => {
    const values = await invoiceForm.validateFields();
    const items = (values.items || [])
      .filter((i: any) => Number(i.quantity) > 0)
      .map((i: any) => ({ item_id: i.item_id, quantity: i.quantity }));
    try {
      const res = await salesOrderApi.invoice(invoiceTarget.id, {
        items: items.length ? items : undefined,
        doc_date: values.doc_date ? dayjs(values.doc_date).format('YYYY-MM-DD') : undefined,
        tax_rate: values.tax_rate === undefined || values.tax_rate === null
          ? undefined
          : values.tax_rate,
        note: values.note || '',
      });
      message.success(`发票 ${res.data?.invoice?.doc_no || ''} 已生成`);
      setInvoiceOpen(false);
      load(page);
    } catch (e: any) {
      message.error(e?.message || '开票失败');
    }
  };

  const canDeliver = (status: string) => ['confirmed', 'partial_delivered'].includes(status);
  const canInvoice = (status: string) =>
    ['partial_delivered', 'delivered'].includes(status);

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>销售订单</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            确认 → 出库（销售出库单/扣库存）→ 开票（生成应收）
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          <Permission required="sales:order:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增订单</Button>
          </Permission>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 240 }}
          placeholder="搜索单号/客户"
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
        <Select
          allowClear
          style={{ width: 160 }}
          placeholder="来源"
          value={filters.source_type}
          options={SOURCE_OPTIONS}
          onChange={(v) => {
            const next = { ...filters, source_type: v };
            setFilters(next);
            load(1, next);
          }}
        />
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        size="middle"
        pagination={{ current: page, pageSize: 20, total: count, showSizeChanger: false, onChange: (p) => load(p) }}
        columns={[
          { title: '订单号', dataIndex: 'code', width: 160 },
          {
            title: '状态', dataIndex: 'status', width: 110,
            render: (v: string, r: any) => <StatusTag status={v} display={r.status_display} />,
          },
          { title: '客户', dataIndex: 'partner_name', width: 170 },
          { title: '仓库', dataIndex: 'warehouse_name', width: 120, render: (v: string) => v || '-' },
          { title: '订单日期', dataIndex: 'order_date', width: 110 },
          { title: '交期', dataIndex: 'delivery_date', width: 110, render: (v: string) => v || '-' },
          { title: '明细数', dataIndex: 'item_count', width: 80 },
          { title: '金额', dataIndex: 'total_amount', width: 130, render: (v: any) => money(v) },
          { title: '来源', dataIndex: 'source_type_display', width: 110 },
          {
            title: '报价单', dataIndex: 'quotation_code', width: 150,
            render: (v: string) => v || '-',
          },
          {
            title: '操作', key: 'action', width: 380,
            render: (_: any, record: any) => (
              <Space size={0} wrap>
                <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
                <Button
                  type="link" size="small" icon={<HistoryOutlined />}
                  onClick={() => openLogs(record)}
                >
                  日志
                </Button>
                {record.status === 'draft' && (
                  <>
                    <Permission required="sales:order:update">
                      <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
                    </Permission>
                    <Permission required="sales:order:confirm">
                      <Popconfirm title="确认该销售订单？" onConfirm={() => doConfirm(record)}>
                        <Button type="link" size="small" icon={<CheckCircleOutlined />}>确认</Button>
                      </Popconfirm>
                    </Permission>
                    <Permission required="sales:order:delete">
                      <Popconfirm title="确认删除该订单？" onConfirm={() => doDelete(record)}>
                        <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
                      </Popconfirm>
                    </Permission>
                  </>
                )}
                {canDeliver(record.status) && (
                  <Permission required="sales:order:deliver">
                    <Button type="link" size="small" icon={<SwapOutlined />} onClick={() => openDeliver(record)}>出库</Button>
                  </Permission>
                )}
                {canInvoice(record.status) && (
                  <Permission required="sales:order:invoice">
                    <Button type="link" size="small" icon={<FileTextOutlined />} onClick={() => openInvoice(record)}>开票</Button>
                  </Permission>
                )}
                {['confirmed', 'partial_delivered', 'delivered'].includes(record.status) && (
                  <Permission required="sales:schedule:view">
                    <Button
                      type="link" size="small" icon={<ScheduleOutlined />}
                      onClick={() => navigate(`/sales/invoice-schedules?order=${record.id}`)}
                    >
                      开票计划
                    </Button>
                  </Permission>
                )}
                {['confirmed', 'partial_delivered', 'delivered', 'invoiced'].includes(record.status) && (
                  <Permission required="sales:order:close">
                    <Popconfirm title="关闭后不可继续出库/开票，确认？" onConfirm={() => doClose(record)}>
                      <Button type="link" size="small">关闭</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {['draft', 'confirmed', 'partial_delivered', 'delivered'].includes(record.status) && (
                  <Permission required="sales:order:cancel">
                    <Popconfirm title="取消该订单？" onConfirm={() => doCancel(record)}>
                      <Button type="link" size="small" icon={<StopOutlined />}>取消</Button>
                    </Popconfirm>
                  </Permission>
                )}
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title={editing ? '编辑销售订单' : '新增销售订单'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={submitForm}
        width={1150}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr', gap: '0 12px' }}>
            <Form.Item name="partner_id" label="客户" rules={[{ required: true, message: '请选择客户' }]}>
              <PartnerSelect type="customer" />
            </Form.Item>
            <Form.Item name="warehouse_id" label="发货仓库" rules={[{ required: true, message: '请选择仓库' }]}>
              <Select
                showSearch
                optionFilterProp="label"
                options={warehouses.map((w: any) => ({ label: w.name, value: w.id }))}
              />
            </Form.Item>
            <Form.Item name="order_date" label="订单日期" rules={[{ required: true }]}>
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="delivery_date" label="要求交期">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="currency_id" label="币种">
              <CurrencySelect />
            </Form.Item>
            <Form.Item name="conversion_rate" label="汇率">
              <InputNumber min={0} precision={8} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="price_list_id" label="价目表">
              <PriceListSelect listType="sales" />
            </Form.Item>
            <Form.Item name="payment_term_id" label="账期">
              <PaymentTermSelect />
            </Form.Item>
            <Form.Item name="salesperson_id" label="销售员">
              <UserSelect />
            </Form.Item>
            <Form.Item name="source_type" label="来源类型">
              <Select
                options={SOURCE_OPTIONS.filter((o) => o.value !== 'quotation')}
              />
            </Form.Item>
            <Form.Item name="note" label="备注" style={{ gridColumn: 'span 2' }}>
              <Input />
            </Form.Item>
          </div>
          <SalesLineFields uoms={uoms} />
        </Form>
      </Modal>

      <Drawer
        title={`销售订单 ${detail?.code || ''}`}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={1000}
        loading={detailLoading}
      >
        {detail && (
          <Tabs
            items={[
              {
                key: 'info',
                label: '订单信息',
                children: (
                  <>
                    <Descriptions bordered size="small" column={3} style={{ marginBottom: 16 }}>
                      <Descriptions.Item label="状态">
                        <StatusTag status={detail.status} display={detail.status_display} />
                      </Descriptions.Item>
                      <Descriptions.Item label="客户">{detail.partner_name}</Descriptions.Item>
                      <Descriptions.Item label="仓库">{detail.warehouse_name || '-'}</Descriptions.Item>
                      <Descriptions.Item label="订单日期">{detail.order_date}</Descriptions.Item>
                      <Descriptions.Item label="交期">{detail.delivery_date || '-'}</Descriptions.Item>
                      <Descriptions.Item label="来源">{detail.source_type_display}</Descriptions.Item>
                      <Descriptions.Item label="价目表">{detail.price_list_name || '-'}</Descriptions.Item>
                      <Descriptions.Item label="账期">{detail.payment_term_name || '-'}</Descriptions.Item>
                      <Descriptions.Item label="销售员">{detail.salesperson_name || '-'}</Descriptions.Item>
                      <Descriptions.Item label="金额">{money(detail.total_amount)}</Descriptions.Item>
                      <Descriptions.Item label="创建人">{detail.created_by_name || '-'}</Descriptions.Item>
                      <Descriptions.Item label="报价单">{detail.quotation_code || '-'}</Descriptions.Item>
                    </Descriptions>
                    <Table
                      rowKey="id"
                      dataSource={detail.items || []}
                      pagination={false}
                      size="small"
                      columns={[
                        { title: '行号', dataIndex: 'line_no', width: 55 },
                        { title: 'SKU', dataIndex: 'sku_code', width: 120 },
                        { title: '商品', dataIndex: 'product_title' },
                        { title: '数量', dataIndex: 'quantity', width: 80 },
                        { title: '已出库', dataIndex: 'delivered_quantity', width: 80 },
                        { title: '未出库', dataIndex: 'undelivered_quantity', width: 80 },
                        { title: '已开票', dataIndex: 'invoiced_quantity', width: 80 },
                        { title: '未开票', dataIndex: 'uninvoiced_quantity', width: 80 },
                        { title: '单价', dataIndex: 'effective_unit_price', width: 110, render: (v: any) => money(v) },
                        { title: '金额', dataIndex: 'amount', width: 110, render: (v: any) => money(v) },
                      ]}
                    />
                  </>
                ),
              },
              {
                key: 'invoices',
                label: `发票（${(detail.invoices || []).length}）`,
                children: (
                  <Table
                    rowKey="id"
                    dataSource={detail.invoices || []}
                    pagination={false}
                    size="small"
                    columns={[
                      { title: '发票号', dataIndex: 'doc_no', width: 160 },
                      { title: '日期', dataIndex: 'doc_date', width: 110 },
                      { title: '金额', dataIndex: 'total_amount', width: 120, render: (v: any) => money(v) },
                      { title: '状态', dataIndex: 'doc_status', width: 100 },
                    ]}
                  />
                ),
              },
            ]}
          />
        )}
      </Drawer>

      <Modal
        title={`销售出库 ${deliverTarget?.code || ''}`}
        open={deliverOpen}
        onCancel={() => setDeliverOpen(false)}
        onOk={submitDeliver}
        width={720}
        destroyOnClose
      >
        <Form form={deliverForm} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 12px' }}>
            <Form.Item name="warehouse_id" label="出库仓库" rules={[{ required: true, message: '请选择仓库' }]}>
              <Select
                showSearch
                optionFilterProp="label"
                options={warehouses.map((w: any) => ({ label: w.name, value: w.id }))}
              />
            </Form.Item>
            <Form.Item name="doc_date" label="出库日期">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
          </div>
          <Form.List name="items">
            {(fields) => (
              <Table
                rowKey="key"
                dataSource={fields}
                pagination={false}
                size="small"
                columns={[
                  {
                    title: '商品', key: 'label',
                    render: (_: any, f: any) => deliverForm.getFieldValue(['items', f.name, 'label']),
                  },
                  {
                    title: '未出库', key: 'max',
                    width: 100,
                    render: (_: any, f: any) => deliverForm.getFieldValue(['items', f.name, 'max']),
                  },
                  {
                    title: '本次出库', key: 'quantity', width: 160,
                    render: (_: any, f: any) => (
                      <Form.Item
                        name={[f.name, 'quantity']}
                        noStyle
                        rules={[{ required: true, message: '请填写数量' }]}
                      >
                        <InputNumber min={0} precision={0} style={{ width: '100%' }} />
                      </Form.Item>
                    ),
                  },
                ]}
              />
            )}
          </Form.List>
          <div style={{ color: '#888', fontSize: 12, marginTop: 8 }}>
            出库数量为库存基本单位且必须为整数；未填写的行按 0 处理。
          </div>
        </Form>
      </Modal>

      <Modal
        title={`销售开票 ${invoiceTarget?.code || ''}`}
        open={invoiceOpen}
        onCancel={() => setInvoiceOpen(false)}
        onOk={submitInvoice}
        width={720}
        destroyOnClose
      >
        <Form form={invoiceForm} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 12px' }}>
            <Form.Item name="doc_date" label="开票日期">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="tax_rate" label="税率（留空沿用行税率）">
              <InputNumber min={0} max={1} step={0.01} precision={4} style={{ width: '100%' }} />
            </Form.Item>
          </div>
          <Form.List name="items">
            {(fields) => (
              <Table
                rowKey="key"
                dataSource={fields}
                pagination={false}
                size="small"
                columns={[
                  {
                    title: '商品', key: 'label',
                    render: (_: any, f: any) => invoiceForm.getFieldValue(['items', f.name, 'label']),
                  },
                  {
                    title: '可开票', key: 'max',
                    width: 100,
                    render: (_: any, f: any) => invoiceForm.getFieldValue(['items', f.name, 'max']),
                  },
                  {
                    title: '本次开票', key: 'quantity', width: 160,
                    render: (_: any, f: any) => (
                      <Form.Item name={[f.name, 'quantity']} noStyle>
                        <InputNumber min={0} precision={0} style={{ width: '100%' }} />
                      </Form.Item>
                    ),
                  },
                ]}
              />
            )}
          </Form.List>
          <Form.Item name="note" label="备注" style={{ marginTop: 12 }}>
            <Input />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={`操作日志 ${logsCode}`}
        open={logsOpen}
        onClose={() => setLogsOpen(false)}
        width={520}
      >
        <Timeline
          items={(logs || []).map((l: any) => ({
            color: l.action === 'cancelled' ? 'red' : 'blue',
            children: (
              <div>
                <div>{l.description || l.action}</div>
                <div style={{ color: '#999', fontSize: 12 }}>
                  {l.username || '-'} · {dayjs(l.created_at).format('YYYY-MM-DD HH:mm')}
                </div>
              </div>
            ),
          }))}
        />
        {!logs.length && <div style={{ color: '#999' }}>暂无日志</div>}
      </Drawer>
    </div>
  );
};

export default SalesOrderManagement;