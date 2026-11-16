import React, { useEffect, useState } from 'react';
import {
  Table, Button, Modal, Form, InputNumber, message, Tag, Select, Space, Tabs, Switch, Alert,
} from 'antd';
import { PlusOutlined, ReloadOutlined, PlayCircleOutlined, DeleteOutlined } from '@ant-design/icons';
import { warehouseApi } from '../../services/api';
import { SkuSelect, useWarehouses } from './common';

const { Option } = Select;

const RulesPanel: React.FC<{ warehouses: any[] }> = ({ warehouses }) => {
  const [warehouseId, setWarehouseId] = useState<number | undefined>();
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [form] = Form.useForm();

  const fetchRows = async () => {
    setLoading(true);
    try {
      const res = await warehouseApi.replenishRules(warehouseId ? { warehouse_id: warehouseId } : undefined);
      setRows(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载补货规则失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchRows(); }, [warehouseId]);

  const openCreate = () => {
    form.resetFields();
    form.setFieldsValue({ min_qty: 0, max_qty: 0, safety_qty: 0, reorder_point: 0, is_active: true });
    setModalVisible(true);
  };

  const handleSubmit = async () => {
    const values = await form.validateFields();
    try {
      await warehouseApi.saveReplenishRule(values);
      message.success('补货规则已保存');
      setModalVisible(false);
      fetchRows();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const handleDelete = (record: any) => {
    Modal.confirm({
      title: `删除 ${record.product_name} 的补货规则？`,
      onOk: async () => {
        try {
          await warehouseApi.deleteReplenishRule(record.id);
          message.success('已删除');
          fetchRows();
        } catch (e: any) {
          message.error(e?.message || '删除失败');
        }
      },
    });
  };

  const columns = [
    { title: '仓库', dataIndex: 'warehouse_name', key: 'warehouse_name' },
    { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
    { title: '商品', dataIndex: 'product_name', key: 'product_name' },
    { title: '最小库存', dataIndex: 'min_qty', key: 'min_qty' },
    { title: '最大库存', dataIndex: 'max_qty', key: 'max_qty' },
    { title: '安全库存', dataIndex: 'safety_qty', key: 'safety_qty' },
    { title: '补货点', dataIndex: 'reorder_point', key: 'reorder_point' },
    { title: '状态', dataIndex: 'is_active', key: 'is_active', render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag> },
    { title: '操作', key: 'action', render: (_: any, r: any) => <Button type="link" danger icon={<DeleteOutlined />} onClick={() => handleDelete(r)}>删除</Button> },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 12 }} wrap>
        <Select allowClear placeholder="仓库" style={{ width: 180 }} value={warehouseId} onChange={setWarehouseId}>
          {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
        </Select>
        <Button icon={<ReloadOutlined />} onClick={fetchRows}>刷新</Button>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增/更新规则</Button>
      </Space>
      <Table columns={columns} dataSource={rows} rowKey="id" loading={loading} pagination={{ pageSize: 20 }} />

      <Modal title="补货规则（同仓同 SKU 覆盖）" open={modalVisible} onOk={handleSubmit} onCancel={() => setModalVisible(false)} destroyOnClose>
        <Form form={form} layout="vertical">
          <Form.Item name="warehouse_id" label="仓库" rules={[{ required: true, message: '请选择仓库' }]}>
            <Select>
              {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="sku_id" label="SKU" rules={[{ required: true, message: '请选择 SKU' }]}>
            <SkuSelect />
          </Form.Item>
          <Space size="large" wrap>
            <Form.Item name="min_qty" label="最小库存"><InputNumber min={0} style={{ width: 130 }} /></Form.Item>
            <Form.Item name="max_qty" label="最大库存"><InputNumber min={0} style={{ width: 130 }} /></Form.Item>
            <Form.Item name="safety_qty" label="安全库存"><InputNumber min={0} style={{ width: 130 }} /></Form.Item>
            <Form.Item name="reorder_point" label="补货点"><InputNumber min={0} style={{ width: 130 }} /></Form.Item>
          </Space>
          <Form.Item name="is_active" label="启用" valuePropName="checked"><Switch /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const SuggestionsPanel: React.FC<{ warehouses: any[] }> = ({ warehouses }) => {
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [running, setRunning] = useState(false);
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [runWarehouseId, setRunWarehouseId] = useState<number | undefined>();

  const fetchRows = async (p = page) => {
    setLoading(true);
    try {
      const res = await warehouseApi.replenishSuggestions({ page: p, page_size: 20, ...filters });
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载补货建议失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchRows(1); }, [filters]);

  const run = async () => {
    setRunning(true);
    try {
      const res = await warehouseApi.runReplenish(runWarehouseId ? { warehouse_id: runWarehouseId } : {});
      message.success(`补货计算完成，生成/刷新 ${res.data?.count || 0} 条建议`);
      fetchRows(1);
    } catch (e: any) {
      message.error(e?.message || '运行补货计算失败');
    }
    setRunning(false);
  };

  const updateStatus = async (record: any, status: string) => {
    try {
      await warehouseApi.updateReplenishSuggestion(record.id, { status });
      message.success('状态已更新');
      fetchRows();
    } catch (e: any) {
      message.error(e?.message || '更新失败');
    }
  };

  const columns = [
    { title: '仓库', dataIndex: 'warehouse_name', key: 'warehouse_name' },
    { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
    { title: '商品', dataIndex: 'product_name', key: 'product_name' },
    { title: '现库存', dataIndex: 'on_hand', key: 'on_hand' },
    { title: '在途', dataIndex: 'in_transit', key: 'in_transit' },
    { title: '安全库存', dataIndex: 'safety_qty', key: 'safety_qty' },
    { title: '建议补货', dataIndex: 'suggested_qty', key: 'suggested_qty', render: (v: number) => <strong>{v}</strong> },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (v: string, r: any) => (
        <Tag color={v === 'open' ? 'orange' : v === 'converted' ? 'green' : 'default'}>{r.status_display || v}</Tag>
      ),
    },
    { title: '生成时间', dataIndex: 'created_at', key: 'created_at' },
    {
      title: '操作', key: 'action',
      render: (_: any, r: any) => r.status === 'open' ? (
        <Space>
          <Button type="link" size="small" onClick={() => updateStatus(r, 'converted')}>标记已转换</Button>
          <Button type="link" size="small" danger onClick={() => updateStatus(r, 'ignored')}>忽略</Button>
        </Space>
      ) : '-',
    },
  ];

  return (
    <div>
      <Alert type="info" showIcon style={{ marginBottom: 12 }}
        message="净需求 = 安全库存 −（现库存 + 在途）；触发条件：现库存+在途 ≤ 补货点（未设置时用最小库存），建议量补至最大库存。"
      />
      <Space style={{ marginBottom: 12 }} wrap>
        <Select allowClear placeholder="计算范围：全部仓库" style={{ width: 220 }} value={runWarehouseId} onChange={setRunWarehouseId}>
          {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
        </Select>
        <Button type="primary" icon={<PlayCircleOutlined />} loading={running} onClick={run}>运行补货计算</Button>
        <Select allowClear placeholder="状态" style={{ width: 130 }} onChange={(v) => setFilters((f) => ({ ...f, status: v }))}>
          <Option value="open">待处理</Option>
          <Option value="converted">已转换</Option>
          <Option value="ignored">已忽略</Option>
        </Select>
        <Select allowClear placeholder="仓库" style={{ width: 170 }} onChange={(v) => setFilters((f) => ({ ...f, warehouse_id: v }))}>
          {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
        </Select>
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

const WarehouseReplenish: React.FC = () => {
  const warehouses = useWarehouses();
  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>补货建议</h2>
      <Tabs
        items={[
          { key: 'rules', label: '补货规则', children: <RulesPanel warehouses={warehouses} /> },
          { key: 'suggestions', label: '补货建议', children: <SuggestionsPanel warehouses={warehouses} /> },
        ]}
      />
    </div>
  );
};

export default WarehouseReplenish;
