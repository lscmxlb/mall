import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, Card, DatePicker, Form, Input, InputNumber, Modal, Popconfirm, Select,
  Space, Table, Tag, message,
} from 'antd';
import {
  CheckCircleOutlined, CloseCircleOutlined, DeleteOutlined, EditOutlined, PlusOutlined,
  ReloadOutlined, RollbackOutlined, SyncOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { accountingApi, currencyApi, partnerApi, productApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

interface InvoiceLine {
  id?: number;
  product: number;
  product_name?: string;
  description: string;
  quantity: number | string;
  unit_price: number | string;
  tax_rate: number | string;
  net_amount?: string;
  tax_amount?: string;
}

interface InvoiceRow {
  id: number;
  doc_no: string;
  direction: 'purchase' | 'sales';
  direction_display: string;
  doc_date: string;
  partner: number;
  partner_name: string;
  schema: number;
  schema_name: string;
  currency: number;
  currency_code: string;
  conversion_rate: string;
  description: string;
  doc_status: string;
  doc_status_display: string;
  posted: string;
  posted_display: string;
  posting_note: string;
  net_amount: string;
  tax_amount: string;
  total_amount: string;
  lines: InvoiceLine[];
}

interface Option {
  label: string;
  value: number;
}

const STATUS_COLORS: Record<string, string> = {
  DR: 'default',
  IP: 'processing',
  CO: 'success',
  CL: 'cyan',
  VO: 'default',
  RE: 'warning',
  NA: 'error',
};

const POSTED_COLORS: Record<string, string> = {
  Y: 'green',
  N: 'default',
  e: 'red',
  p: 'orange',
  b: 'red',
  c: 'red',
  i: 'red',
  y: 'blue',
  E: 'red',
};

const round2 = (value: number) => Math.round(value * 100) / 100;

const InvoiceManagement: React.FC = () => {
  const [rows, setRows] = useState<InvoiceRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [partnerOptions, setPartnerOptions] = useState<Option[]>([]);
  const [productOptions, setProductOptions] = useState<Option[]>([]);
  const [schemaOptions, setSchemaOptions] = useState<Option[]>([]);
  const [currencyOptions, setCurrencyOptions] = useState<Option[]>([]);
  const [directionFilter, setDirectionFilter] = useState<string | undefined>();
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [postedFilter, setPostedFilter] = useState<string | undefined>();
  const [keyword, setKeyword] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<InvoiceRow | null>(null);
  const [saving, setSaving] = useState(false);
  const [form] = Form.useForm();
  const lines = Form.useWatch('lines', form) || [];

  const totals = useMemo(() => {
    return (lines as any[]).reduce(
      (acc, row) => {
        const net = round2(Number(row?.quantity || 0) * Number(row?.unit_price || 0));
        const tax = round2(net * Number(row?.tax_rate || 0));
        return { net: acc.net + net, tax: acc.tax + tax };
      },
      { net: 0, tax: 0 },
    );
  }, [lines]);

  const fetchRows = async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = {};
      if (directionFilter) params.direction = directionFilter;
      if (statusFilter) params.doc_status = statusFilter;
      if (postedFilter) params.posted = postedFilter;
      if (keyword.trim()) params.search = keyword.trim();
      const res: any = await accountingApi.invoices(params);
      setRows(res.data?.results || []);
    } catch {
      message.error('获取发票列表失败');
    } finally {
      setLoading(false);
    }
  };

  const fetchOptions = async () => {
    try {
      const [partnerRes, productRes, schemaRes, currencyRes]: any = await Promise.all([
        partnerApi.list({ is_active: 'true' }),
        productApi.list({ page_size: 500 }),
        accountingApi.schemas({ is_active: 'true' }),
        currencyApi.list({ is_active: 'true' }),
      ]);
      setPartnerOptions(
        (partnerRes.data?.results || []).map((row: any) => ({ label: row.name, value: row.id })),
      );
      setProductOptions(
        (productRes.data?.results || productRes.data || []).map((row: any) => ({
          label: row.title, value: row.id,
        })),
      );
      setSchemaOptions(
        (schemaRes.data?.results || []).map((row: any) => ({ label: row.name, value: row.id })),
      );
      setCurrencyOptions(
        (currencyRes.data?.results || []).map((row: any) => ({
          label: `${row.code} ${row.name}`, value: row.id,
        })),
      );
    } catch {
      message.error('获取基础数据失败');
    }
  };

  useEffect(() => {
    fetchRows();
  }, [directionFilter, statusFilter, postedFilter]);

  useEffect(() => {
    fetchOptions();
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({
      direction: 'purchase',
      doc_date: dayjs(),
      conversion_rate: 1,
      lines: [{ quantity: 1, unit_price: 0, tax_rate: 0.13 }],
    });
    setModalOpen(true);
  };

  const openEdit = (record: InvoiceRow) => {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      direction: record.direction,
      doc_date: record.doc_date ? dayjs(record.doc_date) : dayjs(),
      partner: record.partner,
      schema: record.schema,
      currency: record.currency,
      conversion_rate: Number(record.conversion_rate),
      description: record.description,
      lines: record.lines.map((line) => ({
        product: line.product,
        description: line.description,
        quantity: Number(line.quantity),
        unit_price: Number(line.unit_price),
        tax_rate: Number(line.tax_rate),
      })),
    });
    setModalOpen(true);
  };

  const handleSubmit = async () => {
    const values = await form.validateFields();
    const payload = {
      direction: values.direction,
      doc_date: values.doc_date.format('YYYY-MM-DD'),
      partner: values.partner,
      schema: values.schema,
      currency: values.currency,
      conversion_rate: values.conversion_rate ?? 1,
      description: values.description || '',
      lines: (values.lines || []).map((line: any) => ({
        product: line.product,
        description: line.description || '',
        quantity: line.quantity ?? 0,
        unit_price: line.unit_price ?? 0,
        tax_rate: line.tax_rate ?? 0,
      })),
    };
    setSaving(true);
    try {
      if (editing) {
        await accountingApi.updateInvoice(editing.id, payload);
        message.success('发票已更新');
      } else {
        await accountingApi.createInvoice(payload);
        message.success('发票已创建');
      }
      setModalOpen(false);
      fetchRows();
    } catch (e: any) {
      message.error(e?.response?.data?.message || e.message || '保存失败');
    } finally {
      setSaving(false);
    }
  };

  const handleAction = async (record: InvoiceRow, action: string, label: string) => {
    try {
      await accountingApi.invoiceAction(record.id, action);
      message.success(`${label}成功`);
      fetchRows();
    } catch (e: any) {
      message.error(e?.response?.data?.message || e.message || `${label}失败`);
    }
  };

  const handleRepost = async (record: InvoiceRow) => {
    try {
      await accountingApi.repostInvoice(record.id);
      message.success('重过账成功');
      fetchRows();
    } catch (e: any) {
      message.error(e?.response?.data?.error || e.message || '重过账失败');
    }
  };

  const handleDelete = async (record: InvoiceRow) => {
    try {
      await accountingApi.deleteInvoice(record.id);
      message.success('发票已删除');
      fetchRows();
    } catch (e: any) {
      message.error(e?.response?.data?.error || e.message || '删除失败');
    }
  };

  const columns = [
    { title: '发票号', dataIndex: 'doc_no', key: 'doc_no', width: 170 },
    {
      title: '方向',
      dataIndex: 'direction_display',
      key: 'direction',
      width: 100,
      render: (_: string, record: InvoiceRow) => (
        <Tag color={record.direction === 'purchase' ? 'blue' : 'green'}>{record.direction_display}</Tag>
      ),
    },
    { title: '日期', dataIndex: 'doc_date', key: 'doc_date', width: 110 },
    { title: '往来单位', dataIndex: 'partner_name', key: 'partner_name', width: 160, ellipsis: true },
    { title: '不含税', dataIndex: 'net_amount', key: 'net_amount', width: 110, align: 'right' as const },
    { title: '税额', dataIndex: 'tax_amount', key: 'tax_amount', width: 100, align: 'right' as const },
    {
      title: '价税合计', dataIndex: 'total_amount', key: 'total_amount', width: 120, align: 'right' as const,
    },
    {
      title: '状态',
      dataIndex: 'doc_status_display',
      key: 'doc_status',
      width: 100,
      render: (_: string, record: InvoiceRow) => (
        <Tag color={STATUS_COLORS[record.doc_status] || 'default'}>{record.doc_status_display}</Tag>
      ),
    },
    {
      title: '过账',
      dataIndex: 'posted_display',
      key: 'posted',
      width: 110,
      render: (_: string, record: InvoiceRow) => (
        <Tag color={POSTED_COLORS[record.posted] || 'default'}>
          {record.posted === 'Y' ? '已过账' : record.posted_display}
        </Tag>
      ),
    },
    {
      title: '操作',
      key: 'action',
      width: 300,
      render: (_: any, record: InvoiceRow) => (
        <Space size={4} wrap>
          {record.doc_status === 'DR' && (
            <>
              <Permission required="accounting:invoice:update">
                <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
              </Permission>
              <Permission required="accounting:invoice:post">
                <Button
                  size="small"
                  type="primary"
                  icon={<CheckCircleOutlined />}
                  onClick={() => handleAction(record, 'complete', '提交过账')}
                >
                  提交过账
                </Button>
              </Permission>
              <Permission required="accounting:invoice:delete">
                <Popconfirm title="确认删除该草稿发票？" onConfirm={() => handleDelete(record)}>
                  <Button size="small" danger icon={<DeleteOutlined />}>删除</Button>
                </Popconfirm>
              </Permission>
            </>
          )}
          {record.doc_status === 'CO' && record.posted === 'Y' && (
            <>
              <Permission required="accounting:invoice:post">
                <Button size="small" icon={<SyncOutlined />} onClick={() => handleRepost(record)}>重过账</Button>
              </Permission>
              <Permission required="accounting:invoice:post">
                <Popconfirm title="确认冲销该发票？将生成红字分录" onConfirm={() => handleAction(record, 'reverse', '冲销')}>
                  <Button size="small" danger icon={<RollbackOutlined />}>冲销</Button>
                </Popconfirm>
              </Permission>
            </>
          )}
          {record.doc_status === 'CO' && record.posted !== 'Y' && (
            <Popconfirm title="该发票未成功过账，是否重试过账？" onConfirm={() => handleRepost(record)}>
              <Button size="small" icon={<SyncOutlined />}>重试过账</Button>
            </Popconfirm>
          )}
          {['VO', 'RE'].includes(record.doc_status) && (
            <Tag icon={<CloseCircleOutlined />} color="default">已终结</Tag>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 style={{ margin: 0 }}>进销发票</h2>
        <Space>
          <Input.Search
            placeholder="发票号 / 摘要"
            allowClear
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            onSearch={fetchRows}
            style={{ width: 220 }}
          />
          <Select
            allowClear
            placeholder="发票方向"
            style={{ width: 130 }}
            value={directionFilter}
            onChange={setDirectionFilter}
            options={[
              { label: '采购发票', value: 'purchase' },
              { label: '销售发票', value: 'sales' },
            ]}
          />
          <Select
            allowClear
            placeholder="单据状态"
            style={{ width: 130 }}
            value={statusFilter}
            onChange={setStatusFilter}
            options={[
              { label: '草稿', value: 'DR' },
              { label: '已完成', value: 'CO' },
              { label: '已关闭', value: 'CL' },
              { label: '已作废', value: 'VO' },
              { label: '已冲销', value: 'RE' },
            ]}
          />
          <Select
            allowClear
            placeholder="过账状态"
            style={{ width: 130 }}
            value={postedFilter}
            onChange={setPostedFilter}
            options={[
              { label: '已过账', value: 'Y' },
              { label: '未过账', value: 'N' },
              { label: '过账错误', value: 'e' },
            ]}
          />
          <Button icon={<ReloadOutlined />} onClick={fetchRows}>刷新</Button>
          <Permission required="accounting:invoice:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建发票</Button>
          </Permission>
        </Space>
      </div>

      <Card>
        <Table
          rowKey="id"
          columns={columns}
          dataSource={rows}
          loading={loading}
          pagination={{ pageSize: 20 }}
        />
      </Card>

      <Modal
        title={editing ? `编辑发票 ${editing.doc_no}` : '新建发票'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={handleSubmit}
        okText="保存"
        confirmLoading={saving}
        width={1040}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Space align="start" wrap style={{ width: '100%' }}>
            <Form.Item name="direction" label="发票方向" rules={[{ required: true, message: '请选择方向' }]}>
              <Select
                disabled={!!editing}
                style={{ width: 150 }}
                options={[
                  { label: '采购发票', value: 'purchase' },
                  { label: '销售发票', value: 'sales' },
                ]}
              />
            </Form.Item>
            <Form.Item name="doc_date" label="业务日期" rules={[{ required: true, message: '请选择日期' }]}>
              <DatePicker style={{ width: 160 }} />
            </Form.Item>
            <Form.Item name="partner" label="往来单位" rules={[{ required: true, message: '请选择往来单位' }]}>
              <Select
                showSearch
                optionFilterProp="label"
                options={partnerOptions}
                placeholder="供应商 / 客户"
                style={{ width: 200 }}
              />
            </Form.Item>
            <Form.Item name="schema" label="会计方案">
              <Select options={schemaOptions} allowClear placeholder="默认主账套" style={{ width: 180 }} />
            </Form.Item>
            <Form.Item name="currency" label="源币种">
              <Select options={currencyOptions} allowClear placeholder="默认本位币" style={{ width: 180 }} />
            </Form.Item>
            <Form.Item name="conversion_rate" label="折算汇率" tooltip="源币 → 本位币；本位币发票为 1">
              <InputNumber min={0.00000001} precision={8} style={{ width: 150 }} />
            </Form.Item>
            <Form.Item name="description" label="摘要">
              <Input style={{ width: 240 }} placeholder="发票摘要" />
            </Form.Item>
          </Space>

          <Form.List name="lines">
            {(fields, { add, remove }) => (
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
                  <strong>明细</strong>
                  <Button
                    size="small"
                    icon={<PlusOutlined />}
                    onClick={() => add({ quantity: 1, unit_price: 0, tax_rate: 0.13 })}
                  >
                    添加明细
                  </Button>
                </div>
                {fields.map((field, index) => (
                  <Space key={field.key} align="baseline" wrap style={{ marginBottom: 8 }}>
                    <span style={{ width: 28, display: 'inline-block', color: '#888' }}>{index + 1}</span>
                    <Form.Item
                      name={[field.name, 'product']}
                      rules={[{ required: true, message: '选择产品' }]}
                      style={{ marginBottom: 0 }}
                    >
                      <Select
                        showSearch
                        optionFilterProp="label"
                        options={productOptions}
                        placeholder="产品"
                        style={{ width: 220 }}
                      />
                    </Form.Item>
                    <Form.Item name={[field.name, 'quantity']} style={{ marginBottom: 0 }}>
                      <InputNumber min={0.0001} precision={4} placeholder="数量" style={{ width: 110 }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'unit_price']} style={{ marginBottom: 0 }}>
                      <InputNumber min={0} precision={2} placeholder="不含税单价" style={{ width: 130 }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'tax_rate']} style={{ marginBottom: 0 }}>
                      <InputNumber min={0} max={0.99} precision={4} placeholder="税率" style={{ width: 100 }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'description']} style={{ marginBottom: 0 }}>
                      <Input placeholder="行摘要" style={{ width: 180 }} />
                    </Form.Item>
                    <Button
                      size="small"
                      danger
                      icon={<DeleteOutlined />}
                      disabled={fields.length <= 1}
                      onClick={() => remove(field.name)}
                    />
                  </Space>
                ))}
                <div style={{ textAlign: 'right', marginTop: 4 }}>
                  <Space size="large">
                    <span>不含税：<strong>{totals.net.toFixed(2)}</strong></span>
                    <span>税额：<strong>{totals.tax.toFixed(2)}</strong></span>
                    <span>价税合计：<strong>{(totals.net + totals.tax).toFixed(2)}</strong></span>
                  </Space>
                </div>
              </div>
            )}
          </Form.List>
        </Form>
      </Modal>
    </div>
  );
};

export default InvoiceManagement;
