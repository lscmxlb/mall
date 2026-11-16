import React, { useEffect, useState } from 'react';
import {
  Button, DatePicker, Descriptions, Drawer, Form, Input, Modal, Popconfirm, Select,
  Space, Table, message,
} from 'antd';
import {
  DeleteOutlined, EditOutlined, EyeOutlined, PlusOutlined, ReloadOutlined,
  SendOutlined, StopOutlined, SwapOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import {
  CurrencySelect, PartnerSelect, PaymentTermSelect, PriceListSelect, StatusTag,
  UserSelect, money,
} from '../../components/m3/common';
import { useWarehouses } from '../../views/warehouse/common';
import { quotationApi } from '../../services/m3Api';
import { uomApi } from '../../services/api';
import SalesLineFields from './SalesLineFields';

const STATUS_OPTIONS = [
  { label: '草稿', value: 'draft' },
  { label: '已发出', value: 'sent' },
  { label: '已接受', value: 'accepted' },
  { label: '已转订单', value: 'converted' },
  { label: '已取消', value: 'cancelled' },
];

const QuotationManagement: React.FC = () => {
  const warehouses = useWarehouses();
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

  const [convertOpen, setConvertOpen] = useState(false);
  const [convertTarget, setConvertTarget] = useState<any>(null);
  const [convertForm] = Form.useForm();

  const load = async (p = 1, f = filters, q = keyword) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await quotationApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载报价单失败');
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
      doc_date: dayjs(),
      lines: [{ quantity: 1, unit_price: 0, discount_percent: 0 }],
    });
    setModalOpen(true);
  };

  const openEdit = async (record: any) => {
    try {
      const res = await quotationApi.detail(record.id);
      const data = res.data;
      setEditing(data);
      form.resetFields();
      form.setFieldsValue({
        partner_id: data.partner,
        doc_date: data.doc_date ? dayjs(data.doc_date) : undefined,
        valid_until: data.valid_until ? dayjs(data.valid_until) : undefined,
        currency_id: data.currency,
        price_list_id: data.price_list,
        payment_term_id: data.payment_term,
        salesperson_id: data.salesperson,
        warehouse_id: data.warehouse,
        note: data.note,
        lines: (data.lines || []).map((l: any) => ({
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
      message.error(e?.message || '加载报价单失败');
    }
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    const payload = {
      partner_id: values.partner_id,
      doc_date: values.doc_date ? dayjs(values.doc_date).format('YYYY-MM-DD') : undefined,
      valid_until: values.valid_until ? dayjs(values.valid_until).format('YYYY-MM-DD') : null,
      currency_id: values.currency_id,
      price_list_id: values.price_list_id || null,
      payment_term_id: values.payment_term_id || null,
      salesperson_id: values.salesperson_id || null,
      warehouse_id: values.warehouse_id || null,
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
        await quotationApi.update(editing.id, payload);
        message.success('报价单已更新');
      } else {
        await quotationApi.create(payload);
        message.success('报价单已创建');
      }
      setModalOpen(false);
      load(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const openDetail = async (record: any) => {
    try {
      const res = await quotationApi.detail(record.id);
      setDetail(res.data);
      setDetailOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const doSend = async (record: any) => {
    try {
      const res = await quotationApi.send(record.id);
      if (res.status === 202) {
        message.info('已提交审批，审批通过后自动发出报价');
      } else {
        message.success('报价单已发出');
      }
      load(page);
    } catch (e: any) {
      message.error(e?.message || '发出失败');
    }
  };

  const doAccept = async (record: any) => {
    try {
      await quotationApi.accept(record.id);
      message.success('报价单已接受');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '接受失败');
    }
  };

  const doCancel = async (record: any) => {
    try {
      await quotationApi.cancel(record.id);
      message.success('已取消');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '取消失败');
    }
  };

  const doDelete = async (record: any) => {
    try {
      await quotationApi.delete(record.id);
      message.success('已删除');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const openConvert = (record: any) => {
    setConvertTarget(record);
    convertForm.resetFields();
    convertForm.setFieldsValue({
      warehouse_id: record.warehouse || warehouses[0]?.id,
      order_date: dayjs(),
    });
    setConvertOpen(true);
  };

  const submitConvert = async () => {
    const values = await convertForm.validateFields();
    try {
      const res = await quotationApi.convert(convertTarget.id, {
        warehouse_id: values.warehouse_id,
        order_date: values.order_date ? dayjs(values.order_date).format('YYYY-MM-DD') : undefined,
        note: values.note || '',
      });
      message.success(`已转销售订单 ${res.data?.code || ''}`);
      setConvertOpen(false);
      load(page);
    } catch (e: any) {
      message.error(e?.message || '转单失败');
    }
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>报价单</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            报价 → 发出 → 客户接受 → 转销售订单
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          <Permission required="sales:quotation:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增报价</Button>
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
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        size="middle"
        pagination={{ current: page, pageSize: 20, total: count, showSizeChanger: false, onChange: (p) => load(p) }}
        columns={[
          { title: '报价单号', dataIndex: 'code', width: 160 },
          {
            title: '状态', dataIndex: 'status', width: 110,
            render: (v: string, r: any) => <StatusTag status={v} display={r.status_display} />,
          },
          { title: '客户', dataIndex: 'partner_name', width: 170 },
          { title: '日期', dataIndex: 'doc_date', width: 110 },
          { title: '有效期至', dataIndex: 'valid_until', width: 120, render: (v: string) => v || '-' },
          { title: '明细数', dataIndex: 'item_count', width: 80 },
          { title: '金额', dataIndex: 'total_amount', width: 130, render: (v: any) => money(v) },
          { title: '销售员', dataIndex: 'salesperson_name', width: 110, render: (v: string) => v || '-' },
          { title: '转订单', dataIndex: 'converted_order_code', width: 150, render: (v: string) => v || '-' },
          {
            title: '操作', key: 'action', width: 330,
            render: (_: any, record: any) => (
              <Space size={0} wrap>
                <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
                {record.status === 'draft' && (
                  <>
                    <Permission required="sales:quotation:update">
                      <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
                    </Permission>
                    <Permission required="sales:quotation:send">
                      <Popconfirm title="确认发出报价？" onConfirm={() => doSend(record)}>
                        <Button type="link" size="small" icon={<SendOutlined />}>发出</Button>
                      </Popconfirm>
                    </Permission>
                    <Permission required="sales:quotation:delete">
                      <Popconfirm title="确认删除该报价？" onConfirm={() => doDelete(record)}>
                        <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
                      </Popconfirm>
                    </Permission>
                  </>
                )}
                {record.status === 'sent' && (
                  <Permission required="sales:quotation:accept">
                    <Popconfirm title="确认客户已接受？" onConfirm={() => doAccept(record)}>
                      <Button type="link" size="small">接受</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {record.status === 'accepted' && (
                  <Permission required="sales:quotation:convert">
                    <Button type="link" size="small" icon={<SwapOutlined />} onClick={() => openConvert(record)}>转订单</Button>
                  </Permission>
                )}
                {['draft', 'sent', 'accepted'].includes(record.status) && (
                  <Permission required="sales:quotation:cancel">
                    <Popconfirm title="取消该报价？" onConfirm={() => doCancel(record)}>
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
        title={editing ? '编辑报价单' : '新增报价单'}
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
            <Form.Item name="doc_date" label="报价日期" rules={[{ required: true }]}>
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="valid_until" label="有效期至">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="currency_id" label="币种">
              <CurrencySelect />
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
            <Form.Item name="warehouse_id" label="发货仓库">
              <Select
                allowClear
                showSearch
                optionFilterProp="label"
                options={warehouses.map((w: any) => ({ label: w.name, value: w.id }))}
              />
            </Form.Item>
          </div>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
          <SalesLineFields uoms={uoms} />
        </Form>
      </Modal>

      <Drawer
        title={`报价单 ${detail?.code || ''}`}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={1000}
      >
        {detail && (
          <>
            <Descriptions bordered size="small" column={3} style={{ marginBottom: 16 }}>
              <Descriptions.Item label="状态">
                <StatusTag status={detail.status} display={detail.status_display} />
              </Descriptions.Item>
              <Descriptions.Item label="客户">{detail.partner_name}</Descriptions.Item>
              <Descriptions.Item label="报价日期">{detail.doc_date}</Descriptions.Item>
              <Descriptions.Item label="有效期至">{detail.valid_until || '-'}</Descriptions.Item>
              <Descriptions.Item label="价目表">{detail.price_list_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="账期">{detail.payment_term_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="销售员">{detail.salesperson_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="仓库">{detail.warehouse_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="金额">{money(detail.total_amount)}</Descriptions.Item>
            </Descriptions>
            <Table
              rowKey="id"
              dataSource={detail.lines || []}
              pagination={false}
              size="small"
              columns={[
                { title: '行号', dataIndex: 'line_no', width: 60 },
                { title: 'SKU', dataIndex: 'sku_code', width: 130 },
                { title: '商品', dataIndex: 'product_title' },
                { title: '数量', dataIndex: 'quantity', width: 90 },
                { title: '单位', dataIndex: 'uom_symbol', width: 70, render: (v: string) => v || '-' },
                { title: '单价', dataIndex: 'unit_price', width: 110, render: (v: any) => money(v) },
                { title: '折扣(%)', dataIndex: 'discount_percent', width: 90 },
                { title: '税率', dataIndex: 'tax_rate', width: 80 },
                { title: '金额', dataIndex: 'amount', width: 120, render: (v: any) => money(v) },
              ]}
            />
          </>
        )}
      </Drawer>

      <Modal
        title="报价转销售订单"
        open={convertOpen}
        onCancel={() => setConvertOpen(false)}
        onOk={submitConvert}
        destroyOnClose
      >
        <Form form={convertForm} layout="vertical">
          <Form.Item name="warehouse_id" label="发货仓库" rules={[{ required: true, message: '请选择仓库' }]}>
            <Select
              showSearch
              optionFilterProp="label"
              options={warehouses.map((w: any) => ({ label: w.name, value: w.id }))}
            />
          </Form.Item>
          <Form.Item name="order_date" label="订单日期">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default QuotationManagement;