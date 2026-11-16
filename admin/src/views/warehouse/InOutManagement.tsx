import React, { useEffect, useState } from 'react';
import {
  Table, Button, Modal, Form, Input, InputNumber, message, Tag, Select, Space,
  DatePicker, Drawer, Descriptions,
} from 'antd';
import { PlusOutlined, ReloadOutlined, CheckOutlined, StopOutlined, UndoOutlined, EyeOutlined, EditOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { warehouseApi, partnerApi } from '../../services/api';
import { SkuSelect, DocStatusTag, useWarehouses } from './common';

const { Option } = Select;

const IO_TYPES = [
  { value: 'purchase_receipt', label: '采购入库' },
  { value: 'sales_issue', label: '销售出库' },
  { value: 'customer_return', label: '客户退货' },
  { value: 'supplier_return', label: '供应商退货' },
  { value: 'other_receipt', label: '其他入库' },
  { value: 'other_issue', label: '其他出库' },
];
const RECEIPT_TYPES = ['purchase_receipt', 'customer_return', 'other_receipt'];

const InOutManagement: React.FC = () => {
  const warehouses = useWarehouses();
  const [data, setData] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState<Record<string, any>>({});

  const [partners, setPartners] = useState<any[]>([]);
  const [modalVisible, setModalVisible] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const [locators, setLocators] = useState<any[]>([]);
  const [rowLots, setRowLots] = useState<Record<string, any[]>>({});

  const [detail, setDetail] = useState<any>(null);
  const [detailVisible, setDetailVisible] = useState(false);

  const ioType = Form.useWatch('io_type', form);
  const warehouseId = Form.useWatch('warehouse_id', form);
  const isReceipt = RECEIPT_TYPES.includes(ioType);

  const fetchData = async (p = page) => {
    setLoading(true);
    try {
      const res = await warehouseApi.inouts({ page: p, page_size: 20, ...filters });
      setData(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载出入库单失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(1); }, [filters]);
  useEffect(() => {
    partnerApi.list({ page_size: 200 }).then((res) => setPartners(res.data?.results || [])).catch(() => {});
  }, []);
  useEffect(() => {
    if (!warehouseId) { setLocators([]); return; }
    warehouseApi.locators({ warehouse_id: warehouseId })
      .then((res) => setLocators(res.data?.results || [])).catch(() => setLocators([]));
  }, [warehouseId]);

  const loadLots = async (name: number, skuId?: number) => {
    if (!skuId) { setRowLots((prev) => ({ ...prev, [String(name)]: [] })); return; }
    try {
      const res = await warehouseApi.lots({ sku_id: skuId });
      setRowLots((prev) => ({ ...prev, [String(name)]: res.data?.results || [] }));
    } catch { /* 忽略 */ }
  };

  const openCreate = () => {
    setEditing(null);
    setRowLots({});
    form.resetFields();
    form.setFieldsValue({ io_type: 'purchase_receipt', doc_date: dayjs(), lines: [{ quantity: 1 }] });
    setModalVisible(true);
  };

  const openEdit = async (record: any) => {
    try {
      const res = await warehouseApi.inoutDetail(record.id);
      const doc = res.data;
      setEditing(doc);
      setRowLots({});
      form.resetFields();
      form.setFieldsValue({
        io_type: doc.io_type,
        warehouse_id: doc.warehouse,
        partner_id: doc.partner,
        doc_date: doc.doc_date ? dayjs(doc.doc_date) : undefined,
        source_doc: doc.source_doc,
        description: doc.description,
        lines: (doc.lines || []).map((line: any, idx: number) => {
          loadLots(idx, line.sku);
          return {
            sku_id: line.sku,
            quantity: line.quantity,
            unit_cost: line.unit_cost != null ? Number(line.unit_cost) : undefined,
            locator_id: line.locator,
            lot_id: line.lot,
            serial_no: line.serial_no,
            description: line.description,
          };
        }),
      });
      setModalVisible(true);
    } catch (e: any) {
      message.error(e?.message || '加载单据失败');
    }
  };

  const handleSubmit = async () => {
    const values = await form.validateFields();
    const payload = {
      io_type: values.io_type,
      warehouse_id: values.warehouse_id,
      partner_id: values.partner_id || null,
      doc_date: values.doc_date ? values.doc_date.format('YYYY-MM-DD') : undefined,
      source_doc: values.source_doc || '',
      description: values.description || '',
      lines: (values.lines || []).map((line: any) => ({
        sku_id: line.sku_id,
        quantity: line.quantity,
        unit_cost: line.unit_cost ?? null,
        locator_id: line.locator_id || null,
        lot_id: line.lot_id || null,
        serial_no: line.serial_no || '',
        description: line.description || '',
      })),
    };
    try {
      if (editing) {
        await warehouseApi.updateInout(editing.id, payload);
        message.success('出入库单已更新');
      } else {
        await warehouseApi.createInout(payload);
        message.success('出入库单已创建');
      }
      setModalVisible(false);
      fetchData(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const doAction = (record: any, action: string, label: string) => {
    Modal.confirm({
      title: `确认${label} ${record.doc_no}？`,
      onOk: async () => {
        try {
          if (action === 'complete') await warehouseApi.completeInout(record.id);
          else await warehouseApi.inoutAction(record.id, action);
          message.success(`${label}成功`);
          fetchData();
        } catch (e: any) {
          message.error(e?.message || `${label}失败`);
        }
      },
    });
  };

  const columns = [
    { title: '单据号', dataIndex: 'doc_no', key: 'doc_no' },
    { title: '类型', dataIndex: 'io_type_display', key: 'io_type_display' },
    { title: '业务日期', dataIndex: 'doc_date', key: 'doc_date' },
    { title: '仓库', dataIndex: 'warehouse_name', key: 'warehouse_name' },
    { title: '往来单位', dataIndex: 'partner_name', key: 'partner_name', render: (v: string) => v || '-' },
    { title: '数量', dataIndex: 'total_quantity', key: 'total_quantity' },
    {
      title: '状态', dataIndex: 'doc_status', key: 'doc_status',
      render: (v: string, r: any) => <DocStatusTag status={v} display={r.doc_status_display} />,
    },
    { title: '过账', dataIndex: 'posted', key: 'posted', render: (v: string) => (v && v !== 'N' ? <Tag color="green">已过账</Tag> : '-') },
    {
      title: '操作', key: 'action', width: 300,
      render: (_: any, record: any) => (
        <Space>
          <Button type="link" size="small" icon={<EyeOutlined />} onClick={async () => {
            const res = await warehouseApi.inoutDetail(record.id);
            setDetail(res.data);
            setDetailVisible(true);
          }}>详情</Button>
          {record.doc_status === 'DR' && (
            <>
              <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
              <Button type="link" size="small" icon={<CheckOutlined />} onClick={() => doAction(record, 'complete', '完成')}>完成</Button>
            </>
          )}
          {record.doc_status === 'CO' && (
            <>
              <Button type="link" size="small" danger icon={<StopOutlined />} onClick={() => doAction(record, 'void', '作废')}>作废</Button>
              <Button type="link" size="small" icon={<UndoOutlined />} onClick={() => doAction(record, 'reverse', '冲销')}>冲销</Button>
            </>
          )}
        </Space>
      ),
    },
  ];

  const lineColumns = [
    { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
    { title: '商品', dataIndex: 'product_name', key: 'product_name' },
    { title: '库位', dataIndex: 'locator_code', key: 'locator_code', render: (v: string) => v || '-' },
    { title: '批次', dataIndex: 'lot_code', key: 'lot_code', render: (v: string) => v || '-' },
    { title: '序列号', dataIndex: 'serial_no', key: 'serial_no', render: (v: string) => v || '-' },
    { title: '数量', dataIndex: 'quantity', key: 'quantity' },
    { title: '已入库/出库', dataIndex: 'confirmed_quantity', key: 'confirmed_quantity' },
    { title: '单位成本', dataIndex: 'unit_cost', key: 'unit_cost', render: (v: any) => (v != null ? Number(v).toFixed(2) : '-') },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>库存单据（出入库）</h2>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => fetchData()}>刷新</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增出入库单</Button>
        </Space>
      </div>

      <Space style={{ marginBottom: 12 }} wrap>
        <Input.Search allowClear placeholder="单据号" style={{ width: 180 }} onSearch={(v) => setFilters((f) => ({ ...f, doc_no: v || undefined }))} />
        <Select allowClear placeholder="单据类型" style={{ width: 150 }} onChange={(v) => setFilters((f) => ({ ...f, io_type: v }))}>
          {IO_TYPES.map((t) => <Option key={t.value} value={t.value}>{t.label}</Option>)}
        </Select>
        <Select allowClear placeholder="状态" style={{ width: 130 }} onChange={(v) => setFilters((f) => ({ ...f, doc_status: v }))}>
          <Option value="DR">草稿</Option>
          <Option value="CO">已完成</Option>
          <Option value="VO">已作废</Option>
          <Option value="RE">已冲销</Option>
        </Select>
        <Select allowClear placeholder="仓库" style={{ width: 170 }} onChange={(v) => setFilters((f) => ({ ...f, warehouse_id: v }))}>
          {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
        </Select>
      </Space>

      <Table
        columns={columns}
        dataSource={data}
        rowKey="id"
        loading={loading}
        pagination={{ current: page, pageSize: 20, total: count, onChange: (p) => fetchData(p) }}
      />

      <Modal
        title={editing ? `编辑出入库单 ${editing.doc_no}` : '新增出入库单'}
        open={modalVisible}
        onOk={handleSubmit}
        onCancel={() => setModalVisible(false)}
        width={1080}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Space size="large" wrap>
            <Form.Item name="io_type" label="单据类型" rules={[{ required: true }]}>
              <Select style={{ width: 170 }} disabled={!!editing}>
                {IO_TYPES.map((t) => <Option key={t.value} value={t.value}>{t.label}</Option>)}
              </Select>
            </Form.Item>
            <Form.Item name="warehouse_id" label="仓库" rules={[{ required: true, message: '请选择仓库' }]}>
              <Select style={{ width: 190 }} disabled={!!editing}>
                {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
              </Select>
            </Form.Item>
            <Form.Item name="partner_id" label="往来单位">
              <Select allowClear showSearch optionFilterProp="children" style={{ width: 200 }}>
                {partners.map((p: any) => <Option key={p.id} value={p.id}>{p.name}</Option>)}
              </Select>
            </Form.Item>
            <Form.Item name="doc_date" label="业务日期" rules={[{ required: true }]}>
              <DatePicker />
            </Form.Item>
            <Form.Item name="source_doc" label="来源单号">
              <Input style={{ width: 160 }} />
            </Form.Item>
          </Space>
          <Form.Item name="description" label="摘要">
            <Input />
          </Form.Item>

          <div style={{ fontWeight: 500, marginBottom: 8 }}>明细</div>
          <Form.List name="lines">
            {(fields, { add, remove }) => (
              <>
                {fields.map(({ key, name, ...rest }) => (
                  <Space key={key} style={{ display: 'flex', marginBottom: 8 }} align="baseline" wrap>
                    <Form.Item {...rest} name={[name, 'sku_id']} rules={[{ required: true, message: '请选择 SKU' }]} style={{ width: 300 }}>
                      <SkuSelect onChange={(v) => { loadLots(name, v); form.setFieldValue(['lines', name, 'lot_id'], undefined); }} />
                    </Form.Item>
                    <Form.Item {...rest} name={[name, 'quantity']} rules={[{ required: true, message: '数量' }]}>
                      <InputNumber min={1} precision={0} placeholder="数量" style={{ width: 100 }} />
                    </Form.Item>
                    <Form.Item {...rest} name={[name, 'locator_id']} style={{ width: 140 }}>
                      <Select allowClear placeholder="库位（默认）">
                        {locators.map((l: any) => <Option key={l.id} value={l.id}>{l.code}</Option>)}
                      </Select>
                    </Form.Item>
                    <Form.Item {...rest} name={[name, 'lot_id']} style={{ width: 150 }}>
                      <Select allowClear placeholder="批次" showSearch optionFilterProp="children">
                        {(rowLots[String(name)] || []).map((l: any) => <Option key={l.id} value={l.id}>{l.code}</Option>)}
                      </Select>
                    </Form.Item>
                    <Form.Item {...rest} name={[name, 'serial_no']} style={{ width: 150 }}>
                      <Input placeholder="序列号（逗号分隔）" />
                    </Form.Item>
                    {isReceipt && (
                      <Form.Item {...rest} name={[name, 'unit_cost']}>
                        <InputNumber min={0} precision={4} placeholder="单位成本" style={{ width: 120 }} />
                      </Form.Item>
                    )}
                    <Form.Item {...rest} name={[name, 'description']} style={{ width: 160 }}>
                      <Input placeholder="行备注" />
                    </Form.Item>
                    {fields.length > 1 && <Button type="link" danger onClick={() => remove(name)}>删除</Button>}
                  </Space>
                ))}
                <Button type="dashed" onClick={() => add({ quantity: 1 })} icon={<PlusOutlined />} style={{ width: 200 }}>
                  添加明细
                </Button>
              </>
            )}
          </Form.List>
        </Form>
      </Modal>

      <Drawer
        title={detail ? `出入库单 ${detail.doc_no}` : '出入库单详情'}
        open={detailVisible}
        onClose={() => setDetailVisible(false)}
        width={1000}
      >
        {detail && (
          <>
            <Descriptions column={3} size="small" bordered style={{ marginBottom: 16 }}>
              <Descriptions.Item label="类型">{detail.io_type_display}</Descriptions.Item>
              <Descriptions.Item label="状态"><DocStatusTag status={detail.doc_status} display={detail.doc_status_display} /></Descriptions.Item>
              <Descriptions.Item label="业务日期">{detail.doc_date}</Descriptions.Item>
              <Descriptions.Item label="仓库">{detail.warehouse_name}</Descriptions.Item>
              <Descriptions.Item label="往来单位">{detail.partner_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="来源单号">{detail.source_doc || '-'}</Descriptions.Item>
              <Descriptions.Item label="过账状态">{detail.posted_display || '-'}</Descriptions.Item>
              <Descriptions.Item label="完成时间">{detail.completed_at || '-'}</Descriptions.Item>
              <Descriptions.Item label="摘要">{detail.description || '-'}</Descriptions.Item>
            </Descriptions>
            <Table columns={lineColumns} dataSource={detail.lines || []} rowKey="id" size="small" pagination={false} />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default InOutManagement;
