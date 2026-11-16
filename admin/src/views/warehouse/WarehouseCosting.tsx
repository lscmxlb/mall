import React, { useEffect, useState } from 'react';
import {
  Table, Button, Modal, Form, message, Tag, Select, Space, Tabs, Input, Alert, Statistic, Card,
} from 'antd';
import { ReloadOutlined, PlusOutlined } from '@ant-design/icons';
import { warehouseApi, accountingApi } from '../../services/api';
import { SkuSelect, useWarehouses, fmtMoney } from './common';

const { Option } = Select;

const CostPanel: React.FC<{ warehouses: any[] }> = ({ warehouses }) => {
  const [warehouseId, setWarehouseId] = useState<number | undefined>();
  const [skuId, setSkuId] = useState<number | undefined>();
  const [rows, setRows] = useState<any[]>([]);
  const [total, setTotal] = useState<any>({ value: '0', quantity: '0' });
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);

  const fetchRows = async (p = 1) => {
    setLoading(true);
    try {
      const res = await warehouseApi.costs({
        page: p, page_size: 20,
        warehouse_id: warehouseId || undefined,
        sku_id: skuId || undefined,
      });
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setTotal({ value: res.data?.total_value || '0', quantity: res.data?.total_quantity || '0' });
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载成本主档失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchRows(1); }, [warehouseId, skuId]);

  const columns = [
    { title: '仓库', dataIndex: 'warehouse_name', key: 'warehouse_name' },
    { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
    { title: '商品', dataIndex: 'product_name', key: 'product_name' },
    { title: '批次', dataIndex: 'lot_code', key: 'lot_code', render: (v: string) => v || '-' },
    { title: '计价方法', dataIndex: 'method', key: 'method', render: (v: string) => (v === 'fifo' ? 'FIFO' : '移动平均') },
    { title: '数量', dataIndex: 'quantity', key: 'quantity', render: (v: any) => Number(v).toFixed(4) },
    { title: '单位成本', dataIndex: 'unit_cost', key: 'unit_cost', render: (v: any) => fmtMoney(v) },
    { title: '库存金额', dataIndex: 'total_value', key: 'total_value', render: (v: any) => fmtMoney(v) },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 12 }} wrap>
        <Select allowClear placeholder="仓库" style={{ width: 180 }} value={warehouseId} onChange={setWarehouseId}>
          {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
        </Select>
        <div style={{ width: 260 }}><SkuSelect placeholder="按 SKU 筛选" onChange={(v) => setSkuId(v)} /></div>
        <Button icon={<ReloadOutlined />} onClick={() => fetchRows()}>刷新</Button>
      </Space>
      <Card size="small" style={{ marginBottom: 12 }}>
        <Space size="large">
          <Statistic title="筛选范围库存金额" value={fmtMoney(total.value)} />
          <Statistic title="筛选范围库存数量" value={Number(total.quantity).toFixed(4)} />
        </Space>
      </Card>
      <Table
        columns={columns}
        dataSource={rows}
        rowKey="id"
        loading={loading}
        pagination={{ current: page, pageSize: 20, total: count, onChange: (p) => fetchRows(p) }}
      />
    </div>
  );
};

const CostDetailPanel: React.FC<{ warehouses: any[] }> = ({ warehouses }) => {
  const [warehouseId, setWarehouseId] = useState<number | undefined>();
  const [skuId, setSkuId] = useState<number | undefined>();
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);

  const fetchRows = async (p = 1) => {
    setLoading(true);
    try {
      const res = await warehouseApi.costDetails({
        page: p, page_size: 20,
        warehouse_id: warehouseId || undefined,
        sku_id: skuId || undefined,
      });
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载成本流水失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchRows(1); }, [warehouseId, skuId]);

  const columns = [
    { title: '时间', dataIndex: 'created_at', key: 'created_at' },
    { title: '仓库', dataIndex: 'warehouse_name', key: 'warehouse_name' },
    { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
    { title: '方向', dataIndex: 'direction', key: 'direction', render: (v: string) => <Tag color={v === 'in' ? 'green' : 'orange'}>{v === 'in' ? '入库' : '出库'}</Tag> },
    { title: '数量', dataIndex: 'quantity', key: 'quantity', render: (v: any) => Number(v).toFixed(4) },
    { title: '单位成本', dataIndex: 'unit_cost', key: 'unit_cost', render: (v: any) => fmtMoney(v) },
    { title: '金额', dataIndex: 'amount', key: 'amount', render: (v: any) => fmtMoney(v) },
    { title: '变动后数量', dataIndex: 'after_quantity', key: 'after_quantity', render: (v: any) => Number(v).toFixed(4) },
    { title: '变动后金额', dataIndex: 'after_value', key: 'after_value', render: (v: any) => fmtMoney(v) },
    { title: '业务类型', dataIndex: 'biz_type', key: 'biz_type', render: (v: string) => v || '-' },
    { title: '来源单据', dataIndex: 'biz_ref', key: 'biz_ref', render: (v: string) => v || '-' },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 12 }} wrap>
        <Select allowClear placeholder="仓库" style={{ width: 180 }} value={warehouseId} onChange={setWarehouseId}>
          {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
        </Select>
        <div style={{ width: 260 }}><SkuSelect placeholder="按 SKU 筛选" onChange={(v) => setSkuId(v)} /></div>
        <Button icon={<ReloadOutlined />} onClick={() => fetchRows()}>刷新</Button>
      </Space>
      <Table
        columns={columns}
        dataSource={rows}
        rowKey="id"
        loading={loading}
        pagination={{ current: page, pageSize: 20, total: count, onChange: (p) => fetchRows(p) }}
      />
    </div>
  );
};

const ValuationPanel: React.FC<{ warehouses: any[] }> = ({ warehouses }) => {
  const [warehouseId, setWarehouseId] = useState<number | undefined>();
  const [rows, setRows] = useState<any[]>([]);
  const [total, setTotal] = useState('0');
  const [loading, setLoading] = useState(false);

  const fetchRows = async () => {
    setLoading(true);
    try {
      const res = await warehouseApi.valuation(warehouseId ? { warehouse_id: warehouseId } : undefined);
      setRows(res.data?.rows || []);
      setTotal(res.data?.total_value || '0');
    } catch (e: any) {
      message.error(e?.message || '加载估值报表失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchRows(); }, [warehouseId]);

  const columns = [
    { title: '仓库', dataIndex: 'warehouse_name', key: 'warehouse_name' },
    { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
    { title: '商品', dataIndex: 'product_name', key: 'product_name' },
    { title: '批次', dataIndex: 'lot_code', key: 'lot_code', render: (v: string) => v || '-' },
    { title: '数量', dataIndex: 'quantity', key: 'quantity', render: (v: any) => Number(v).toFixed(4) },
    { title: '单位成本', dataIndex: 'unit_cost', key: 'unit_cost', render: (v: any) => fmtMoney(v) },
    { title: '库存金额', dataIndex: 'total_value', key: 'total_value', render: (v: any) => fmtMoney(v) },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 12 }} wrap>
        <Select allowClear placeholder="仓库" style={{ width: 180 }} value={warehouseId} onChange={setWarehouseId}>
          {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
        </Select>
        <Button icon={<ReloadOutlined />} onClick={fetchRows}>刷新</Button>
        <Statistic title="库存估值合计" value={fmtMoney(total)} />
      </Space>
      <Table columns={columns} dataSource={rows} rowKey="id" loading={loading} pagination={{ pageSize: 20 }} />
    </div>
  );
};

const AccountsPanel: React.FC<{ warehouses: any[] }> = ({ warehouses }) => {
  const [rows, setRows] = useState<any[]>([]);
  const [accounts, setAccounts] = useState<any[]>([]);
  const [schemas, setSchemas] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [form] = Form.useForm();

  const fetchRows = async () => {
    setLoading(true);
    try {
      const res = await warehouseApi.accounts();
      setRows(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载仓库科目失败');
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchRows();
    accountingApi.accounts({ page_size: 200 }).then((res) => setAccounts(res.data?.results || res.data || [])).catch(() => {});
    accountingApi.schemas().then((res) => setSchemas(res.data?.results || res.data || [])).catch(() => {});
  }, []);

  const openCreate = () => {
    form.resetFields();
    setModalVisible(true);
  };

  const handleSubmit = async () => {
    const values = await form.validateFields();
    try {
      await warehouseApi.createAccount(values);
      message.success('仓库科目映射已保存');
      setModalVisible(false);
      fetchRows();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const columns = [
    { title: '仓库', dataIndex: 'warehouse_name', key: 'warehouse_name' },
    { title: '科目用途', dataIndex: 'key', key: 'key' },
    {
      title: '会计方案', dataIndex: 'schema', key: 'schema',
      render: (v: any) => (v ? (schemas.find((s: any) => s.id === v)?.name || v) : '默认'),
    },
    { title: '科目', key: 'account', render: (_: any, r: any) => `${r.account_code || ''} ${r.account_name || ''}` },
  ];

  return (
    <div>
      <Alert type="info" showIcon style={{ marginBottom: 12 }}
        message="仓库科目映射优先于会计方案默认科目：库存过账时按仓库（及方案）覆盖库存/盘损/GRIR/COGS 科目。" />
      <Space style={{ marginBottom: 12 }}>
        <Button icon={<ReloadOutlined />} onClick={fetchRows}>刷新</Button>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增映射</Button>
      </Space>
      <Table columns={columns} dataSource={rows} rowKey="id" loading={loading} pagination={{ pageSize: 20 }} />

      <Modal title="新增仓库科目映射" open={modalVisible} onOk={handleSubmit} onCancel={() => setModalVisible(false)} destroyOnClose>
        <Form form={form} layout="vertical">
          <Form.Item name="warehouse_id" label="仓库" rules={[{ required: true, message: '请选择仓库' }]}>
            <Select>
              {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="key" label="科目用途" rules={[{ required: true }]}>
            <Select>
              <Option value="inventory">库存商品</Option>
              <Option value="inventory_adjustment">待处理财产损溢</Option>
              <Option value="grir">应付暂估（GRIR）</Option>
              <Option value="cogs">主营业务成本</Option>
              <Option value="production_wip">生产成本—基本生产成本</Option>
            </Select>
          </Form.Item>
          <Form.Item name="schema" label="会计方案（可空=默认）">
            <Select allowClear>
              {schemas.map((s: any) => <Option key={s.id} value={s.id}>{s.name}</Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="account" label="科目" rules={[{ required: true, message: '请选择科目' }]}>
            <Select showSearch optionFilterProp="children">
              {accounts.map((a: any) => <Option key={a.id} value={a.id}>{a.code} {a.name}</Option>)}
            </Select>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const WarehouseCosting: React.FC = () => {
  const warehouses = useWarehouses();
  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>成本估值</h2>
      <Tabs
        items={[
          { key: 'costs', label: '成本主档', children: <CostPanel warehouses={warehouses} /> },
          { key: 'details', label: '成本流水', children: <CostDetailPanel warehouses={warehouses} /> },
          { key: 'valuation', label: '库存估值报表', children: <ValuationPanel warehouses={warehouses} /> },
          { key: 'accounts', label: '仓库科目映射', children: <AccountsPanel warehouses={warehouses} /> },
        ]}
      />
    </div>
  );
};

export default WarehouseCosting;
