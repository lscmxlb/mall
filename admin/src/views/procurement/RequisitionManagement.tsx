import React, { useEffect, useState } from 'react';
import {
  Button, DatePicker, Drawer, Form, Input, InputNumber, Modal, Popconfirm, Select,
  Space, Table, message,
} from 'antd';
import {
  EditOutlined, EyeOutlined, PlusOutlined, ReloadOutlined,
  SendOutlined, StopOutlined, SwapOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { StatusTag, money } from '../../components/m3/common';
import { SkuSelect, useWarehouses } from '../../views/warehouse/common';
import { requisitionApi } from '../../services/m3Api';
import { partnerApi, uomApi } from '../../services/api';

const STATUS_OPTIONS = [
  { label: '草稿', value: 'draft' },
  { label: '已提交', value: 'submitted' },
  { label: '已批准', value: 'approved' },
  { label: '已转采购单', value: 'converted' },
  { label: '已取消', value: 'cancelled' },
];

const RequisitionManagement: React.FC = () => {
  const warehouses = useWarehouses();
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [keyword, setKeyword] = useState('');
  const [suppliers, setSuppliers] = useState<any[]>([]);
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
      const res = await requisitionApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载采购申请失败');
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
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ items: [{ quantity: 1, estimated_price: 0 }], required_date: undefined });
    setModalOpen(true);
  };

  const openEdit = async (record: any) => {
    try {
      const res = await requisitionApi.detail(record.id);
      const data = res.data;
      setEditing(data);
      form.resetFields();
      form.setFieldsValue({
        warehouse_id: data.warehouse,
        partner_id: data.partner,
        required_date: data.required_date ? dayjs(data.required_date) : undefined,
        note: data.note,
        items: (data.lines || []).map((l: any) => ({
          sku_id: l.sku,
          quantity: Number(l.quantity),
          estimated_price: Number(l.estimated_price || 0),
          uom_id: l.uom,
          note: l.note,
        })),
      });
      setModalOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载申请失败');
    }
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    const payload = {
      warehouse_id: values.warehouse_id,
      partner_id: values.partner_id,
      required_date: values.required_date ? dayjs(values.required_date).format('YYYY-MM-DD') : null,
      note: values.note || '',
      items: (values.items || []).map((it: any) => ({
        sku_id: it.sku_id,
        quantity: it.quantity,
        estimated_price: it.estimated_price || 0,
        uom_id: it.uom_id || null,
        note: it.note || '',
      })),
    };
    try {
      if (editing) {
        await requisitionApi.update(editing.id, payload);
        message.success('采购申请已更新');
      } else {
        await requisitionApi.create(payload);
        message.success('采购申请已创建');
      }
      setModalOpen(false);
      load(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const doSubmit = async (record: any) => {
    try {
      const res = await requisitionApi.submit(record.id);
      message.success(res.data?.status === 'approved' ? '已提交并批准' : '已提交审批');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '提交失败');
    }
  };

  const doCancel = async (record: any) => {
    try {
      await requisitionApi.cancel(record.id);
      message.success('已取消');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '取消失败');
    }
  };

  const openDetail = async (record: any) => {
    try {
      const res = await requisitionApi.detail(record.id);
      setDetail(res.data);
      setDetailOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const openConvert = (record: any) => {
    setConvertTarget(record);
    convertForm.resetFields();
    convertForm.setFieldsValue({ partner_id: record.partner, warehouse_id: record.warehouse });
    setConvertOpen(true);
  };

  const submitConvert = async () => {
    const values = await convertForm.validateFields();
    try {
      const res = await requisitionApi.convert(convertTarget.id, {
        partner_id: values.partner_id,
        warehouse_id: values.warehouse_id,
        note: values.note || '',
      });
      message.success(`已转采购单 ${res.data?.code || ''}`);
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
          <h2 style={{ margin: 0 }}>采购申请</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            提交后按审批策略批准；批准后可整单转采购订单
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          <Permission required="procurement:requisition:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增申请</Button>
          </Permission>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 220 }}
          placeholder="搜索单号/申请人"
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
          { title: '申请单号', dataIndex: 'code', width: 160 },
          {
            title: '状态', dataIndex: 'status', width: 120,
            render: (v: string, r: any) => <StatusTag status={v} display={r.status_display} />,
          },
          { title: '申请人', dataIndex: 'requester_name', width: 110 },
          { title: '供应商', dataIndex: 'partner_name', width: 150, render: (v: string) => v || '-' },
          { title: '仓库', dataIndex: 'warehouse_name', width: 130, render: (v: string) => v || '-' },
          { title: '需求日期', dataIndex: 'required_date', width: 120, render: (v: string) => v || '-' },
          { title: '明细数', dataIndex: 'item_count', width: 80, render: (v: any) => v ?? '-' },
          { title: '预估金额', dataIndex: 'total_estimated_amount', width: 130, render: (v: any) => money(v) },
          { title: '采购单', dataIndex: 'purchase_order_code', width: 150, render: (v: string) => v || '-' },
          {
            title: '操作', key: 'action', width: 300,
            render: (_: any, record: any) => (
              <Space size={0} wrap>
                <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
                {record.status === 'draft' && (
                  <>
                    <Permission required="procurement:requisition:update">
                      <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
                    </Permission>
                    <Permission required="procurement:requisition:submit">
                      <Popconfirm title="提交该采购申请？" onConfirm={() => doSubmit(record)}>
                        <Button type="link" size="small" icon={<SendOutlined />}>提交</Button>
                      </Popconfirm>
                    </Permission>
                  </>
                )}
                {record.status === 'approved' && (
                  <Permission required="procurement:requisition:convert">
                    <Button type="link" size="small" icon={<SwapOutlined />} onClick={() => openConvert(record)}>转采购单</Button>
                  </Permission>
                )}
                {['draft', 'submitted', 'approved'].includes(record.status) && (
                  <Permission required="procurement:requisition:cancel">
                    <Popconfirm title="取消该采购申请？" onConfirm={() => doCancel(record)}>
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
        title={editing ? '编辑采购申请' : '新增采购申请'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={submitForm}
        width={1000}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr', gap: '0 12px' }}>
            <Form.Item name="warehouse_id" label="仓库">
              <Select
                allowClear
                showSearch
                optionFilterProp="label"
                options={warehouses.map((w: any) => ({ label: w.name, value: w.id }))}
              />
            </Form.Item>
            <Form.Item name="partner_id" label="供应商">
              <Select
                allowClear
                showSearch
                optionFilterProp="label"
                options={suppliers.map((p: any) => ({ label: p.name, value: p.id }))}
              />
            </Form.Item>
            <Form.Item name="required_date" label="需求日期">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="note" label="备注">
              <Input />
            </Form.Item>
          </div>

          <Form.List name="items">
            {(fields, { add, remove }) => (
              <div>
                <div style={{ marginBottom: 8, fontWeight: 500 }}>申请明细</div>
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
                      title: '数量', key: 'quantity', width: 130,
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
                      title: '单位', key: 'uom', width: 130,
                      render: (_: any, field: any) => (
                        <Form.Item name={[field.name, 'uom_id']} style={{ marginBottom: 0 }}>
                          <Select
                            allowClear
                            showSearch
                            optionFilterProp="label"
                            placeholder="基本单位"
                            options={uoms.map((u: any) => ({ label: `${u.name}（${u.symbol || ''}）`, value: u.id }))}
                          />
                        </Form.Item>
                      ),
                    },
                    {
                      title: '预估单价', key: 'estimated_price', width: 140,
                      render: (_: any, field: any) => (
                        <Form.Item name={[field.name, 'estimated_price']} style={{ marginBottom: 0 }}>
                          <InputNumber min={0} precision={6} style={{ width: '100%' }} />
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
                        <Button type="link" danger onClick={() => remove(field.name)}>删除</Button>
                      ),
                    },
                  ]}
                />
                <Button type="dashed" block style={{ marginTop: 8 }} onClick={() => add({ quantity: 1, estimated_price: 0 })}>
                  + 添加明细
                </Button>
              </div>
            )}
          </Form.List>
        </Form>
      </Modal>

      <Drawer
        title={`采购申请 ${detail?.code || ''}`}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={820}
      >
        {detail && (
          <>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginBottom: 16 }}>
              <div>状态：<StatusTag status={detail.status} display={detail.status_display} /></div>
              <div>申请人：{detail.requester_name || '-'}</div>
              <div>供应商：{detail.partner_name || '-'}</div>
              <div>仓库：{detail.warehouse_name || '-'}</div>
              <div>需求日期：{detail.required_date || '-'}</div>
              <div>预估金额：{money(detail.total_estimated_amount)}</div>
              <div>采购单：{detail.purchase_order_code || '-'}</div>
              <div>备注：{detail.note || '-'}</div>
            </div>
            <Table
              rowKey="id"
              dataSource={detail.lines || []}
              pagination={false}
              size="small"
              columns={[
                { title: 'SKU', dataIndex: 'sku_code', width: 130 },
                { title: '商品', dataIndex: 'product_title' },
                { title: '数量', dataIndex: 'quantity', width: 100 },
                { title: '单位', dataIndex: 'uom_symbol', width: 80, render: (v: string) => v || '-' },
                { title: '预估单价', dataIndex: 'estimated_price', width: 120, render: (v: any) => money(v) },
                { title: '金额', dataIndex: 'amount', width: 130, render: (v: any) => money(v) },
                { title: '备注', dataIndex: 'note', render: (v: string) => v || '-' },
              ]}
            />
          </>
        )}
      </Drawer>

      <Modal
        title="转采购单"
        open={convertOpen}
        onCancel={() => setConvertOpen(false)}
        onOk={submitConvert}
        destroyOnClose
      >
        <Form form={convertForm} layout="vertical">
          <Form.Item name="partner_id" label="供应商" rules={[{ required: true, message: '请选择供应商' }]}>
            <Select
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
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default RequisitionManagement;