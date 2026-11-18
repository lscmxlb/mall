import React, { useEffect, useState } from 'react';
import {
  Alert, Button, DatePicker, Descriptions, Drawer, Form, Input, InputNumber, Modal,
  Popconfirm, Select, Space, Table, Tag, message,
} from 'antd';
import {
  EyeOutlined, PlusOutlined, ReloadOutlined, SendOutlined,
  StopOutlined, SwapOutlined, TrophyOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { CurrencySelect, StatusTag, money } from '../../components/m3/common';
import { SkuSelect, useWarehouses } from '../../views/warehouse/common';
import { rfqApi, requisitionApi } from '../../services/m3Api';
import { partnerApi, uomApi } from '../../services/api';

const STATUS_OPTIONS = [
  { label: '草稿', value: 'draft' },
  { label: '询价中', value: 'sent' },
  { label: '已授标', value: 'awarded' },
  { label: '已转采购单', value: 'converted' },
  { label: '已取消', value: 'cancelled' },
];

const RfqManagement: React.FC = () => {
  const warehouses = useWarehouses();
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [keyword, setKeyword] = useState('');
  const [suppliers, setSuppliers] = useState<any[]>([]);
  const [uoms, setUoms] = useState<any[]>([]);
  const [requisitions, setRequisitions] = useState<any[]>([]);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);

  const [responseOpen, setResponseOpen] = useState(false);
  const [responseTarget, setResponseTarget] = useState<any>(null);
  const [responseForm] = Form.useForm();

  const [compareOpen, setCompareOpen] = useState(false);
  const [compareData, setCompareData] = useState<any>(null);

  const load = async (p = 1, f = filters, q = keyword) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await rfqApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载询价单失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load(1);
    partnerApi.list({ type: 'supplier', is_active: 'true', page_size: 200 })
      .then((res: any) => setSuppliers(res.data?.results || []))
      .catch(() => {});
    uomApi.list({ is_active: 'true' })
      .then((res: any) => setUoms(res.data?.results || []))
      .catch(() => {});
    requisitionApi.list({ status: 'approved', page_size: 200 })
      .then((res: any) => setRequisitions(res.data?.results || []))
      .catch(() => {});
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ lines: [{ quantity: 1, target_price: 0 }] });
    setModalOpen(true);
  };

  const openEdit = async (record: any) => {
    try {
      const res = await rfqApi.detail(record.id);
      const data = res.data;
      setEditing(data);
      form.resetFields();
      form.setFieldsValue({
        requisition_id: data.requisition || undefined,
        supplier_ids: (data.invites || []).map((i: any) => i.partner),
        warehouse_id: data.warehouse,
        currency_id: data.currency,
        due_date: data.due_date ? dayjs(data.due_date) : undefined,
        note: data.note,
        lines: (data.lines || []).map((l: any) => ({
          sku_id: l.sku,
          quantity: Number(l.quantity),
          uom_id: l.uom,
          target_price: Number(l.target_price || 0),
          required_date: l.required_date ? dayjs(l.required_date) : undefined,
          note: l.note,
        })),
      });
      setModalOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载询价单失败');
    }
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    const payload = {
      requisition_id: values.requisition_id || null,
      supplier_ids: values.supplier_ids || [],
      warehouse_id: values.warehouse_id || null,
      currency_id: values.currency_id || null,
      due_date: values.due_date ? dayjs(values.due_date).format('YYYY-MM-DD') : null,
      note: values.note || '',
      lines: (values.lines || []).map((l: any) => ({
        sku_id: l.sku_id,
        quantity: l.quantity,
        uom_id: l.uom_id || null,
        target_price: l.target_price || null,
        required_date: l.required_date ? dayjs(l.required_date).format('YYYY-MM-DD') : null,
        note: l.note || '',
      })),
    };
    try {
      if (editing) {
        await rfqApi.update(editing.id, payload);
        message.success('询价单已更新');
      } else {
        await rfqApi.create(payload);
        message.success('询价单已创建');
      }
      setModalOpen(false);
      load(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const openDetail = async (record: any) => {
    try {
      const res = await rfqApi.detail(record.id);
      setDetail(res.data);
      setDetailOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const doSend = async (record: any) => {
    try {
      await rfqApi.send(record.id);
      message.success('询价已发出');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '发出失败');
    }
  };

  const doCancel = async (record: any) => {
    try {
      await rfqApi.cancel(record.id);
      message.success('已取消');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '取消失败');
    }
  };

  const openResponse = (record: any) => {
    setResponseTarget(record);
    responseForm.resetFields();
    responseForm.setFieldsValue({
      items: (record.lines || []).map((l: any) => ({
        rfq_line_id: l.id,
        sku: l.sku_code,
        quantity: Number(l.quantity),
        unit_price: Number(l.target_price || 0),
        lead_time_days: 0,
        tiers: [],
      })),
    });
    setResponseOpen(true);
  };

  const submitResponse = async () => {
    const values = await responseForm.validateFields();
    const payload = {
      partner_id: values.partner_id,
      valid_until: values.valid_until ? dayjs(values.valid_until).format('YYYY-MM-DD') : null,
      note: values.note || '',
      items: (values.items || []).map((it: any) => ({
        rfq_line_id: it.rfq_line_id,
        unit_price: it.unit_price,
        quantity: it.quantity,
        lead_time_days: it.lead_time_days || 0,
        note: it.note || '',
        tiers: (it.tiers || [])
          .filter((t: any) => t && t.min_quantity !== undefined && t.min_quantity !== null
            && t.unit_price !== undefined && t.unit_price !== null)
          .map((t: any) => ({
            min_quantity: t.min_quantity,
            max_quantity: t.max_quantity ?? null,
            unit_price: t.unit_price,
            lead_time_days: t.lead_time_days || 0,
            note: t.note || '',
          })),
      })),
    };
    try {
      await rfqApi.recordResponse(responseTarget.id, payload);
      message.success('报价已录入');
      setResponseOpen(false);
      if (detail?.id === responseTarget.id) openDetail({ id: responseTarget.id });
      load(page);
    } catch (e: any) {
      message.error(e?.message || '录入失败');
    }
  };

  const submitResponseDoc = async (rfqId: number, responseId: number) => {
    try {
      await rfqApi.submitResponse(rfqId, responseId);
      message.success('报价已提交');
      openDetail({ id: rfqId });
      load(page);
    } catch (e: any) {
      message.error(e?.message || '提交失败');
    }
  };

  const openCompare = async (record: any) => {
    try {
      const res = await rfqApi.compare(record.id);
      setCompareData(res.data);
      setCompareOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载比价失败');
    }
  };

  const doAward = async (rfqId: number, responseId: number) => {
    try {
      await rfqApi.award(rfqId, responseId);
      message.success('已授标');
      setCompareOpen(false);
      load(page);
    } catch (e: any) {
      message.error(e?.message || '授标失败');
    }
  };

  const doConvert = async (record: any) => {
    try {
      const res = await rfqApi.convert(record.id, {});
      message.success(`已转采购单 ${res.data?.purchase_order_code || ''}`);
      load(page);
    } catch (e: any) {
      message.error(e?.message || '转单失败');
    }
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>询价单</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            邀请供应商 → 录入报价 → 比价 → 授标 → 转采购订单
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          <Permission required="procurement:rfq:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建询价</Button>
          </Permission>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 220 }}
          placeholder="搜索询价单号"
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
          { title: '询价单号', dataIndex: 'code', width: 160 },
          {
            title: '状态', dataIndex: 'status', width: 110,
            render: (v: string, r: any) => <StatusTag status={v} display={r.status_display} />,
          },
          { title: '采购申请', dataIndex: 'requisition_code', width: 150, render: (v: string) => v || '-' },
          { title: '报价数', dataIndex: 'response_count', width: 80 },
          { title: '明细数', dataIndex: 'item_count', width: 80 },
          { title: '截止日期', dataIndex: 'due_date', width: 120, render: (v: string) => v || '-' },
          { title: '中标供应商', dataIndex: 'awarded_partner_name', width: 160, render: (v: string) => v || '-' },
          { title: '采购单', dataIndex: 'purchase_order_code', width: 150, render: (v: string) => v || '-' },
          {
            title: '操作', key: 'action', width: 360,
            render: (_: any, record: any) => (
              <Space size={0} wrap>
                <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
                {record.status === 'draft' && (
                  <Permission required="procurement:rfq:update">
                    <Button type="link" size="small" onClick={() => openEdit(record)}>编辑</Button>
                  </Permission>
                )}
                {record.status === 'draft' && (
                  <Permission required="procurement:rfq:send">
                    <Popconfirm title="确认发出询价？" onConfirm={() => doSend(record)}>
                      <Button type="link" size="small" icon={<SendOutlined />}>发出</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {record.status === 'sent' && (
                  <>
                    <Permission required="procurement:rfq:respond">
                      <Button type="link" size="small" onClick={() => openResponse(record)}>录入报价</Button>
                    </Permission>
                    <Button type="link" size="small" icon={<SwapOutlined />} onClick={() => openCompare(record)}>比价</Button>
                  </>
                )}
                {record.status === 'awarded' && (
                  <Permission required="procurement:rfq:convert">
                    <Button type="link" size="small" icon={<SwapOutlined />} onClick={() => doConvert(record)}>转采购单</Button>
                  </Permission>
                )}
                {['draft', 'sent', 'awarded'].includes(record.status) && (
                  <Permission required="procurement:rfq:cancel">
                    <Popconfirm title="取消该询价单？" onConfirm={() => doCancel(record)}>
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
        title={editing ? '编辑询价单' : '新建询价单'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={submitForm}
        width={1100}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr', gap: '0 12px' }}>
            <Form.Item name="requisition_id" label="关联采购申请（可选）">
              <Select
                allowClear
                showSearch
                optionFilterProp="label"
                placeholder="已批准申请，明细可自动带入"
                options={requisitions.map((r: any) => ({ label: `${r.code}（${r.requester_name}）`, value: r.id }))}
              />
            </Form.Item>
            <Form.Item name="supplier_ids" label="邀请供应商" rules={[{ required: true, message: '请选择供应商' }]}>
              <Select
                mode="multiple"
                showSearch
                optionFilterProp="label"
                options={suppliers.map((p: any) => ({ label: p.name, value: p.id }))}
              />
            </Form.Item>
            <Form.Item name="warehouse_id" label="收货仓库">
              <Select
                allowClear
                showSearch
                optionFilterProp="label"
                options={warehouses.map((w: any) => ({ label: w.name, value: w.id }))}
              />
            </Form.Item>
            <Form.Item name="due_date" label="报价截止日期">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 12px' }}>
            <Form.Item name="currency_id" label="币种（可选）">
              <CurrencySelect />
            </Form.Item>
            <Form.Item name="note" label="备注">
              <Input />
            </Form.Item>
          </div>

          <Alert
            type="info"
            showIcon
            style={{ marginBottom: 8 }}
            message="关联采购申请且明细留空时，将自动带入申请明细"
          />
          <Form.List name="lines">
            {(fields, { add, remove }) => (
              <div>
                <div style={{ marginBottom: 8, fontWeight: 500 }}>询价明细</div>
                <Table
                  dataSource={fields}
                  rowKey="key"
                  pagination={false}
                  size="small"
                  columns={[
                    {
                      title: 'SKU', key: 'sku',
                      render: (_: any, field: any) => (
                        <Form.Item
                          name={[field.name, 'sku_id']}
                          rules={[{ required: true, message: '请选择 SKU' }]}
                          style={{ marginBottom: 0 }}
                        >
                          <SkuSelect />
                        </Form.Item>
                      ),
                    },
                    {
                      title: '数量', key: 'quantity', width: 120,
                      render: (_: any, field: any) => (
                        <Form.Item
                          name={[field.name, 'quantity']}
                          rules={[{ required: true, message: '请填写数量' }]}
                          style={{ marginBottom: 0 }}
                        >
                          <InputNumber min={0.0001} style={{ width: '100%' }} />
                        </Form.Item>
                      ),
                    },
                    {
                      title: '单位', key: 'uom', width: 120,
                      render: (_: any, field: any) => (
                        <Form.Item name={[field.name, 'uom_id']} style={{ marginBottom: 0 }}>
                          <Select
                            allowClear
                            showSearch
                            optionFilterProp="label"
                            options={uoms.map((u: any) => ({ label: `${u.name}（${u.symbol || ''}）`, value: u.id }))}
                          />
                        </Form.Item>
                      ),
                    },
                    {
                      title: '目标价', key: 'target_price', width: 130,
                      render: (_: any, field: any) => (
                        <Form.Item name={[field.name, 'target_price']} style={{ marginBottom: 0 }}>
                          <InputNumber min={0} precision={6} style={{ width: '100%' }} />
                        </Form.Item>
                      ),
                    },
                    {
                      title: '需求日期', key: 'required_date', width: 150,
                      render: (_: any, field: any) => (
                        <Form.Item name={[field.name, 'required_date']} style={{ marginBottom: 0 }}>
                          <DatePicker style={{ width: '100%' }} />
                        </Form.Item>
                      ),
                    },
                    {
                      title: '备注', key: 'note',
                      render: (_: any, field: any) => (
                        <Form.Item name={[field.name, 'note']} style={{ marginBottom: 0 }}>
                          <Input />
                        </Form.Item>
                      ),
                    },
                    {
                      title: '', key: 'op', width: 60,
                      render: (_: any, field: any) => (
                        <Button type="link" danger onClick={() => remove(field.name)}>删</Button>
                      ),
                    },
                  ]}
                />
                <Button type="dashed" block style={{ marginTop: 8 }} onClick={() => add({ quantity: 1, target_price: 0 })}>
                  + 添加明细
                </Button>
              </div>
            )}
          </Form.List>
        </Form>
      </Modal>

      <Drawer
        title={`询价单 ${detail?.code || ''}`}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={920}
      >
        {detail && (
          <>
            <Descriptions bordered size="small" column={3} style={{ marginBottom: 16 }}>
              <Descriptions.Item label="状态">
                <StatusTag status={detail.status} display={detail.status_display} />
              </Descriptions.Item>
              <Descriptions.Item label="采购申请">{detail.requisition_code || '-'}</Descriptions.Item>
              <Descriptions.Item label="截止日期">{detail.due_date || '-'}</Descriptions.Item>
              <Descriptions.Item label="仓库">{detail.warehouse_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="中标供应商">{detail.awarded_partner_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="采购单">{detail.purchase_order_code || '-'}</Descriptions.Item>
            </Descriptions>

            <h4>询价明细</h4>
            <Table
              rowKey="id"
              dataSource={detail.lines || []}
              pagination={false}
              size="small"
              style={{ marginBottom: 16 }}
              columns={[
                { title: 'SKU', dataIndex: 'sku_code', width: 130 },
                { title: '商品', dataIndex: 'product_title' },
                { title: '数量', dataIndex: 'quantity', width: 90 },
                { title: '单位', dataIndex: 'uom_symbol', width: 70, render: (v: string) => v || '-' },
                { title: '目标价', dataIndex: 'target_price', width: 110, render: (v: any) => money(v) },
                { title: '报价数', dataIndex: 'quote_count', width: 80 },
              ]}
            />

            <h4>受邀供应商</h4>
            <div style={{ marginBottom: 16 }}>
              <Space wrap>
                {(detail.invites || []).map((i: any) => <Tag key={i.id}>{i.partner_name}</Tag>)}
              </Space>
            </div>

            <h4>供应商报价</h4>
            <Table
              rowKey="id"
              dataSource={detail.responses || []}
              pagination={false}
              size="small"
              expandable={{
                rowExpandable: (r: any) => (r.lines || []).length > 0,
                expandedRowRender: (r: any) => (
                  <Table
                    dataSource={r.lines || []}
                    rowKey="id"
                    pagination={false}
                    size="small"
                    columns={[
                      { title: 'SKU', dataIndex: 'sku_code', width: 130 },
                      { title: '数量', dataIndex: 'quantity', width: 90 },
                      { title: '基础单价', dataIndex: 'unit_price', width: 110, render: (v: any) => money(v) },
                      { title: '金额', dataIndex: 'amount', width: 110, render: (v: any) => money(v) },
                      {
                        title: '阶梯价', key: 'tiers',
                        render: (_: any, line: any) => ((line.tiers || []).length ? (
                          <Space wrap size={4}>
                            {(line.tiers || []).map((t: any) => (
                              <Tag key={t.id}>
                                {`${Number(t.min_quantity)}~${t.max_quantity ? Number(t.max_quantity) : '∞'}：${money(t.unit_price)}`}
                              </Tag>
                            ))}
                          </Space>
                        ) : '-'),
                      },
                      { title: '交期(天)', dataIndex: 'lead_time_days', width: 90 },
                    ]}
                  />
                ),
              }}
              columns={[
                { title: '供应商', dataIndex: 'partner_name', width: 160 },
                { title: '状态', dataIndex: 'status', width: 100, render: (v: string, r: any) => <StatusTag status={v} display={r.status_display} /> },
                { title: '报价总额', dataIndex: 'total_amount', width: 130, render: (v: any) => money(v) },
                { title: '有效期至', dataIndex: 'valid_until', width: 120, render: (v: string) => v || '-' },
                {
                  title: '操作', key: 'action', width: 180,
                  render: (_: any, r: any) => (
                    <Space size={0}>
                      {r.status === 'draft' && (
                        <Permission required="procurement:rfq:respond">
                          <Button type="link" size="small" onClick={() => submitResponseDoc(detail.id, r.id)}>提交报价</Button>
                        </Permission>
                      )}
                      {['sent', 'awarded'].includes(detail.status) && r.status === 'submitted' && (
                        <Permission required="procurement:rfq:award">
                          <Popconfirm title={`确定授标给 ${r.partner_name}？`} onConfirm={() => doAward(detail.id, r.id)}>
                            <Button type="link" size="small" icon={<TrophyOutlined />}>授标</Button>
                          </Popconfirm>
                        </Permission>
                      )}
                    </Space>
                  ),
                },
              ]}
            />
          </>
        )}
      </Drawer>

      <Modal
        title="录入供应商报价"
        open={responseOpen}
        onCancel={() => setResponseOpen(false)}
        onOk={submitResponse}
        width={1180}
        destroyOnClose
      >
        <Form form={responseForm} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 2fr', gap: '0 12px' }}>
            <Form.Item name="partner_id" label="供应商" rules={[{ required: true, message: '请选择供应商' }]}>
              <Select
                showSearch
                optionFilterProp="label"
                options={suppliers.map((p: any) => ({ label: p.name, value: p.id }))}
              />
            </Form.Item>
            <Form.Item name="valid_until" label="报价有效期">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="note" label="备注">
              <Input />
            </Form.Item>
          </div>
          <Form.List name="items">
            {(fields) => (
              <Table
                dataSource={fields}
                rowKey="key"
                pagination={false}
                size="small"
                columns={[
                  {
                    title: 'SKU', key: 'sku', width: 140,
                    render: (_: any, field: any) => (
                      <Form.Item name={[field.name, 'sku']} style={{ marginBottom: 0 }}>
                        <Input disabled />
                      </Form.Item>
                    ),
                  },
                  {
                    title: '数量', key: 'quantity', width: 120,
                    render: (_: any, field: any) => (
                      <Form.Item name={[field.name, 'quantity']} style={{ marginBottom: 0 }}>
                        <InputNumber min={0} style={{ width: '100%' }} />
                      </Form.Item>
                    ),
                  },
                  {
                    title: '单价', key: 'unit_price', width: 140,
                    render: (_: any, field: any) => (
                      <Form.Item
                        name={[field.name, 'unit_price']}
                        rules={[{ required: true, message: '请填写单价' }]}
                        style={{ marginBottom: 0 }}
                      >
                        <InputNumber min={0} precision={6} style={{ width: '100%' }} />
                      </Form.Item>
                    ),
                  },
                  {
                    title: '阶梯价（起订/截止/单价）', key: 'tiers', width: 330,
                    render: (_: any, field: any) => (
                      <Form.List name={[field.name, 'tiers']}>
                        {(tierFields, { add, remove }) => (
                          <div>
                            {tierFields.map((tf) => (
                              <Space key={tf.key} size={4} style={{ marginBottom: 4 }} align="baseline">
                                <Form.Item name={[tf.name, 'min_quantity']} style={{ marginBottom: 0 }}>
                                  <InputNumber min={0.0001} placeholder="起订" style={{ width: 70 }} />
                                </Form.Item>
                                <Form.Item name={[tf.name, 'max_quantity']} style={{ marginBottom: 0 }}>
                                  <InputNumber min={0} placeholder="截止" style={{ width: 70 }} />
                                </Form.Item>
                                <Form.Item name={[tf.name, 'unit_price']} style={{ marginBottom: 0 }}>
                                  <InputNumber min={0} precision={6} placeholder="单价" style={{ width: 90 }} />
                                </Form.Item>
                                <Button type="link" danger size="small" onClick={() => remove(tf.name)}>删</Button>
                              </Space>
                            ))}
                            <Button
                              type="dashed" size="small"
                              onClick={() => add({ min_quantity: 1 })}
                            >
                              + 阶梯
                            </Button>
                          </div>
                        )}
                      </Form.List>
                    ),
                  },
                  {
                    title: '交期(天)', key: 'lead_time_days', width: 110,
                    render: (_: any, field: any) => (
                      <Form.Item name={[field.name, 'lead_time_days']} style={{ marginBottom: 0 }}>
                        <InputNumber min={0} style={{ width: '100%' }} />
                      </Form.Item>
                    ),
                  },
                  {
                    title: '备注', key: 'note',
                    render: (_: any, field: any) => (
                      <Form.Item name={[field.name, 'note']} style={{ marginBottom: 0 }}>
                        <Input />
                      </Form.Item>
                    ),
                  },
                ]}
              />
            )}
          </Form.List>
        </Form>
      </Modal>

      <Drawer
        title={`比价 · ${compareData?.rfq_code || ''}`}
        open={compareOpen}
        onClose={() => setCompareOpen(false)}
        width={960}
      >
        {(compareData?.lines || []).map((row: any) => (
          <div key={row.line.id} style={{ marginBottom: 20 }}>
            <div style={{ fontWeight: 500, marginBottom: 6 }}>
              {row.line.sku_code} · {row.line.product_title} · 数量 {row.line.quantity}
            </div>
            <Table
              rowKey={(r: any) => String(r.response_id)}
              dataSource={row.quotes || []}
              size="small"
              pagination={false}
              columns={[
                { title: '供应商', dataIndex: 'partner_name' },
                { title: '基础单价', dataIndex: 'unit_price', render: (v: any) => money(v) },
                {
                  title: '适用单价', dataIndex: 'effective_unit_price',
                  render: (v: any, r: any) => (
                    <span style={{ fontWeight: r.is_best ? 600 : 400, color: r.is_best ? '#389e0d' : undefined }}>
                      {money(v)}
                    </span>
                  ),
                },
                { title: '需求数量', dataIndex: 'demand_quantity' },
                { title: '对比金额', dataIndex: 'amount', render: (v: any) => money(v) },
                {
                  title: '阶梯明细', key: 'tiers',
                  render: (_: any, r: any) => ((r.tiers || []).length ? (
                    <Space wrap size={4}>
                      {(r.tiers || []).map((t: any, i: number) => (
                        <Tag key={i}>
                          {`${Number(t.min_quantity)}~${t.max_quantity ? Number(t.max_quantity) : '∞'}：${money(t.unit_price)}`}
                        </Tag>
                      ))}
                    </Space>
                  ) : '-'),
                },
                { title: '交期(天)', dataIndex: 'lead_time_days' },
                {
                  title: '最低价', dataIndex: 'is_best',
                  render: (v: boolean) => (v ? <Tag color="green">最优</Tag> : '-'),
                },
                {
                  title: '操作', key: 'action', width: 180,
                  render: (_: any, r: any) => (
                    <Permission required="procurement:rfq:award">
                      <Popconfirm title={`授标给 ${r.partner_name}？`} onConfirm={() => doAward(compareData.rfq_id, r.response_id)}>
                        <Button type="link" size="small" icon={<TrophyOutlined />}>授标</Button>
                      </Popconfirm>
                    </Permission>
                  ),
                },
              ]}
            />
          </div>
        ))}
      </Drawer>
    </div>
  );
};

export default RfqManagement;