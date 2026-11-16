import React, { useEffect, useState } from 'react';
import {
  Table, Button, Modal, Form, Input, InputNumber, message, Tag, Select, Space,
  DatePicker, Tabs, Switch, Descriptions, Alert,
} from 'antd';
import { PlusOutlined, ReloadOutlined, EditOutlined, SearchOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { warehouseApi } from '../../services/api';
import { SkuSelect, useWarehouses } from './common';

const { Option } = Select;
const { TextArea } = Input;

const activeTag = (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag>;

const LocatorPanel: React.FC<{ warehouses: any[] }> = ({ warehouses }) => {
  const [warehouseId, setWarehouseId] = useState<number | undefined>();
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchRows = async () => {
    setLoading(true);
    try {
      const res = await warehouseApi.locators(warehouseId ? { warehouse_id: warehouseId } : undefined);
      setRows(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载库位失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchRows(); }, [warehouseId]);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ warehouse_id: warehouseId, capacity: 0, is_active: true, is_default: false });
    setModalVisible(true);
  };

  const openEdit = (record: any) => {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue(record);
    setModalVisible(true);
  };

  const handleSubmit = async () => {
    const values = await form.validateFields();
    try {
      if (editing) {
        await warehouseApi.updateLocator(editing.id, values);
        message.success('库位已更新');
      } else {
        await warehouseApi.createLocator(values);
        message.success('库位已创建');
      }
      setModalVisible(false);
      fetchRows();
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const columns = [
    { title: '仓库', dataIndex: 'warehouse_name', key: 'warehouse_name' },
    { title: '编码', dataIndex: 'code', key: 'code' },
    { title: '名称', dataIndex: 'name', key: 'name' },
    { title: '库区', dataIndex: 'area', key: 'area', render: (v: string) => v || '-' },
    { title: '货架', dataIndex: 'aisle', key: 'aisle', render: (v: string) => v || '-' },
    { title: '层', dataIndex: 'rack', key: 'rack', render: (v: string) => v || '-' },
    { title: '位', dataIndex: 'bin', key: 'bin', render: (v: string) => v || '-' },
    { title: '容量', dataIndex: 'capacity', key: 'capacity', render: (v: number) => (v ? v : '不限') },
    { title: '默认', dataIndex: 'is_default', key: 'is_default', render: (v: boolean) => (v ? <Tag color="blue">默认</Tag> : '-') },
    { title: '状态', dataIndex: 'is_active', key: 'is_active', render: activeTag },
    { title: '操作', key: 'action', render: (_: any, r: any) => <Button type="link" icon={<EditOutlined />} onClick={() => openEdit(r)} /> },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 12 }} wrap>
        <Select allowClear placeholder="按仓库筛选" style={{ width: 200 }} value={warehouseId} onChange={setWarehouseId}>
          {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
        </Select>
        <Button icon={<ReloadOutlined />} onClick={fetchRows}>刷新</Button>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增库位</Button>
      </Space>
      <Table columns={columns} dataSource={rows} rowKey="id" loading={loading} pagination={{ pageSize: 20 }} />

      <Modal title={editing ? '编辑库位' : '新增库位'} open={modalVisible} onOk={handleSubmit} onCancel={() => setModalVisible(false)} destroyOnClose>
        <Form form={form} layout="vertical">
          <Form.Item name="warehouse_id" label="仓库" rules={[{ required: true, message: '请选择仓库' }]}>
            <Select disabled={!!editing}>
              {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
            </Select>
          </Form.Item>
          <Space size="large" wrap>
            <Form.Item name="code" label="库位编码" rules={[{ required: true, message: '请输入编码' }]}>
              <Input style={{ width: 180 }} />
            </Form.Item>
            <Form.Item name="name" label="名称">
              <Input style={{ width: 180 }} />
            </Form.Item>
            <Form.Item name="capacity" label="容量（0 不限）">
              <InputNumber min={0} style={{ width: 140 }} />
            </Form.Item>
          </Space>
          <Space size="large" wrap>
            <Form.Item name="area" label="库区"><Input style={{ width: 120 }} /></Form.Item>
            <Form.Item name="aisle" label="货架"><Input style={{ width: 120 }} /></Form.Item>
            <Form.Item name="rack" label="层"><Input style={{ width: 100 }} /></Form.Item>
            <Form.Item name="bin" label="位"><Input style={{ width: 100 }} /></Form.Item>
          </Space>
          <Space size="large">
            <Form.Item name="is_default" label="默认库位" valuePropName="checked"><Switch /></Form.Item>
            <Form.Item name="is_active" label="启用" valuePropName="checked"><Switch /></Form.Item>
          </Space>
        </Form>
      </Modal>
    </div>
  );
};

const LotPanel: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [skuId, setSkuId] = useState<number | undefined>();
  const [code, setCode] = useState('');
  const [modalVisible, setModalVisible] = useState(false);
  const [form] = Form.useForm();

  const fetchRows = async () => {
    setLoading(true);
    try {
      const res = await warehouseApi.lots({ sku_id: skuId, code: code || undefined });
      setRows(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载批次失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchRows(); }, [skuId]);

  const openCreate = () => {
    setModalVisible(true);
    form.resetFields();
    form.setFieldsValue({ status: 'active' });
  };

  const handleSubmit = async () => {
    const values = await form.validateFields();
    try {
      await warehouseApi.createLot({
        sku_id: values.sku_id,
        code: values.code,
        produced_at: values.produced_at ? values.produced_at.format('YYYY-MM-DD') : null,
        expiry_date: values.expiry_date ? values.expiry_date.format('YYYY-MM-DD') : null,
        status: values.status,
        note: values.note || '',
      });
      message.success('批次已创建');
      setModalVisible(false);
      fetchRows();
    } catch (e: any) {
      message.error(e?.message || '创建失败');
    }
  };

  const columns = [
    { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
    { title: '商品', dataIndex: 'product_name', key: 'product_name' },
    { title: '批次号', dataIndex: 'code', key: 'code' },
    { title: '生产日期', dataIndex: 'produced_at', key: 'produced_at', render: (v: string) => v || '-' },
    { title: '有效期至', dataIndex: 'expiry_date', key: 'expiry_date', render: (v: string) => v || '-' },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (v: string) => <Tag color={v === 'active' ? 'green' : 'red'}>{v === 'active' ? '正常' : '冻结'}</Tag>,
    },
    { title: '备注', dataIndex: 'note', key: 'note', render: (v: string) => v || '-' },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 12 }} wrap>
        <div style={{ width: 260 }}><SkuSelect placeholder="按 SKU 筛选" onChange={(v) => setSkuId(v)} /></div>
        <Input.Search allowClear placeholder="批次号" style={{ width: 180 }} value={code} onChange={(e) => setCode(e.target.value)} onSearch={fetchRows} />
        <Button icon={<ReloadOutlined />} onClick={fetchRows}>刷新</Button>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增批次</Button>
      </Space>
      <Table columns={columns} dataSource={rows} rowKey="id" loading={loading} pagination={{ pageSize: 20 }} />

      <Modal title="新增批次" open={modalVisible} onOk={handleSubmit} onCancel={() => setModalVisible(false)} destroyOnClose>
        <Form form={form} layout="vertical">
          <Form.Item name="sku_id" label="SKU" rules={[{ required: true, message: '请选择 SKU' }]}>
            <SkuSelect />
          </Form.Item>
          <Space size="large" wrap>
            <Form.Item name="code" label="批次号" rules={[{ required: true, message: '请输入批次号' }]}>
              <Input style={{ width: 200 }} />
            </Form.Item>
            <Form.Item name="status" label="状态">
              <Select style={{ width: 120 }}>
                <Option value="active">正常</Option>
                <Option value="blocked">冻结</Option>
              </Select>
            </Form.Item>
          </Space>
          <Space size="large" wrap>
            <Form.Item name="produced_at" label="生产日期"><DatePicker /></Form.Item>
            <Form.Item name="expiry_date" label="有效期至"><DatePicker /></Form.Item>
          </Space>
          <Form.Item name="note" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const AttributeSetPanel: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [form] = Form.useForm();

  const fetchRows = async () => {
    setLoading(true);
    try {
      const res = await warehouseApi.attributeSets();
      setRows(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载属性集失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchRows(); }, []);

  const openCreate = () => {
    setModalVisible(true);
    form.resetFields();
    form.setFieldsValue({ attributes: '["批号","生产日期","有效期"]', is_active: true });
  };

  const handleSubmit = async () => {
    const values = await form.validateFields();
    let attributes: any;
    try {
      attributes = JSON.parse(values.attributes || '[]');
      if (!Array.isArray(attributes)) throw new Error('no');
    } catch {
      message.error('属性定义必须是 JSON 数组，例如 ["批号","生产日期"]');
      return;
    }
    try {
      await warehouseApi.createAttributeSet({ code: values.code, name: values.name, attributes, is_active: values.is_active });
      message.success('属性集已创建');
      setModalVisible(false);
      fetchRows();
    } catch (e: any) {
      message.error(e?.message || '创建失败');
    }
  };

  const columns = [
    { title: '编码', dataIndex: 'code', key: 'code' },
    { title: '名称', dataIndex: 'name', key: 'name' },
    {
      title: '属性定义', dataIndex: 'attributes', key: 'attributes',
      render: (v: string[]) => (v || []).map((item) => <Tag key={item}>{item}</Tag>),
    },
    { title: '状态', dataIndex: 'is_active', key: 'is_active', render: activeTag },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 12 }}>
        <Button icon={<ReloadOutlined />} onClick={fetchRows}>刷新</Button>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增属性集</Button>
      </Space>
      <Table columns={columns} dataSource={rows} rowKey="id" loading={loading} pagination={{ pageSize: 20 }} />

      <Modal title="新增属性集" open={modalVisible} onOk={handleSubmit} onCancel={() => setModalVisible(false)} destroyOnClose>
        <Form form={form} layout="vertical">
          <Space size="large">
            <Form.Item name="code" label="编码" rules={[{ required: true, message: '请输入编码' }]}><Input style={{ width: 180 }} /></Form.Item>
            <Form.Item name="name" label="名称" rules={[{ required: true, message: '请输入名称' }]}><Input style={{ width: 220 }} /></Form.Item>
          </Space>
          <Form.Item name="attributes" label="属性定义（JSON 数组）" rules={[{ required: true }]}>
            <TextArea rows={4} />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked"><Switch /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const AttributeInstancePanel: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [sets, setSets] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [skuId, setSkuId] = useState<number | undefined>();
  const [modalVisible, setModalVisible] = useState(false);
  const [form] = Form.useForm();

  const fetchRows = async () => {
    setLoading(true);
    try {
      const res = await warehouseApi.attributeInstances(skuId ? { sku_id: skuId } : undefined);
      setRows(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载属性实例失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchRows(); }, [skuId]);
  useEffect(() => {
    warehouseApi.attributeSets().then((res) => setSets(res.data?.results || [])).catch(() => {});
  }, []);

  const openCreate = () => {
    setModalVisible(true);
    form.resetFields();
    form.setFieldsValue({ attributes: '{}' });
  };

  const handleSubmit = async () => {
    const values = await form.validateFields();
    let attributes: any;
    try {
      attributes = JSON.parse(values.attributes || '{}');
      if (Array.isArray(attributes) || typeof attributes !== 'object' || attributes === null) throw new Error('no');
    } catch {
      message.error('属性值必须是 JSON 对象，例如 {"批号":"LOT001"}');
      return;
    }
    try {
      await warehouseApi.createAttributeInstance({
        sku_id: values.sku_id || null,
        attribute_set_id: values.attribute_set_id || null,
        code: values.code || '',
        attributes,
        description: values.description || '',
      });
      message.success('属性实例已创建');
      setModalVisible(false);
      fetchRows();
    } catch (e: any) {
      message.error(e?.message || '创建失败');
    }
  };

  const columns = [
    { title: '实例编码', dataIndex: 'code', key: 'code', render: (v: string) => v || '-' },
    { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code', render: (v: string) => v || '-' },
    { title: '属性集', dataIndex: 'attribute_set_name', key: 'attribute_set_name', render: (v: string) => v || '-' },
    {
      title: '属性值', dataIndex: 'attributes', key: 'attributes',
      render: (v: Record<string, any>) => Object.entries(v || {}).map(([k, val]) => <Tag key={k}>{k}: {String(val)}</Tag>),
    },
    { title: '描述', dataIndex: 'description', key: 'description', render: (v: string) => v || '-' },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 12 }} wrap>
        <div style={{ width: 260 }}><SkuSelect placeholder="按 SKU 筛选" onChange={(v) => setSkuId(v)} /></div>
        <Button icon={<ReloadOutlined />} onClick={fetchRows}>刷新</Button>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增属性实例</Button>
      </Space>
      <Table columns={columns} dataSource={rows} rowKey="id" loading={loading} pagination={{ pageSize: 20 }} />

      <Modal title="新增属性集实例" open={modalVisible} onOk={handleSubmit} onCancel={() => setModalVisible(false)} destroyOnClose>
        <Form form={form} layout="vertical">
          <Form.Item name="sku_id" label="SKU（可空）"><SkuSelect /></Form.Item>
          <Space size="large" wrap>
            <Form.Item name="attribute_set_id" label="属性集">
              <Select allowClear style={{ width: 200 }}>
                {sets.map((s: any) => <Option key={s.id} value={s.id}>{s.name}</Option>)}
              </Select>
            </Form.Item>
            <Form.Item name="code" label="实例编码"><Input style={{ width: 200 }} /></Form.Item>
          </Space>
          <Form.Item name="attributes" label="属性值（JSON 对象）" rules={[{ required: true }]}>
            <TextArea rows={4} />
          </Form.Item>
          <Form.Item name="description" label="描述"><Input /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const movementColumns = [
  { title: '时间', dataIndex: 'created_at', key: 'created_at' },
  { title: '业务类型', dataIndex: 'biz_type_display', key: 'biz_type_display' },
  { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
  { title: '商品', dataIndex: 'product_name', key: 'product_name' },
  { title: '仓库', dataIndex: 'warehouse_name', key: 'warehouse_name' },
  { title: '库位', dataIndex: 'locator_code', key: 'locator_code', render: (v: string) => v || '-' },
  { title: '批次', dataIndex: 'lot_code', key: 'lot_code', render: (v: string) => v || '-' },
  { title: '数量变动', dataIndex: 'quantity', key: 'quantity' },
  { title: '变动后', dataIndex: 'after_quantity', key: 'after_quantity' },
  { title: '来源单据', dataIndex: 'biz_ref', key: 'biz_ref', render: (v: string) => v || '-' },
];

const TracePanel: React.FC = () => {
  const [lots, setLots] = useState<any[]>([]);
  const [lotId, setLotId] = useState<number | undefined>();
  const [serialNo, setSerialNo] = useState('');
  const [docNo, setDocNo] = useState('');
  const [lotResult, setLotResult] = useState<any>(null);
  const [serialResult, setSerialResult] = useState<any>(null);
  const [docResult, setDocResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    warehouseApi.lots().then((res) => setLots(res.data?.results || [])).catch(() => {});
  }, []);

  const traceLot = async () => {
    if (!lotId) { message.warning('请选择批次'); return; }
    setLoading(true);
    try {
      const res = await warehouseApi.traceLot(lotId);
      setLotResult(res.data);
      setSerialResult(null);
      setDocResult(null);
    } catch (e: any) {
      message.error(e?.message || '追溯失败');
    }
    setLoading(false);
  };

  const traceSerial = async () => {
    if (!serialNo.trim()) { message.warning('请输入序列号'); return; }
    setLoading(true);
    try {
      const res = await warehouseApi.traceSerial(serialNo.trim());
      setSerialResult(res.data);
      setLotResult(null);
      setDocResult(null);
    } catch (e: any) {
      message.error(e?.message || '追溯失败');
    }
    setLoading(false);
  };

  const traceDoc = async () => {
    if (!docNo.trim()) { message.warning('请输入单据号'); return; }
    setLoading(true);
    try {
      const res = await warehouseApi.traceDocument(docNo.trim());
      setDocResult(res.data);
      setLotResult(null);
      setSerialResult(null);
    } catch (e: any) {
      message.error(e?.message || '追溯失败');
    }
    setLoading(false);
  };

  return (
    <div>
      <Alert type="info" showIcon style={{ marginBottom: 16 }}
        message="批次追溯：批次全部出入库流水与关联单据；序列号追溯：按序列号查全部库存流水；单据追溯：单据 → 批次/序列号 → 流水。" />
      <Space style={{ marginBottom: 16 }} wrap>
        <Select allowClear showSearch optionFilterProp="label" placeholder="选择批次" style={{ width: 300 }} value={lotId} onChange={setLotId}
          options={lots.map((l: any) => ({ value: l.id, label: `${l.sku_code} / ${l.code}` }))} />
        <Button icon={<SearchOutlined />} onClick={traceLot} loading={loading}>批次追溯</Button>
        <Input.Search placeholder="序列号" style={{ width: 220 }} value={serialNo} onChange={(e) => setSerialNo(e.target.value)} onSearch={traceSerial} enterButton="序列号追溯" />
        <Input.Search placeholder="单据号（出入库/盘点/调拨）" style={{ width: 300 }} value={docNo} onChange={(e) => setDocNo(e.target.value)} onSearch={traceDoc} enterButton="单据追溯" />
      </Space>

      {lotResult && (
        <>
          <Descriptions size="small" bordered column={4} style={{ marginBottom: 12 }}>
            <Descriptions.Item label="批次">{lotResult.lot?.code}</Descriptions.Item>
            <Descriptions.Item label="SKU">{lotResult.lot?.sku_code}</Descriptions.Item>
            <Descriptions.Item label="状态">{lotResult.lot?.status}</Descriptions.Item>
            <Descriptions.Item label="关联单据">{(lotResult.biz_refs || []).join('、') || '-'}</Descriptions.Item>
          </Descriptions>
          <Table columns={movementColumns} dataSource={lotResult.movements || []} rowKey="id" size="small" pagination={{ pageSize: 10 }} />
        </>
      )}

      {serialResult && (
        <>
          <div style={{ margin: '8px 0' }}>序列号：<Tag color="blue">{serialResult.serial_no}</Tag></div>
          <Table columns={movementColumns} dataSource={serialResult.movements || []} rowKey="id" size="small" pagination={{ pageSize: 10 }} />
        </>
      )}

      {docResult && (
        <>
          <Descriptions size="small" bordered column={3} style={{ marginBottom: 12 }}>
            <Descriptions.Item label="单据号">{docResult.doc_no}</Descriptions.Item>
            <Descriptions.Item label="批次">{(docResult.lots || []).map((l: any) => l.code).join('、') || '-'}</Descriptions.Item>
            <Descriptions.Item label="序列号">{(docResult.serials || []).join('、') || '-'}</Descriptions.Item>
          </Descriptions>
          <Table columns={movementColumns} dataSource={docResult.movements || []} rowKey="id" size="small" pagination={{ pageSize: 10 }} />
        </>
      )}
    </div>
  );
};

const WarehouseMasterData: React.FC = () => {
  const warehouses = useWarehouses();
  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>库位与批次主数据</h2>
      <Tabs
        items={[
          { key: 'locators', label: '库位', children: <LocatorPanel warehouses={warehouses} /> },
          { key: 'lots', label: '批次', children: <LotPanel /> },
          { key: 'attribute-sets', label: '属性集', children: <AttributeSetPanel /> },
          { key: 'attribute-instances', label: '属性集实例', children: <AttributeInstancePanel /> },
          { key: 'trace', label: '批次/序列号追溯', children: <TracePanel /> },
        ]}
      />
    </div>
  );
};

export default WarehouseMasterData;
