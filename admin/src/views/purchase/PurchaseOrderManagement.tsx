import React, { useState, useEffect, useRef } from 'react';
import {
  Table, Button, Modal, Form, Input, InputNumber, message, Tag, Select, Space,
  Popconfirm, Drawer, Descriptions, Timeline, Alert, DatePicker,
} from 'antd';
import {
  PlusOutlined, EditOutlined, DeleteOutlined, ReloadOutlined, EyeOutlined,
  CheckOutlined, InboxOutlined, StopOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { purchaseApi, partnerApi, warehouseApi, productApi, uomApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const { Option } = Select;

const STATUS_META: Record<string, { label: string; color: string }> = {
  draft: { label: '草稿', color: 'default' },
  confirmed: { label: '已确认', color: 'processing' },
  partial_received: { label: '部分收货', color: 'warning' },
  received: { label: '已收货', color: 'success' },
  cancelled: { label: '已取消', color: 'error' },
};

const statusTag = (status: string, display?: string) => {
  const meta = STATUS_META[status] || { label: status, color: 'default' };
  return <Tag color={meta.color}>{display || meta.label}</Tag>;
};

interface SkuOption { label: string; value: number; sku: any }

const SkuSelect: React.FC<{
  value?: number;
  onChange?: (v: number, opt: SkuOption) => void;
  seedOptions?: { label: string; options: SkuOption[] }[];
}> = ({ value, onChange, seedOptions = [] }) => {
  const [groups, setGroups] = useState<{ label: string; options: SkuOption[] }[]>(seedOptions);
  const [fetching, setFetching] = useState(false);
  const timer = useRef<any>();

  useEffect(() => { setGroups(seedOptions); }, [seedOptions]);

  const doSearch = async (kw: string) => {
    setFetching(true);
    try {
      const res = await productApi.list({ q: kw, page_size: 20 });
      const list = (res.data?.results || []).map((p: any) => ({
        label: p.title,
        options: (p.skus || [])
          .filter((s: any) => s.is_active)
          .map((s: any) => ({
            label: `${s.spec_display || s.code}（¥${s.price}）`,
            value: s.id,
            sku: { ...s, uom: p.uom, uom_symbol: p.uom_symbol },
          })),
      })).filter((g: any) => g.options.length);
      setGroups(list.length ? list : seedOptions);
    } catch {
      setGroups(seedOptions);
    }
    setFetching(false);
  };

  const handleSearch = (kw: string) => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => doSearch(kw), 300);
  };

  return (
    <Select
      showSearch
      allowClear
      placeholder="搜索商品/SKU"
      value={value}
      options={groups}
      loading={fetching}
      filterOption={false}
      onSearch={handleSearch}
      onFocus={() => { if (groups.length === 0) doSearch(''); }}
      onChange={(v, opt: any) => onChange?.(v, opt)}
      style={{ width: '100%' }}
    />
  );
};

const PurchaseOrderManagement: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const [filters, setFilters] = useState<{ status?: string; partner_id?: number; q?: string }>({});
  const [suppliers, setSuppliers] = useState<any[]>([]);
  const [warehouses, setWarehouses] = useState<any[]>([]);
  const [uoms, setUoms] = useState<any[]>([]);

  const [modalVisible, setModalVisible] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const [skuSeed, setSkuSeed] = useState<{ label: string; options: SkuOption[] }[]>([]);

  const [detailVisible, setDetailVisible] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [logs, setLogs] = useState<any[]>([]);

  const [receiveVisible, setReceiveVisible] = useState(false);
  const [receiveRows, setReceiveRows] = useState<any[]>([]);
  const [receiveOrder, setReceiveOrder] = useState<any>(null);

  const [cancelVisible, setCancelVisible] = useState(false);
  const [cancelTarget, setCancelTarget] = useState<any>(null);
  const [cancelReason, setCancelReason] = useState('');

  const fetchData = async (p = 1, f = filters) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (f.status) params.status = f.status;
      if (f.partner_id) params.partner_id = f.partner_id;
      if (f.q) params.q = f.q;
      const res = await purchaseApi.list(params);
      setData(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载失败');
    }
    setLoading(false);
  };

  const fetchOptions = async () => {
    try {
      const [pRes, wRes, uRes]: any = await Promise.all([
        partnerApi.list({ type: 'supplier', is_active: 'true', page_size: 200 }),
        warehouseApi.list(),
        uomApi.list({ is_active: 'true' }),
      ]);
      setSuppliers(pRes.data?.results || []);
      setWarehouses(wRes.data?.results || wRes.data || []);
      setUoms(uRes.data?.results || []);
    } catch { /* 下拉数据失败不阻塞列表 */ }
  };

  useEffect(() => { fetchData(1); fetchOptions(); }, []);

  const loadSkuSeed = async (currentItems: any[] = []) => {
    const seed: { label: string; options: SkuOption[] }[] = [];
    try {
      const res = await productApi.list({ q: '', page_size: 20 });
      const list = (res.data?.results || []).map((p: any) => ({
        label: p.title,
        options: (p.skus || []).filter((s: any) => s.is_active).map((s: any) => ({
          label: `${s.spec_display || s.code}（¥${s.price}）`,
          value: s.id,
          sku: s,
        })),
      })).filter((g: any) => g.options.length);
      seed.push(...list);
    } catch { /* 忽略 */ }
    const current: SkuOption[] = currentItems.map((it: any) => ({
      label: `${it.product_title} / ${it.sku_code}`,
      value: it.sku,
      sku: { id: it.sku, price: it.unit_price, uom: it.uom, uom_symbol: it.uom_symbol },
    }));
    if (current.length) seed.unshift({ label: '本单商品', options: current });
    setSkuSeed(seed);
  };

  const openCreate = async () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ items: [{ quantity: 1 }], order_date: dayjs() });
    await loadSkuSeed();
    setModalVisible(true);
  };

  const openEdit = async (record: any) => {
    setEditing(record);
    const res = await purchaseApi.detail(record.id);
    const order = res.data;
    form.resetFields();
    form.setFieldsValue({
      partner_id: order.partner,
      warehouse_id: order.warehouse,
      order_date: order.order_date ? dayjs(order.order_date) : undefined,
      expected_date: order.expected_date ? dayjs(order.expected_date) : undefined,
      note: order.note,
      items: (order.items || []).map((it: any) => ({
        sku_id: it.sku, quantity: it.quantity, unit_price: Number(it.unit_price),
        uom_id: it.uom, qty_entered: Number(it.qty_entered || it.quantity),
      })),
    });
    await loadSkuSeed(order.items || []);
    setModalVisible(true);
  };

  const handleSubmit = async () => {
    const values = await form.validateFields();
    const payload = {
      partner_id: values.partner_id,
      warehouse_id: values.warehouse_id,
      order_date: values.order_date ? values.order_date.format('YYYY-MM-DD') : undefined,
      expected_date: values.expected_date ? values.expected_date.format('YYYY-MM-DD') : null,
      note: values.note || '',
      items: (values.items || []).map((it: any) => (
        it.uom_id
          ? { sku_id: it.sku_id, unit_price: it.unit_price, uom_id: it.uom_id, qty_entered: it.qty_entered ?? it.quantity }
          : { sku_id: it.sku_id, quantity: it.quantity, unit_price: it.unit_price }
      )),
    };
    try {
      if (editing) {
        await purchaseApi.update(editing.id, payload);
        message.success('采购单已更新');
      } else {
        await purchaseApi.create(payload);
        message.success('采购单已创建');
      }
      setModalVisible(false);
      fetchData(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const handleConfirm = async (record: any) => {
    try {
      const res = await purchaseApi.confirm(record.id);
      if (res.status === 202 && res.data?.approval_required) {
        message.info(`已提交审批：${res.data.approval?.flow_name || ''}，等待审批处理`);
      } else {
        message.success('采购单已确认');
      }
      fetchData(page);
    } catch (e: any) {
      message.error(e?.message || '确认失败');
    }
  };

  const handleDelete = async (record: any) => {
    try {
      await purchaseApi.delete(record.id);
      message.success('已删除');
      fetchData(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const openDetail = async (record: any) => {
    setDetailVisible(true);
    setDetailLoading(true);
    try {
      const res = await purchaseApi.detail(record.id);
      setDetail(res.data);
      const logsRes = await purchaseApi.logs(record.id);
      setLogs(logsRes.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
    setDetailLoading(false);
  };

  const openReceive = async (record: any) => {
    try {
      const res = await purchaseApi.detail(record.id);
      const order = res.data;
      setReceiveOrder(order);
      setReceiveRows((order.items || []).map((it: any) => ({
        item_id: it.id,
        product_title: it.product_title,
        sku_code: it.sku_code,
        unreceived: it.unreceived_quantity,
        quantity: 0,
      })));
      setReceiveVisible(true);
    } catch (e: any) {
      message.error(e?.message || '加载明细失败');
    }
  };

  const handleReceive = async () => {
    const items = receiveRows.filter((r) => r.quantity > 0).map((r) => ({ item_id: r.item_id, quantity: r.quantity }));
    if (!items.length) {
      message.warning('请填写收货数量');
      return;
    }
    try {
      await purchaseApi.receive(receiveOrder.id, { items });
      message.success('收货已入库');
      setReceiveVisible(false);
      fetchData(page);
      if (detailVisible && detail?.id === receiveOrder.id) openDetail(receiveOrder);
    } catch (e: any) {
      message.error(e?.message || '收货失败');
    }
  };

  const handleCancel = async () => {
    try {
      await purchaseApi.cancel(cancelTarget.id, cancelReason);
      message.success('采购单已取消');
      setCancelVisible(false);
      setCancelReason('');
      fetchData(page);
    } catch (e: any) {
      message.error(e?.message || '取消失败');
    }
  };

  const columns = [
    { title: '单号', dataIndex: 'code', key: 'code', width: 170 },
    { title: '供应商', dataIndex: 'partner_name', key: 'partner_name' },
    { title: '仓库', dataIndex: 'warehouse_name', key: 'warehouse_name', render: (v: string) => v || '-' },
    { title: '状态', dataIndex: 'status', key: 'status', render: (v: string, r: any) => statusTag(v, r.status_display) },
    { title: '金额', dataIndex: 'total_amount', key: 'total_amount', render: (v: string) => `¥${v}` },
    { title: '明细数', dataIndex: 'item_count', key: 'item_count' },
    { title: '下单日期', dataIndex: 'order_date', key: 'order_date' },
    { title: '创建人', dataIndex: 'created_by_name', key: 'created_by_name', render: (v: string) => v || '-' },
    {
      title: '操作', key: 'action', width: 300,
      render: (_: any, record: any) => (
        <Space size="small" wrap>
          <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
          {record.status === 'draft' && (
            <Permission required="purchase:order:update">
              <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
            </Permission>
          )}
          {record.status === 'draft' && (
            <Permission required="purchase:order:confirm">
              <Popconfirm title="确认该采购单？命中审批策略将转为待审批" onConfirm={() => handleConfirm(record)}>
                <Button type="link" size="small" icon={<CheckOutlined />}>确认</Button>
              </Popconfirm>
            </Permission>
          )}
          {(record.status === 'confirmed' || record.status === 'partial_received') && (
            <Permission required="purchase:order:receive">
              <Button type="link" size="small" icon={<InboxOutlined />} onClick={() => openReceive(record)}>收货</Button>
            </Permission>
          )}
          {(record.status === 'draft' || record.status === 'confirmed') && (
            <Permission required="purchase:order:cancel">
              <Button type="link" size="small" icon={<StopOutlined />} onClick={() => { setCancelTarget(record); setCancelReason(''); setCancelVisible(true); }}>取消</Button>
            </Permission>
          )}
          {record.status === 'draft' && (
            <Permission required="purchase:order:delete">
              <Popconfirm title={`删除「${record.code}」？`} onConfirm={() => handleDelete(record)}>
                <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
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
        <h2>采购单</h2>
        <Permission required="purchase:order:create">
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增采购单</Button>
        </Permission>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          style={{ width: 140 }}
          placeholder="状态"
          allowClear
          value={filters.status}
          onChange={(v) => setFilters({ ...filters, status: v })}
        >
          {Object.entries(STATUS_META).map(([k, m]) => <Option key={k} value={k}>{m.label}</Option>)}
        </Select>
        <Select
          style={{ width: 200 }}
          placeholder="供应商"
          allowClear
          showSearch
          optionFilterProp="children"
          value={filters.partner_id}
          onChange={(v) => setFilters({ ...filters, partner_id: v })}
        >
          {suppliers.map((s) => <Option key={s.id} value={s.id}>{s.name}</Option>)}
        </Select>
        <Input
          style={{ width: 200 }}
          placeholder="单号 / 供应商名称"
          value={filters.q}
          onChange={(e) => setFilters({ ...filters, q: e.target.value })}
          onPressEnter={() => fetchData(1)}
        />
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

      <Modal
        title={editing ? `编辑采购单 ${editing.code}` : '新增采购单'}
        open={modalVisible}
        onOk={handleSubmit}
        onCancel={() => setModalVisible(false)}
        width={860}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Space size="large" style={{ display: 'flex' }} wrap>
            <Form.Item name="partner_id" label="供应商" rules={[{ required: true, message: '请选择供应商' }]}>
              <Select style={{ width: 240 }} showSearch optionFilterProp="children" placeholder="选择供应商">
                {suppliers.map((s) => <Option key={s.id} value={s.id}>{s.name}</Option>)}
              </Select>
            </Form.Item>
            <Form.Item name="warehouse_id" label="收货仓库">
              <Select style={{ width: 200 }} allowClear placeholder="可留空">
                {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
              </Select>
            </Form.Item>
            <Form.Item name="order_date" label="下单日期">
              <DatePicker />
            </Form.Item>
            <Form.Item name="expected_date" label="预计到货">
              <DatePicker />
            </Form.Item>
          </Space>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>

          <div style={{ fontWeight: 500, marginBottom: 8 }}>采购明细</div>
          <Form.List name="items">
            {(fields, { add, remove }) => (
              <>
                {fields.map(({ key, name, ...rest }) => (
                  <Space key={key} style={{ display: 'flex', marginBottom: 8 }} align="baseline">
                    <Form.Item {...rest} name={[name, 'sku_id']} rules={[{ required: true, message: '请选择 SKU' }]} style={{ width: 320 }}>
                      <SkuSelect seedOptions={skuSeed} onChange={(_, opt) => {
                        if (opt?.sku) {
                          form.setFieldValue(['items', name, 'unit_price'], Number(opt.sku.price));
                          form.setFieldValue(['items', name, 'uom_id'], opt.sku.uom);
                        }
                      }} />
                    </Form.Item>
                    <Form.Item {...rest} name={[name, 'uom_id']} style={{ width: 130 }}>
                      <Select
                        allowClear
                        placeholder="单位"
                        options={uoms.map((u: any) => ({ label: `${u.symbol}`, value: u.id }))}
                      />
                    </Form.Item>
                    <Form.Item {...rest} name={[name, 'quantity']} rules={[{ required: true, message: '数量' }]}>
                      <InputNumber min={0.0001} placeholder="数量" style={{ width: 110 }} />
                    </Form.Item>
                    <Form.Item {...rest} name={[name, 'unit_price']} rules={[{ required: true, message: '单价' }]}>
                      <InputNumber min={0} precision={2} placeholder="单价" style={{ width: 120 }} />
                    </Form.Item>
                    {fields.length > 1 && (
                      <Button type="link" danger onClick={() => remove(name)}>删除</Button>
                    )}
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
        title={detail ? `采购单 ${detail.code}` : '采购单详情'}
        open={detailVisible}
        onClose={() => setDetailVisible(false)}
        width={800}
      >
        {detail && (
          <>
            {detail.pending_approval && (
              <Alert
                style={{ marginBottom: 16 }}
                type="warning"
                showIcon
                message={`待审批：${detail.pending_approval.flow_name}（当前节点：${detail.pending_approval.current_node_name || '-'}）`}
              />
            )}
            <Descriptions column={2} bordered size="small">
              <Descriptions.Item label="单号">{detail.code}</Descriptions.Item>
              <Descriptions.Item label="状态">{statusTag(detail.status, detail.status_display)}</Descriptions.Item>
              <Descriptions.Item label="供应商">{detail.partner_name}</Descriptions.Item>
              <Descriptions.Item label="仓库">{detail.warehouse_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="金额">¥{detail.total_amount}</Descriptions.Item>
              <Descriptions.Item label="创建人">{detail.created_by_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="下单日期">{detail.order_date || '-'}</Descriptions.Item>
              <Descriptions.Item label="预计到货">{detail.expected_date || '-'}</Descriptions.Item>
              <Descriptions.Item label="备注" span={2}>{detail.note || '-'}</Descriptions.Item>
            </Descriptions>

            <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>采购明细</div>
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={detail.items || []}
              columns={[
                { title: '商品', dataIndex: 'product_title', key: 'product_title' },
                { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
                {
                  title: '数量',
                  key: 'qty_entered',
                  render: (_: any, it: any) => `${Number(it.qty_entered || it.quantity)} ${it.uom_symbol || ''}`,
                },
                { title: '基本数量', dataIndex: 'quantity', key: 'quantity' },
                { title: '单价', dataIndex: 'unit_price', key: 'unit_price', render: (v: string) => `¥${v}` },
                { title: '金额', dataIndex: 'amount', key: 'amount', render: (v: string) => `¥${v}` },
                { title: '已收', dataIndex: 'received_quantity', key: 'received_quantity' },
                { title: '未收', dataIndex: 'unreceived_quantity', key: 'unreceived_quantity' },
              ]}
            />

            <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>操作日志</div>
            {logs.length ? (
              <Timeline
                items={logs.map((l: any) => ({
                  children: (
                    <div>
                      <div style={{ fontWeight: 500 }}>{l.description}</div>
                      <div style={{ color: '#999', fontSize: 12 }}>
                        {l.username || '-'} · {dayjs(l.created_at).format('YYYY-MM-DD HH:mm')}
                      </div>
                    </div>
                  ),
                }))}
              />
            ) : <div style={{ color: '#999' }}>暂无日志</div>}
          </>
        )}
      </Drawer>

      <Modal
        title={`收货入库 ${receiveOrder?.code || ''}`}
        open={receiveVisible}
        onOk={handleReceive}
        onCancel={() => setReceiveVisible(false)}
        okText="确认收货"
        width={640}
      >
        <div style={{ color: '#666', marginBottom: 12 }}>填写本次收货数量（不超过未收数量），收货后自动写入库存流水并生成应付。</div>
        <Table
          size="small"
          rowKey="item_id"
          pagination={false}
          dataSource={receiveRows}
          columns={[
            { title: '商品', dataIndex: 'product_title', key: 'product_title' },
            { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
            { title: '未收', dataIndex: 'unreceived', key: 'unreceived' },
            {
              title: '本次收货', key: 'quantity',
              render: (_: any, r: any) => (
                <InputNumber
                  min={0}
                  max={r.unreceived}
                  value={r.quantity}
                  onChange={(v) => setReceiveRows((rows) => rows.map((row) => row.item_id === r.item_id ? { ...row, quantity: v || 0 } : row))}
                />
              ),
            },
          ]}
        />
      </Modal>

      <Modal
        title={`取消采购单 ${cancelTarget?.code || ''}`}
        open={cancelVisible}
        onOk={handleCancel}
        onCancel={() => setCancelVisible(false)}
        okText="确认取消"
        okButtonProps={{ danger: true }}
      >
        <Input.TextArea
          rows={3}
          placeholder="取消原因（可选）"
          value={cancelReason}
          onChange={(e) => setCancelReason(e.target.value)}
        />
      </Modal>
    </div>
  );
};

export default PurchaseOrderManagement;
